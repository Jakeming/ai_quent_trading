"""
回测引擎 — 用历史数据验证二板打法策略

支持：
- 日线 + 分钟线数据回测
- 策略一（9:15 集合竞价挂涨停价）模拟成交概率
- 策略二（盘中开板回踩 +3%~+5%）模拟触发
- 完整的风控模型（止损、日亏损、仓位）
- 多层递进：粗略回测 → 模拟盘 → 精细化回测
"""
from typing import List, Dict, Optional, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from loguru import logger

from strategy.double_board_strategy import screen_stocks, ScreeningCriteria
from backtest.metrics_calculator import (
    MetricsCalculator, TradeRecord, PortfolioSnapshot, BacktestResult
)
from risk.risk_manager import RiskManager, RiskConfig


@dataclass
class BacktestConfig:
    """回测配置"""
    initial_capital: float = 100000.0        # 初始资金
    start_date: str = ""                     # 回测开始日期 YYYY-MM-DD
    end_date: str = ""                       # 回测结束日期 YYYY-MM-DD
    commission_rate: float = 0.00025         # 佣金费率
    stamp_tax_rate: float = 0.0005           # 印花税率（仅卖出）
    slippage: float = 0.001                  # 滑点比例
    max_positions: int = 10                  # 最大持仓数
    stop_loss_pct: float = 0.05              # 止损比例

    # 策略一成交概率模型参数
    strategy1_fill_rate_base: float = 0.3    # 基础成交概率
    strategy1_fill_boost_early: float = 0.2  # 早盘封板加成

    # 策略二参数
    strategy2_entry_min: float = 0.03        # 买入区间下限 +3%
    strategy2_entry_max: float = 0.05        # 买入区间上限 +5%


@dataclass
class BarData:
    """K 线数据"""
    date: str                    # YYYY-MM-DD
    stock_code: str
    open: float
    high: float
    low: float
    close: float
    volume: float = 0
    turnover_rate: float = 0.0
    pre_close: float = 0.0       # 昨收价


