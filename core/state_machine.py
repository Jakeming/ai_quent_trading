"""
双重状态机 — 系统级 + 个股级状态管理

系统级：IDLE → PRE_MARKET → OPENING_CALL → EARLY_TRADING → ACTIVE_TRADING → POST_MARKET → SHUTDOWN
个股级：CANDIDATE → AI_ANALYZING → QUEUED → FILLED → HELD → SOLD

用法：
    from core.state_machine import SystemStateMachine, StockStateMachine

    # 系统状态
    sm = SystemStateMachine()
    sm.transition("PRE_MARKET")

    # 个股状态
    stock = StockStateMachine("600519")
    stock.transition("AI_ANALYZING")
"""
from enum import Enum
from typing import Dict, Optional, Any, List
from datetime import datetime
from dataclasses import dataclass
from loguru import logger

from core.event_bus import event_bus, EVT_STATE_CHANGED, EVT_STOCK_STATE_CHANGED


# ==================== 系统级状态 ====================

class SystemState(Enum):
    """系统级状态"""
    IDLE = "IDLE"                     # 空闲（非交易时段）
    PRE_MARKET = "PRE_MARKET"         # 盘前准备（9:00-9:15）
    OPENING_CALL = "OPENING_CALL"     # 集合竞价（9:15-9:30）
    EARLY_TRADING = "EARLY_TRADING"   # 早盘核查（9:30-10:00）
    ACTIVE_TRADING = "ACTIVE_TRADING" # 盘中监控（10:00-15:00）
    POST_MARKET = "POST_MARKET"       # 盘后分析（15:00+）
    SHUTDOWN = "SHUTDOWN"             # 关闭
    ERROR = "ERROR"                   # 异常


# 状态转换规则
_SYSTEM_TRANSITIONS = {
    SystemState.IDLE:            [SystemState.PRE_MARKET, SystemState.ERROR],
    SystemState.PRE_MARKET:      [SystemState.OPENING_CALL, SystemState.ERROR],
    SystemState.OPENING_CALL:    [SystemState.EARLY_TRADING, SystemState.ERROR],
    SystemState.EARLY_TRADING:   [SystemState.ACTIVE_TRADING, SystemState.ERROR],
    SystemState.ACTIVE_TRADING:  [SystemState.POST_MARKET, SystemState.ERROR],
    SystemState.POST_MARKET:     [SystemState.SHUTDOWN, SystemState.ERROR],
    SystemState.SHUTDOWN:        [SystemState.IDLE, SystemState.ERROR],
    SystemState.ERROR:           [s for s in SystemState],  # ERROR 可从任意状态恢复
}


class SystemStateMachine:
    """系统级状态机"""

    def __init__(self):
        self._state = SystemState.IDLE
        self._previous_state: Optional[SystemState] = None
        self._state_start_time = datetime.now()
        self._error_info: Optional[dict] = None

    @property
    def state(self) -> SystemState:
        return self._state

    @property
    def state_name(self) -> str:
        return self._state.value

    def transition(self, target: SystemState, error_info: dict = None):
        """状态转换

        Args:
            target: 目标状态
            error_info: 进入 ERROR 时的错误信息
        """
        # 检查是否合法转换
        if target == SystemState.ERROR:
            # ERROR 状态特殊处理：需要记录信息
            self._error_info = error_info or {}
            logger.error(f"系统进入 ERROR 状态: {self._error_info}")
        else:
            allowed = _SYSTEM_TRANSITIONS.get(self._state, [])
            if target not in allowed:
                logger.warning(
                    f"非法状态转换: {self._state.value} → {target.value}"
                )
                return

        # 执行转换
        self._previous_state = self._state
        self._state = target
        self._state_start_time = datetime.now()

        logger.info(
            f"系统状态: {self._previous_state.value} → {target.value}"
        )

        # 发出事件
        event_bus.emit(EVT_STATE_CHANGED, {
            "from": self._previous_state.value,
            "to": target.value,
            "error": self._error_info,
        })

    def recover_from_error(self, target: SystemState):
        """从 ERROR 恢复

        Args:
            target: 恢复到的目标状态（通常是 ERROR 发生前的阶段）
        """
        if self._state != SystemState.ERROR:
            logger.warning("系统不在 ERROR 状态，无需恢复")
            return

        self._error_info = None
        self.transition(target)

    def is_error(self) -> bool:
        return self._state == SystemState.ERROR

    def get_elapsed_seconds(self) -> float:
        """返回在当前状态的停留秒数"""
        return (datetime.now() - self._state_start_time).total_seconds()

    def can_execute(self, required_state: str) -> bool:
        """检查系统是否处于可执行指定操作的状态

        Args:
            required_state: 所需的状态名（如 "OPENING_CALL"）
        """
        if self._state == SystemState.ERROR:
            return False
        return self._state.value == required_state

    def reset(self):
        """重置到初始状态"""
        self._state = SystemState.IDLE
        self._previous_state = None
        self._error_info = None
        logger.info("系统状态机已重置")


