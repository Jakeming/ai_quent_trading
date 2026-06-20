"""
事件总线 — 核心通信组件

解耦模块间依赖，所有模块通过事件通信：
  scheduler  ──→  event_bus  ──→  strategy / risk / execution

用法：
    from core.event_bus import event_bus

    def on_price_update(data):
        print(f"价格更新: {data}")

    event_bus.on("price_updated", on_price_update)
    event_bus.emit("price_updated", {"stock": "600519", "price": 185.0})
"""
from typing import Callable, Dict, List, Any
from loguru import logger
from datetime import datetime


class EventBus:
    """事件总线（单例模式）"""

    def __init__(self):
        self._handlers: Dict[str, List[Callable]] = {}
        self._history: List[dict] = []
        self._max_history = 1000

    def on(self, event: str, handler: Callable):
        """注册事件监听"""
        if event not in self._handlers:
            self._handlers[event] = []
        self._handlers[event].append(handler)
        logger.debug(f"事件监听注册: {event} → {handler.__name__}")

    def off(self, event: str, handler: Callable = None):
        """移除事件监听"""
        if event not in self._handlers:
            return
        if handler is None:
            self._handlers[event].clear()
        else:
            self._handlers[event] = [
                h for h in self._handlers[event] if h is not handler
            ]

    def emit(self, event: str, data: Any = None):
        """触发事件"""
        self._history.append({
            "event": event, "data": data, "time": datetime.now(),
        })
        if len(self._history) > self._max_history:
            self._history.pop(0)

        handlers = self._handlers.get(event, [])
        if not handlers:
            return

        for handler in handlers:
            try:
                handler(data)
            except Exception as e:
                logger.error(f"事件处理异常 [{event} → {handler.__name__}]: {e}")

    def once(self, event: str, handler: Callable):
        """一次性监听"""
        def wrapper(data):
            handler(data)
            self.off(event, wrapper)
        self.on(event, wrapper)

    def get_history(self, event: str = None, limit: int = 10) -> List[dict]:
        records = self._history
        if event:
            records = [r for r in records if r["event"] == event]
        return records[-limit:]

    def clear_history(self):
        self._history.clear()


# ============ 预定义事件常量 ============

# 系统生命周期
EVT_SYSTEM_START = "system.start"
EVT_SYSTEM_SHUTDOWN = "system.shutdown"
EVT_SYSTEM_ERROR = "system.error"

# 时间驱动
EVT_TIME_BEFORE_MARKET = "time.before_market"       # 9:00
EVT_TIME_OPENING_CALL = "time.opening_call"          # 9:15
EVT_TIME_MARKET_OPEN = "time.market_open"           # 9:30
EVT_TIME_AFTER_MARKET = "time.after_market"         # 15:00+
EVT_TIME_POST_MARKET_ANALYSIS = "time.post_market_analysis"

# 交易
EVT_ORDER_CREATED = "order.created"
EVT_ORDER_FILLED = "order.filled"
EVT_ORDER_CANCELLED = "order.cancelled"
EVT_ORDER_FAILED = "order.failed"

# 策略
EVT_STRATEGY1_READY = "strategy1.ready"
EVT_STRATEGY1_FILL_CHECK = "strategy1.fill_check"
EVT_STRATEGY2_TRIGGER = "strategy2.trigger"
EVT_STRATEGY2_CANCEL = "strategy2.cancel"

# 风控
EVT_RISK_STOP_LOSS = "risk.stop_loss"
EVT_RISK_DAILY_LIMIT = "risk.daily_limit"
EVT_RISK_CIRCUIT_BREAK = "risk.circuit_break"
EVT_RISK_STATUS_CHANGE = "risk.status_change"

# AI
EVT_AI_ANALYSIS_DONE = "ai.analysis_done"
EVT_AI_DECISION_READY = "ai.decision_ready"

# 状态
EVT_STATE_CHANGED = "state.changed"
EVT_STOCK_STATE_CHANGED = "stock.state.changed"

# 数据
EVT_DATA_UPDATED = "data.updated"


# 全局单例
event_bus = EventBus()
