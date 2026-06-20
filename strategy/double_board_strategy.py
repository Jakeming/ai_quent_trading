"""
二板打法核心策略 — 完整的交易逻辑

双策略路由（Option B）：
  所有候选股 → 9:15 策略一挂单 → 9:30 查成交
                                  ├── 已成交 → 进入持仓管理
                                  └── 未成交 → 全撤 → 策略二监控

流程：
  1. 获取当日涨停数据
  2. 五维筛选 → 候选股
  3. AI 二次筛选（可选）
  4. 策略一：9:15 集合竞价挂涨停价
  5. 策略二：盘中开板回踩 +3%~+5% 触发
"""
from typing import List, Dict, Optional, Any
from datetime import datetime, time
from dataclasses import dataclass, field
import time as time_module
from loguru import logger

from strategy.base_strategy import BaseStrategy
from core.event_bus import (
    event_bus, EVT_TIME_BEFORE_MARKET, EVT_TIME_OPENING_CALL,
    EVT_TIME_MARKET_OPEN, EVT_STRATEGY1_READY, EVT_STRATEGY1_FILL_CHECK,
    EVT_STRATEGY2_TRIGGER, EVT_ORDER_CREATED, EVT_STOCK_STATE_CHANGED,
    EVT_AI_DECISION_READY,
)
from core.state_machine import (
    system_state, stock_states, SystemState,
    StockState, StockStateRecord,
)


# ==================== 五维筛选 ====================

@dataclass
class ScreeningCriteria:
    """五维筛选标准"""
    first_limit_time: str = "10:30"        # 首次封板时间 ≤ 10:30
    market_cap_min: float = 20.0           # 总市值 ≥ 20 亿
    market_cap_max: float = 500.0          # 总市值 ≤ 500 亿
    turnover_rate_min: float = 1.0         # 换手率 ≥ 1%
    turnover_rate_max: float = 15.0        # 换手率 ≤ 15%
    exclude_st: bool = True                # 剔除 ST
    max_consecutive_limit_up: int = 1      # 允许的最大连续涨停（首板 = 1）


def _parse_time_str(t_str) -> Optional[str]:
    """将各种时间格式转为 HH:MM"""
    if not t_str or t_str == "-":
        return None
    s = str(t_str).strip().zfill(8)  # HH:MM:SS 或 HHmmss
    if ":" in s:
        return s[:5]
    return f"{s[:2]}:{s[2:4]}"


def screen_stocks(
    data: List[Dict],
    criteria: ScreeningCriteria = None
) -> List[Dict]:
    """五维技术面筛选

    Args:
        data: 原始涨停数据列表
        criteria: 筛选条件（None 则使用默认值）

    Returns:
        通过筛选的股票
    """
    if criteria is None:
        criteria = ScreeningCriteria()

    passed = []
    rejected_reasons = []

    for stock in data:
        reasons = []

        # 1. 首次封板时间
        limit_time = _parse_time_str(stock.get("first_limit_up_time"))
        if limit_time and limit_time > criteria.first_limit_time:
            reasons.append(f"封板时间过晚: {limit_time}")

        # 2. 总市值
        cap = stock.get("market_cap", 0) or 0
        if cap < criteria.market_cap_min:
            reasons.append(f"市值过小: {cap}亿")
        elif cap > criteria.market_cap_max:
            reasons.append(f"市值过大: {cap}亿")

        # 3. 换手率
        turnover = stock.get("turnover_rate", 0) or 0
        if turnover < criteria.turnover_rate_min:
            reasons.append(f"换手率过低: {turnover}%")
        elif turnover > criteria.turnover_rate_max:
            reasons.append(f"换手率过高: {turnover}%")

        # 4. ST 股
        if criteria.exclude_st and stock.get("is_st"):
            reasons.append("ST股")

        # 5. 连续涨停
        consecutive = stock.get("continuous_limit_up", 1) or 1
        if consecutive > criteria.max_consecutive_limit_up:
            reasons.append(f"已有{consecutive}连板")

        if not reasons:
            passed.append(stock)
        else:
            rejected_reasons.append({
                "stock": f"{stock.get('stock_code', '?')} {stock.get('stock_name', '?')}",
                "reasons": reasons,
            })

    # 记录拒绝原因
    if rejected_reasons:
        logger.info(f"五维筛选淘汰 {len(rejected_reasons)} 只:")
        for r in rejected_reasons:
            logger.debug(f"  淘汰 {r['stock']}: {'; '.join(r['reasons'])}")

    return passed


# ==================== 二板打法策略 ====================

@dataclass
class Strategy2Target:
    """策略二监控标的"""
    code: str
    name: str
    limit_up_price: float           # 涨停价
    buy_zone_min: float             # 买入区间下限（如 +3%）
    buy_zone_max: float             # 买入区间上限（如 +5%）
    triggered: bool = False
    trigger_time: Optional[datetime] = None


