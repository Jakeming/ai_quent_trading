"""
止损模块 — 持仓止损监控

规则：
- 固定 -5% 止损（统一适用于策略一和策略二）
- 盘中实时监控持仓价格
- 触发后发送卖出事件
"""
from typing import Dict, Optional, List
from datetime import datetime
from dataclasses import dataclass
from loguru import logger

from core.event_bus import event_bus, EVT_RISK_STOP_LOSS, EVT_ORDER_CREATED
from core.state_machine import stock_states, StockState


@dataclass
class StopLossRecord:
    """止损记录"""
    code: str
    name: str
    entry_price: float
    stop_price: float
    current_price: float
    loss_pct: float
    trigger_time: str


class StopLossMonitor:
    """止损监控器"""

    def __init__(self, stop_loss_ratio: float = 0.05):
        self.stop_loss_ratio = stop_loss_ratio
        self.triggered_records: List[StopLossRecord] = []

    def check(self, price_data: Dict[str, float]) -> List[StopLossRecord]:
        """检查所有持仓是否触发止损

        Args:
            price_data: { stock_code: current_price }

        Returns:
            本次触发的止损记录列表
        """
        triggered = []

        for position in stock_states.get_active_positions():
            code = position.code
            current_price = price_data.get(code)

            if current_price is None or current_price <= 0:
                continue

            if position.entry_price <= 0:
                continue

            loss_pct = (current_price - position.entry_price) / position.entry_price

            if loss_pct <= -self.stop_loss_ratio:
                stop_price = position.entry_price * (1 - self.stop_loss_ratio)

                record = StopLossRecord(
                    code=code,
                    name=position.name,
                    entry_price=position.entry_price,
                    stop_price=stop_price,
                    current_price=current_price,
                    loss_pct=round(loss_pct * 100, 2),
                    trigger_time=datetime.now().strftime("%H:%M:%S"),
                )
                triggered.append(record)
                self.triggered_records.append(record)

                logger.warning(
                    f"止损触发: {code} {position.name} "
                    f"入场 {position.entry_price} → 现价 {current_price} "
                    f"({loss_pct * 100:.2f}%)"
                )

                event_bus.emit(EVT_RISK_STOP_LOSS, {
                    "code": code,
                    "name": position.name,
                    "entry_price": position.entry_price,
                    "current_price": current_price,
                    "stop_price": stop_price,
                    "loss_pct": round(loss_pct * 100, 2),
                })

                event_bus.emit(EVT_ORDER_CREATED, {
                    "code": code,
                    "name": position.name,
                    "action": "SELL",
                    "price": current_price,
                    "type": "market",
                    "strategy": "stop_loss",
                    "time": datetime.now().strftime("%H:%M:%S"),
                })

        return triggered

    def get_today_triggered(self) -> List[StopLossRecord]:
        return self.triggered_records

    def reset(self):
        self.triggered_records.clear()


# 全局单例
stop_loss_monitor = StopLossMonitor()