# ==================== 个股级状态 ====================

class StockState(Enum):
    """个股生命周期状态"""
    CANDIDATE = "CANDIDATE"                 # 候选股（通过技术面筛选）
    AI_ANALYZING = "AI_ANALYZING"           # AI 分析中
    AI_APPROVED = "AI_APPROVED"             # AI 推荐买入
    AI_REJECTED = "AI_REJECTED"             # AI 不推荐
    QUEUED = "QUEUED"                       # 已挂单（策略一）
    PARTIAL_FILLED = "PARTIAL_FILLED"       # 部分成交
    FILLED = "FILLED"                       # 已成交（持仓中）
    UNFILLED = "UNFILLED"                   # 未成交
    STRATEGY2_PENDING = "STRATEGY2_PENDING" # 策略二监控中
    HELD = "HELD"                           # 持仓中（含做 T 阶段）
    HOLD_EXTENDED = "HOLD_EXTENDED"         # 延长持有
    SOLD = "SOLD"                           # 已卖出
    EXPIRED = "EXPIRED"                     # 错过窗口/放弃
    REJECTED = "REJECTED"                   # 技术面淘汰


# 个股状态转换规则
_STOCK_TRANSITIONS = {
    StockState.CANDIDATE:         [StockState.AI_ANALYZING, StockState.REJECTED],
    StockState.AI_ANALYZING:      [StockState.AI_APPROVED, StockState.AI_REJECTED],
    StockState.AI_APPROVED:       [StockState.QUEUED, StockState.EXPIRED],
    StockState.AI_REJECTED:       [StockState.EXPIRED],
    StockState.QUEUED:            [StockState.FILLED, StockState.PARTIAL_FILLED,
                                    StockState.UNFILLED],
    StockState.PARTIAL_FILLED:    [StockState.FILLED, StockState.UNFILLED,
                                    StockState.HELD],
    StockState.UNFILLED:          [StockState.STRATEGY2_PENDING, StockState.EXPIRED],
    StockState.STRATEGY2_PENDING: [StockState.HELD, StockState.FILLED,
                                    StockState.EXPIRED],
    StockState.FILLED:            [StockState.HELD],
    StockState.HELD:              [StockState.HOLD_EXTENDED, StockState.SOLD],
    StockState.HOLD_EXTENDED:     [StockState.SOLD],
    StockState.SOLD:              [],
    StockState.EXPIRED:           [],
    StockState.REJECTED:          [],
}


@dataclass
class StockStateRecord:
    """个股状态记录"""
    code: str
    name: str = ""
    state: StockState = StockState.CANDIDATE
    entry_price: float = 0.0
    entry_time: Optional[datetime] = None
    volume: int = 0
    strategy: str = ""           # "strategy1" / "strategy2"
    ai_analysis_id: int = 0
    hold_reason: str = ""
    sold_price: float = 0.0
    sold_time: Optional[datetime] = None
    pnl: float = 0.0             # 盈亏金额
    pnl_pct: float = 0.0         # 盈亏百分比


