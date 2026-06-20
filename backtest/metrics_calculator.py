"""
绩效指标计算器 — 回测结果评估

计算：
- 总收益率、年化收益率
- 最大回撤（MDD）
- 夏普比率（Sharpe Ratio）
- 胜率、盈亏比
- 交易次数、平均持仓天数
"""
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime, date
import math


@dataclass
class TradeRecord:
    """单笔交易记录"""
    stock_code: str
    stock_name: str
    entry_date: str          # YYYY-MM-DD
    entry_price: float
    exit_date: str           # YYYY-MM-DD
    exit_price: float
    volume: int = 0
    direction: str = "BUY"   # BUY / SELL
    strategy: str = ""       # strategy1 / strategy2
    pnl: float = 0.0         # 盈亏金额
    pnl_pct: float = 0.0     # 盈亏百分比
    hold_days: int = 0       # 持仓天数


@dataclass
class PortfolioSnapshot:
    """每日组合快照"""
    date: str
    total_value: float       # 总资产（现金+持仓市值）
    cash: float              # 现金
    position_value: float    # 持仓市值
    daily_pnl: float         # 当日盈亏
    cumulative_return: float  # 累计收益率


@dataclass
class BacktestResult:
    """回测结果"""
    # 基本统计
    total_trades: int = 0
    winning_trades: int = 0
    losing_trades: int = 0
    win_rate: float = 0.0

    # 收益
    initial_capital: float = 0.0
    final_capital: float = 0.0
    total_return: float = 0.0
    total_return_pct: float = 0.0
    annual_return: float = 0.0

    # 风险
    max_drawdown: float = 0.0
    max_drawdown_pct: float = 0.0
    volatility: float = 0.0

    # 风险调整收益
    sharpe_ratio: float = 0.0
    calmar_ratio: float = 0.0

    # 盈亏
    avg_win: float = 0.0
    avg_loss: float = 0.0
    profit_loss_ratio: float = 0.0
    total_profit: float = 0.0
    total_loss: float = 0.0

    # 持仓
    avg_hold_days: float = 0.0
    max_hold_days: int = 0

    # 明细
    trades: List[TradeRecord] = None
    snapshots: List[PortfolioSnapshot] = None
    strategy_breakdown: Dict[str, dict] = None  # strategy1 vs strategy2


class MetricsCalculator:
    """绩效指标计算器"""

    def calculate(self, trades: List[TradeRecord],
                  snapshots: List[PortfolioSnapshot],
                  initial_capital: float,
                  risk_free_rate: float = 0.02) -> BacktestResult:
        """计算所有绩效指标

        Args:
            trades: 交易记录列表
            snapshots: 每日快照
            initial_capital: 初始资金
            risk_free_rate: 无风险利率（默认 2%）

        Returns:
            BacktestResult
        """
        result = BacktestResult(
            trades=trades,
            snapshots=snapshots,
        )

        if not trades:
            return result

        # ====== 基本交易统计 ======
        result.total_trades = len(trades)
        result.initial_capital = initial_capital

        winning = [t for t in trades if t.pnl > 0]
        losing = [t for t in trades if t.pnl <= 0]
        result.winning_trades = len(winning)
        result.losing_trades = len(losing)
        result.win_rate = round(len(winning) / len(trades) * 100, 2) if trades else 0

        # ====== 盈亏统计 ======
        result.total_profit = round(sum(t.pnl for t in winning), 2)
        result.total_loss = round(abs(sum(t.pnl for t in losing)), 2)
        result.avg_win = round(result.total_profit / len(winning), 2) if winning else 0
        result.avg_loss = round(result.total_loss / len(losing), 2) if losing else 0
        result.profit_loss_ratio = round(
            result.avg_win / result.avg_loss, 2
        ) if result.avg_loss > 0 else 0

        # ====== 总收益 ======
        result.final_capital = round(snapshots[-1].total_value, 2) if snapshots else initial_capital
        result.total_return = round(result.final_capital - initial_capital, 2)
        result.total_return_pct = round(
            (result.final_capital / initial_capital - 1) * 100, 2
        )

        # ====== 年化收益 ======
        if snapshots and len(snapshots) > 1:
            first_date = datetime.strptime(snapshots[0].date, "%Y-%m-%d")
            last_date = datetime.strptime(snapshots[-1].date, "%Y-%m-%d")
            days = (last_date - first_date).days
            years = days / 365.0
            if years > 0:
                result.annual_return = round(
                    ((result.final_capital / initial_capital) ** (1 / years) - 1) * 100, 2
                )

        # ====== 最大回撤 ======
        peak = initial_capital
        max_dd = 0
        max_dd_pct = 0
        for s in snapshots:
            if s.total_value > peak:
                peak = s.total_value
            dd = peak - s.total_value
            dd_pct = (peak - s.total_value) / peak * 100 if peak > 0 else 0
            if dd > max_dd:
                max_dd = dd
                max_dd_pct = dd_pct

        result.max_drawdown = round(max_dd, 2)
        result.max_drawdown_pct = round(max_dd_pct, 2)

        # ====== 波动率 ======
        if snapshots and len(snapshots) > 5:
            daily_returns = []
            for i in range(1, len(snapshots)):
                prev = snapshots[i - 1].total_value
                curr = snapshots[i].total_value
                if prev > 0:
                    daily_returns.append((curr - prev) / prev)

            if daily_returns:
                mean_r = sum(daily_returns) / len(daily_returns)
                variance = sum((r - mean_r) ** 2 for r in daily_returns) / len(daily_returns)
                daily_vol = math.sqrt(variance)
                # 年化波动率（252 个交易日）
                result.volatility = round(daily_vol * math.sqrt(252) * 100, 2)

        # ====== 夏普比率 ======
        if result.volatility > 0 and result.annual_return != 0:
            excess_return = result.annual_return - risk_free_rate * 100
            result.sharpe_ratio = round(excess_return / result.volatility, 2)

        # ====== 卡玛比率 ======
        if result.max_drawdown_pct > 0:
            result.calmar_ratio = round(
                abs(result.annual_return / result.max_drawdown_pct), 2
            ) if result.max_drawdown_pct != 0 else 0

        # ====== 持仓天数 ======
        hold_days = [t.hold_days for t in trades if t.hold_days > 0]
        if hold_days:
            result.avg_hold_days = round(sum(hold_days) / len(hold_days), 1)
            result.max_hold_days = max(hold_days)

        # ====== 策略分类统计 ======
        strategy_breakdown = {}
        for t in trades:
            s = t.strategy or "unknown"
            if s not in strategy_breakdown:
                strategy_breakdown[s] = {
                    "count": 0, "wins": 0, "losses": 0,
                    "total_pnl": 0.0, "win_rate": 0.0,
                }
            strategy_breakdown[s]["count"] += 1
            strategy_breakdown[s]["total_pnl"] += t.pnl
            if t.pnl > 0:
                strategy_breakdown[s]["wins"] += 1
            else:
                strategy_breakdown[s]["losses"] += 1

        for s, data in strategy_breakdown.items():
            data["win_rate"] = round(
                data["wins"] / data["count"] * 100, 1
            ) if data["count"] > 0 else 0
            data["total_pnl"] = round(data["total_pnl"], 2)

        result.strategy_breakdown = strategy_breakdown

        return result