class BacktestEngine:
    """回测引擎"""

    def __init__(self, config: BacktestConfig = None):
        self.config = config or BacktestConfig()
        self.trades: List[TradeRecord] = []
        self.snapshots: List[PortfolioSnapshot] = []
        self.metrics = MetricsCalculator()

        # 运行时状态
        self.capital = self.config.initial_capital
        self.cash = self.config.initial_capital
        self.positions: Dict[str, dict] = {}  # code → {entry_price, volume, entry_date, strategy}
        self.current_date = ""
        self.daily_pnl = 0.0

    def _get_fill_probability(self, stock: dict) -> float:
        """计算策略一成交概率

        基于封板时间、换手率、封板质量估算
        - 早盘封板（≤10:00）成交概率更高
        - 换手率低 → 惜售 → 更难买到

        Returns:
            0.0 ~ 1.0 的成交概率
        """
        prob = self.config.strategy1_fill_rate_base

        # 封板时间加成
        limit_time = stock.get("first_limit_up_time", "15:00")
        if limit_time and isinstance(limit_time, str):
            try:
                parts = limit_time.split(":")
                hour = int(parts[0])
                minute = int(parts[1])
                time_val = hour * 60 + minute
                if time_val <= 570:      # 9:30 前
                    prob += 0.3
                elif time_val <= 600:     # 10:00 前
                    prob += self.config.strategy1_fill_boost_early
                elif time_val >= 780:     # 13:00 后
                    prob -= 0.1
            except:
                pass

        # 换手率调整
        turnover = stock.get("turnover_rate", 0) or 0
        if turnover < 2:
            prob -= 0.15  # 低换手更难买到
        elif turnover > 10:
            prob += 0.1   # 高换手有抛压，容易买到

        # 开板次数调整
        open_times = stock.get("limit_up_open_times", 0) or 0
        if open_times > 0:
            prob += 0.1 * min(open_times, 3)

        return max(0.05, min(0.95, prob))

    def _simulate_strategy1(self, stock: dict, price: float, date: str) -> Optional[TradeRecord]:
        """模拟策略一：9:15-9:16 集合竞价涨停价挂单

        Args:
            stock: 股票数据
            price: 前一日收盘价
            date: 交易日期

        Returns:
            成交记录（None = 未成交）
        """
        import random
        prob = self._get_fill_probability(stock)
        if random.random() > prob:
            return None

        # 成交价 = 涨停价
        is_st = stock.get("is_st", 0)
        limit_pct = 1.05 if is_st else 1.10
        entry_price = round(price * limit_pct, 2)

        # 计算可买数量
        max_per_stock = self.capital * 0.05  # 5% 仓位
        volume = int(max_per_stock / (entry_price * 100)) * 100
        if volume <= 0:
            return None

        return TradeRecord(
            stock_code=stock["stock_code"],
            stock_name=stock.get("stock_name", ""),
            entry_date=date,
            entry_price=entry_price,
            exit_date="",
            exit_price=0,
            volume=volume,
            direction="BUY",
            strategy="strategy1",
        )

    def _check_strategy2(self, stock: dict, minute_bars: List[BarData],
                         date: str) -> Optional[TradeRecord]:
        """检查策略二是否触发

        模拟盘中开板回踩 +3%~+5% 买入

        Args:
            stock: 股票数据
            minute_bars: 分钟 K 线列表
            date: 交易日期

        Returns:
            成交记录（None = 未触发）
        """
        if not minute_bars:
            return None

        # 获取涨停价和前收盘价
        pre_close = minute_bars[0].pre_close if minute_bars[0].pre_close > 0 else (
            minute_bars[0].open / (1 + 0.1) if minute_bars[0].open > 0 else 0
        )
        if pre_close <= 0:
            return None

        is_st = stock.get("is_st", 0)
        limit_pct = 1.05 if is_st else 1.10
        limit_price = round(pre_close * limit_pct, 2)

        entry_zone_min = round(pre_close * (1 + self.config.strategy2_entry_min), 2)
        entry_zone_max = round(pre_close * (1 + self.config.strategy2_entry_max), 2)

        # 遍历分钟线，寻找开板回踩机会
        for bar in minute_bars:
            # 先触及涨停价（开板）
            if bar.high >= limit_price:
                # 然后回踩到买入区间
                if entry_zone_min <= bar.low <= entry_zone_max:
                    entry_price = max(bar.low, entry_zone_min)
                    if entry_price <= 0:
                        continue

                    max_per_stock = self.capital * 0.05
                    volume = int(max_per_stock / (entry_price * 100)) * 100
                    if volume <= 0:
                        continue

                    return TradeRecord(
                        stock_code=stock["stock_code"],
                        stock_name=stock.get("stock_name", ""),
                        entry_date=date,
                        entry_price=entry_price,
                        exit_date="",
                        exit_price=0,
                        volume=volume,
                        direction="BUY",
                        strategy="strategy2",
                    )
        return None

    def _check_stop_loss(self, position: dict, current_price: float, date: str) -> bool:
        """检查止损"""
        if position["entry_price"] <= 0:
            return False
        loss_pct = (current_price - position["entry_price"]) / position["entry_price"]
        return loss_pct <= -self.config.stop_loss_pct

    def _close_position(self, code: str, exit_price: float, date: str):
        """平仓"""
        pos = self.positions[code]
        cost = exit_price * pos["volume"]
        commission = max(cost * self.config.commission_rate, 5.0)
        stamp_tax = cost * self.config.stamp_tax_rate
        net = cost - commission - stamp_tax
        pnl = net - (pos["entry_price"] * pos["volume"])

        trade = TradeRecord(
            stock_code=code,
            stock_name=pos.get("stock_name", ""),
            entry_date=pos["entry_date"],
            entry_price=pos["entry_price"],
            exit_date=date,
            exit_price=exit_price,
            volume=pos["volume"],
            direction="SELL",
            strategy=pos.get("strategy", ""),
            pnl=round(pnl, 2),
            pnl_pct=round((exit_price / pos["entry_price"] - 1) * 100, 2),
            hold_days=(datetime.strptime(date, "%Y-%m-%d") -
                       datetime.strptime(pos["entry_date"], "%Y-%m-%d")).days,
        )

        self.cash += net
        self.trades.append(trade)
        self.daily_pnl += pnl
        del self.positions[code]

    def _record_snapshot(self, date: str, prices: Dict[str, float]):
        """记录每日快照"""
        position_value = 0.0
        for code, pos in self.positions.items():
            price = prices.get(code, pos["entry_price"])
            position_value += price * pos["volume"]

        total = self.cash + position_value
        prev_total = self.snapshots[-1].total_value if self.snapshots else self.config.initial_capital
        daily_pnl = total - prev_total - (self.daily_pnl - sum(t.pnl for t in self.trades if t.exit_date == date))

        self.snapshots.append(PortfolioSnapshot(
            date=date,
            total_value=round(total, 2),
            cash=round(self.cash, 2),
            position_value=round(position_value, 2),
            daily_pnl=round(daily_pnl, 2),
            cumulative_return=round((total / self.config.initial_capital - 1) * 100, 2),
        ))

    def run_daily(self, date: str, limit_up_data: List[Dict],
                  minute_data: Dict[str, List[BarData]] = None,
                  daily_prices: Dict[str, float] = None) -> dict:
        """运行单个交易日的回测

        Args:
            date: 交易日期 YYYY-MM-DD
            limit_up_data: 当日涨停股票列表
            minute_data: { stock_code: [BarData] } 分钟 K 线
            daily_prices: { stock_code: close_price } 收盘价

        Returns:
            当日操作摘要
        """
        self.current_date = date
        self.daily_pnl = 0.0
        summary = {"date": date, "buys": [], "sells": [], "positions": 0}

        # 1. 平仓（Day 3 强制卖出 + 止损）
        codes_to_close = []
        for code, pos in self.positions.items():
            hold_days = (datetime.strptime(date, "%Y-%m-%d") -
                         datetime.strptime(pos["entry_date"], "%Y-%m-%d")).days

            # 最多持仓 2 天
            if hold_days >= 2:
                codes_to_close.append((code, "time_exit"))
                continue

            # 止损检查
            if daily_prices and code in daily_prices:
                if self._check_stop_loss(pos, daily_prices[code], date):
                    codes_to_close.append((code, "stop_loss"))

        for code, reason in codes_to_close:
            price = daily_prices.get(code, self.positions[code]["entry_price"]) if daily_prices else self.positions[code]["entry_price"]
            self._close_position(code, price, date)
            summary["sells"].append(f"{code}({reason})")

        # 2. 筛选候选股
        candidates = screen_stocks(limit_up_data, ScreeningCriteria())
        summary["candidates"] = len(candidates)

        # 3. 策略一：模拟 9:15 挂单
        for stock in candidates:
            if len(self.positions) >= self.config.max_positions:
                break

            # 获取前收盘价
            pre_close = stock.get("current_price", 0)
            if pre_close <= 0:
                continue

            trade = self._simulate_strategy1(stock, pre_close, date)
            if trade:
                cost = trade.entry_price * trade.volume
                if cost <= self.cash:
                    self.cash -= cost
                    self.positions[trade.stock_code] = {
                        "entry_price": trade.entry_price,
                        "volume": trade.volume,
                        "entry_date": date,
                        "strategy": "strategy1",
                        "stock_name": trade.stock_name,
                    }
                    summary["buys"].append(f"{trade.stock_code}(strategy1@{trade.entry_price})")

        # 4. 策略二：模拟盘中开板回踩
        if minute_data:
            for stock in candidates:
                if len(self.positions) >= self.config.max_positions:
                    break

                code = stock["stock_code"]
                if code in self.positions:
                    continue

                bars = minute_data.get(code, [])
                trade = self._check_strategy2(stock, bars, date)
                if trade:
                    cost = trade.entry_price * trade.volume
                    if cost <= self.cash:
                        self.cash -= cost
                        self.positions[trade.stock_code] = {
                            "entry_price": trade.entry_price,
                            "volume": trade.volume,
                            "entry_date": date,
                            "strategy": "strategy2",
                            "stock_name": trade.stock_name,
                        }
                        summary["buys"].append(f"{trade.stock_code}(strategy2@{trade.entry_price})")

        # 5. 记录快照
        self._record_snapshot(date, daily_prices or {})
        summary["positions"] = len(self.positions)

        return summary

    def run(self, daily_data: List[Dict]) -> BacktestResult:
        """运行完整回测

        Args:
            daily_data: 每日数据列表 [
                {
                    "date": "2024-01-01",
                    "limit_up": [涨停股票数据],
                    "minute_data": { code: [BarData] },
                    "prices": { code: close_price }
                },
                ...
            ]

        Returns:
            回测结果
        """
        if not daily_data:
            logger.error("回测数据为空！请检查数据源是否可用。")
            raise ValueError("回测数据为空：请先运行数据采集（mootdx/baostock）获取涨停数据")

        logger.info(f"开始回测: {len(daily_data)} 个交易日")

        for day in daily_data:
            self.run_daily(
                date=day["date"],
                limit_up_data=day.get("limit_up", []),
                minute_data=day.get("minute_data"),
                daily_prices=day.get("prices"),
            )

        # 最后一天强制平仓
        if self.positions and self.snapshots:
            last_date = self.snapshots[-1].date
            for code in list(self.positions.keys()):
                self._close_position(code, self.positions[code]["entry_price"], last_date)
            self._record_snapshot(last_date, {})

        result = self.metrics.calculate(
            trades=self.trades,
            snapshots=self.snapshots,
            initial_capital=self.config.initial_capital,
        )

        logger.success(
            f"回测完成: 总交易{result.total_trades}笔, "
            f"胜率{result.win_rate}%, "
            f"收益率{result.total_return_pct}%, "
            f"夏普{result.sharpe_ratio}"
        )

        return result

    def reset(self):
        """重置回测状态"""
        self.trades.clear()
        self.snapshots.clear()
        self.capital = self.config.initial_capital
        self.cash = self.config.initial_capital
        self.positions.clear()
        self.current_date = ""
        self.daily_pnl = 0.0
