"""
熔断机制 — 异常情况自动保护

触发条件：
1. 连续触发止损达到上限（2 次）
2. 单日亏损达到限额
3. 账户资金异常变动

熔断后：
- 禁止开新仓
- 允许平仓（卖出）
- 发出警报通知
"""
from typing import Dict, Optional
from datetime import datetime
from loguru import logger

from core.event_bus import (
    event_bus, EVT_RISK_CIRCUIT_BREAK, EVT_RISK_DAILY_LIMIT,
    EVT_SYSTEM_ERROR,
)


class CircuitBreaker:
    """熔断器"""

    def __init__(self):
        self._breached = False
        self._breach_time: Optional[str] = None
        self._breach_reason: Optional[str] = None
        self._alert_sent = False

    @property
    def is_breached(self) -> bool:
        return self._breached

    def trigger(self, reason: str, details: dict = None):
        """触发熔断"""
        if self._breached:
            return  # 已熔断，不重复触发

        self._breached = True
        self._breach_time = datetime.now().strftime("%H:%M:%S")
        self._breach_reason = reason

        logger.critical(f"熔断触发: {reason}")

        # 发送熔断事件
        event_bus.emit(EVT_RISK_CIRCUIT_BREAK, {
            "time": self._breach_time,
            "reason": reason,
            "details": details or {},
        })

        # 进入 ERROR 状态
        event_bus.emit(EVT_SYSTEM_ERROR, {
            "type": "circuit_breaker",
            "message": reason,
            "details": details or {},
        })

    def reset(self):
        """人工恢复熔断"""
        self._breached = False
        self._breach_time = None
        self._breach_reason = None
        self._alert_sent = False
        logger.info("熔断已人工恢复")

    def get_status(self) -> dict:
        return {
            "breached": self._breached,
            "time": self._breach_time,
            "reason": self._breach_reason,
        }


# 全局单例，与 risk_manager 联动
circuit_breaker = CircuitBreaker()