class DoubleBoardStrategy(BaseStrategy):
    """二板打法策略"""

    def __init__(self, criteria: ScreeningCriteria = None):
        super().__init__("二板打法")

        self.criteria = criteria or ScreeningCriteria()
        self.candidates: List[Dict] = []         # 当日候选股
        self.strategy2_targets: List[Strategy2Target] = []
        self.entry_price_limit: float = 0.0      # 策略一挂单涨停价
        self.day1_date: str = ""
        self.day2_date: str = ""

        # 注册事件监听
        self._register_events()

    def _register_events(self):
        """注册事件监听"""
        event_bus.on(EVT_TIME_BEFORE_MARKET, self._on_before_market)
        event_bus.on(EVT_TIME_OPENING_CALL, self._on_opening_call)
        event_bus.on(EVT_TIME_MARKET_OPEN, self._on_market_open)
        event_bus.on(EVT_AI_DECISION_READY, self._on_ai_decision)

    def _get_today(self) -> str:
        return datetime.now().strftime("%Y-%m-%d")

    # ========= 事件回调 =========

    def _on_before_market(self, data):
        """9:00 盘前准备"""
        self.log("盘前准备工作...")

        today = self._get_today()

        # 判断是 Day 1（选股日）还是 Day 2（执行日）
        # 简单逻辑：如果已有持仓候选股未处理，今天是 Day 2
        if not self.candidates and not self.strategy2_targets:
            self.log("进入 Day 1 模式：今日收盘后筛选候选股")
        else:
            self.log(f"进入 Day 2 模式：昨日前选 {len(self.candidates)} 只候选股待执行")

        system_state.transition(SystemState.PRE_MARKET)

    def _on_opening_call(self, data):
        """9:15 集合竞价 — 策略一执行"""
        self.log("策略一：集合竞价挂单开始")
        system_state.transition(SystemState.OPENING_CALL)

        if not self.candidates:
            self.log("无候选股，策略一跳过")
            return

        # 策略一：对每只候选股挂涨停价买入
        for stock in self.candidates:
            code = stock["stock_code"]
            name = stock["stock_name"]
            price = stock.get("current_price", 0)

            if price <= 0:
                self.log(f"跳过 {code} {name}: 价格异常 {price}", "WARNING")
                continue

            # 计算涨停价（A股涨跌停规则：普通股 ±10%，ST ±5%）
            is_st = stock.get("is_st", 0)
            limit_pct = 1.05 if is_st else 1.10
            limit_price = round(price * limit_pct, 2)

            # 更新个股状态
            stock_states.transition(
                code, StockState.QUEUED,
                entry_price=limit_price,
                strategy="strategy1",
            )

            # 发送下单事件
            event_bus.emit(EVT_ORDER_CREATED, {
                "code": code,
                "name": name,
                "action": "BUY",
                "price": limit_price,
                "type": "limit",
                "strategy": "strategy1",
                "time": datetime.now().strftime("%H:%M:%S"),
            })

            self.log(f"策略一挂单: {code} {name} 涨停价 {limit_price}")

            self._stats["total_signals"] += 1

        event_bus.emit(EVT_STRATEGY1_READY, {
            "count": len(self.candidates),
            "time": self._get_today(),
        })

    def _on_market_open(self, data):
        """9:30 开盘 — 核查成交、撤单、转策略二"""
        self.log("开盘核查: 检查策略一成交情况")
        system_state.transition(SystemState.EARLY_TRADING)

        queued_stocks = stock_states.get_stocks_by_state(StockState.QUEUED)

        if not queued_stocks:
            self.log("无待核查的策略一订单")
            return

        # 此时应通过同花顺查询成交回报（F4）
        # 以下为逻辑框架，实际成交数据由 gui_automator 回调更新
        event_bus.emit(EVT_STRATEGY1_FILL_CHECK, {})

        # 模拟逻辑：假设全部未成交，转入策略二
        # 实际运行时，gui_automator 会回调更新订单状态
        unfilled = stock_states.get_stocks_by_state(StockState.QUEUED)

        for record in unfilled:
            stock_states.transition(record.code, StockState.UNFILLED)
            stock_states.transition(record.code, StockState.STRATEGY2_PENDING)

            # 添加到策略二监控
            candidate = next(
                (s for s in self.candidates if s["stock_code"] == record.code),
                None
            )
            if candidate:
                # 提取该股的涨停价和买入区间
                price = candidate.get("current_price", 0)
                is_st = candidate.get("is_st", 0)
                limit_pct = 1.05 if is_st else 1.10
                limit_price = round(price * limit_pct, 2)

                buy_zone_min = round(price * (1 + 0.03), 2)   # +3%
                buy_zone_max = round(price * (1 + 0.05), 2)   # +5%

                self.strategy2_targets.append(Strategy2Target(
                    code=record.code,
                    name=record.name,
                    limit_up_price=limit_price,
                    buy_zone_min=buy_zone_min,
                    buy_zone_max=buy_zone_max,
                ))

                self.log(f"策略二监控: {record.code} {record.name} "
                         f"买入区间 {buy_zone_min}~{buy_zone_max}")

        self.log(f"策略二监控池: {len(self.strategy2_targets)} 只")

    # ========= 策略二监控（盘中循环调用） =========

    def check_strategy2_triggers(self, price_data: Dict[str, float]):
        """检查策略二触发条件

        由盘中循环任务定期调用

        Args:
            price_data: { stock_code: current_price } 实时价格字典
        """
        for target in self.strategy2_targets:
            if target.triggered:
                continue

            current_price = price_data.get(target.code)
            if current_price is None:
                continue

            # 检查是否回踩到买入区间
            if target.buy_zone_min <= current_price <= target.buy_zone_max:
                target.triggered = True
                target.trigger_time = datetime.now()

                self.log(f"策略二触发: {target.code} {target.name} "
                         f"当前价 {current_price}，"
                         f"区间 {target.buy_zone_min}~{target.buy_zone_max}")

                # 更新个股状态
                stock_states.transition(
                    target.code, StockState.FILLED,
                    entry_price=current_price,
                    strategy="strategy2",
                )

                # 发送下单事件
                event_bus.emit(EVT_STRATEGY2_TRIGGER, {
                    "code": target.code,
                    "name": target.name,
                    "price": current_price,
                    "time": datetime.now().strftime("%H:%M:%S"),
                })

                self._stats["executed_trades"] += 1

            # 检查是否错过买入窗口（股价涨回涨停或大幅下跌）
            elif current_price > target.limit_up_price or \
                    current_price < target.buy_zone_min * 0.8:
                self.log(f"策略二窗口关闭: {target.code} "
                         f"(价格 {current_price} 超出买入区间)", "WARNING")
                target.triggered = True  # 标记已处理但不买入

    # ========= 筛选入口 =========

    def run_screening(self, data: List[Dict]):
        """运行五维筛选

        Args:
            data: 原始涨停数据
        """
        self.day1_date = self._get_today()

        # 技术面五维筛选
        self.candidates = screen_stocks(data, self.criteria)

        self.log(f"五维筛选结果: {len(self.candidates)}/{len(data)} 只通过")

        # 添加到个股状态机
        for stock in self.candidates:
            code = stock["stock_code"]
            name = stock["stock_name"]
            stock_states.add_candidate(code, name)
            stock_states.transition(code, StockState.CANDIDATE)

        # 如果通过了 AI 筛选，更新状态
        # AI 模块完成后会回调此方法

    def filter_by_ai(self, approved_codes: List[str]):
        """AI 筛选后更新候选股

        Args:
            approved_codes: AI 推荐的股票代码列表
        """
        self.candidates = [
            s for s in self.candidates
            if s["stock_code"] in approved_codes
        ]

        # 更新未被 AI 选中的状态
        for record in stock_states.get_stocks_by_state(StockState.CANDIDATE):
            if record.code not in approved_codes:
                stock_states.transition(record.code, StockState.AI_REJECTED)

        self.log(f"AI 筛选后候选股: {len(self.candidates)} 只")

    # ========= 收盘后分析 =========

    def run_post_market(self):
        """收盘后分析：准备次日候选股"""
        self.log("收盘后分析: 整理当日交易数据")

        # 统计
        active = stock_states.get_active_positions()
        if active:
            self.log(f"今日持仓: {len(active)} 只")
            for p in active:
                self.log(f"  {p.code} {p.name} 入场价 {p.entry_price}")

        # 清空当日监控数据（持仓状态由 state_machine 维护）
        self.strategy2_targets.clear()

    # ========= BaseStrategy 接口实现 =========

    def on_start(self):
        self.log("策略启动")

    def on_data(self, data: List[Dict]):
        self.log(f"收到 {len(data)} 条涨停数据")
        self.run_screening(data)

    def on_tick(self):
        """盘中定时调用"""
        if system_state.state == SystemState.ACTIVE_TRADING:
            pass  # 实际运行时会通过 check_strategy2_triggers 调用

    def on_shutdown(self):
        self.log("策略关闭")
        # 取消事件监听
        for evt in [EVT_TIME_BEFORE_MARKET, EVT_TIME_OPENING_CALL,
                     EVT_TIME_MARKET_OPEN, EVT_AI_DECISION_READY]:
            event_bus.off(evt)

    def _on_ai_decision(self, data):
        """AI 决策回调"""
        if "approved" in data:
            self.filter_by_ai(data["approved"])