class StockStateMachine:
    """个股状态机"""

    def __init__(self):
        self._stocks: Dict[str, StockStateRecord] = {}
        self._all_records: List[StockStateRecord] = []  # 历史记录

    def add_candidate(self, code: str, name: str = ""):
        """添加候选股"""
        if code in self._stocks:
            return
        self._stocks[code] = StockStateRecord(code=code, name=name)
        logger.info(f"候选股添加: {code} {name}")

    def transition(self, code: str, target: StockState, **kwargs):
        """个股状态转换

        Args:
            code: 股票代码
            target: 目标状态
            **kwargs: 更新字段（entry_price, volume 等）
        """
        if code not in self._stocks:
            logger.warning(f"个股不存在: {code}")
            return

        record = self._stocks[code]
        current = record.state

        # 检查合法性
        allowed = _STOCK_TRANSITIONS.get(current, [])
        if target not in allowed:
            logger.warning(
                f"非法个股状态转换 [{code}]: {current.value} → {target.value}"
            )
            return

        # 更新字段
        for key, value in kwargs.items():
            if hasattr(record, key):
                setattr(record, key, value)

        # 记录时间
        now = datetime.now()
        if target == StockState.FILLED or target == StockState.HELD:
            if record.entry_price == 0:
                record.entry_time = now
        elif target == StockState.SOLD:
            record.sold_time = now
            # 计算盈亏
            if record.entry_price > 0 and record.volume > 0:
                record.pnl = (record.sold_price - record.entry_price) * record.volume
                record.pnl_pct = (record.sold_price / record.entry_price - 1) * 100

        # 记录旧状态
        old_state = record.state.value
        record.state = target

        # 如果已结束，移出活跃列表
        if target in (StockState.SOLD, StockState.EXPIRED, StockState.REJECTED):
            self._all_records.append(record)
            del self._stocks[code]

        logger.info(f"个股状态 [{code}]: {old_state} → {target.value}")
        event_bus.emit(EVT_STOCK_STATE_CHANGED, {
            "code": code,
            "name": record.name,
            "from": old_state,
            "to": target.value,
        })

    def get_stock(self, code: str) -> Optional[StockStateRecord]:
        return self._stocks.get(code)

    def get_stocks_by_state(self, state: StockState) -> List[StockStateRecord]:
        return [
            s for s in self._stocks.values() if s.state == state
        ]

    def get_active_positions(self) -> List[StockStateRecord]:
        """获取当前持仓（HELD / HOLD_EXTENDED）"""
        return [
            s for s in self._stocks.values()
            if s.state in (StockState.HELD, StockState.HOLD_EXTENDED)
        ]

    def get_all_candidates(self) -> List[StockStateRecord]:
        return [
            s for s in self._stocks.values()
            if s.state in (StockState.CANDIDATE, StockState.AI_ANALYZING,
                          StockState.AI_APPROVED, StockState.STRATEGY2_PENDING)
        ]

    def get_history(self) -> List[StockStateRecord]:
        return self._all_records

    @property
    def position_count(self) -> int:
        """当前持仓数"""
        return len(self.get_active_positions())

    @property
    def total_trades_today(self) -> int:
        """今日总成交数"""
        today = datetime.now().date()
        return sum(
            1 for r in self._all_records
            if r.entry_time and r.entry_time.date() == today
        )

    def reset(self):
        """重置所有状态"""
        # 将活跃持仓归档
        for record in self._stocks.values():
            if record.state in (StockState.HELD, StockState.HOLD_EXTENDED):
                record.state = StockState.SOLD
            self._all_records.append(record)

        self._stocks.clear()
        logger.info("个股状态机已重置")


# 全局单例
system_state = SystemStateMachine()
stock_states = StockStateMachine()
