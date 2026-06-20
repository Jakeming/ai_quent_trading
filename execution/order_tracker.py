"""
订单追踪 — 交易全生命周期管理

下单 → 成交 → 平仓 的完整追踪。
记录数据包括：AI 分析关联、回测运行关联、操作日志。
"""
from typing import Dict, Optional, List
from datetime import datetime
from dataclasses import dataclass, field
from enum import Enum
from uuid import uuid4
from loguru import logger

from core.event_bus import (
    event_bus, EVT_ORDER_CREATED, EVT_ORDER_FILLED,
    EVT_ORDER_CANCELLED, EVT_ORDER_FAILED,
)
from core.state_machine import stock_states, StockState


class OrderStatus(Enum):
    PENDING = "PENDING"
    PARTIAL_FILLED = "PARTIAL_FILLED"
    FILLED = "FILLED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"


class OrderDirection(Enum):
    BUY = "BUY"
    SELL = "SELL"


@dataclass
class Order:
    """订单"""
    order_id: str = field(default_factory=lambda: uuid4().hex[:12])
    stock_code: str = ""
    stock_name: str = ""
    direction: str = ""               # BUY / SELL
    strategy: str = ""                # strategy1 / strategy2 / stop_loss / manual
    order_price: float = 0.0
    order_volume: int = 0
    order_time: Optional[datetime] = None
    filled_price: float = 0.0
    filled_volume: int = 0
    status: str = OrderStatus.PENDING.value
    trade_date: str = ""
    ai_analysis_id: int = 0
    ai_platform: str = ""
    ai_suggestion: str = ""
    backtest_run_id: str = ""
    memo: str = ""


class OrderTracker:
    """订单追踪器"""

    def __init__(self):
        self._active_orders: Dict[str, Order] = {}    # order_id → Order
        self._history: List[Order] = []

    def create_order(self, data: dict) -> str:
        """创建订单

        Args:
            data: {
                code, name, action (BUY/SELL), price,
                type, strategy, time, ...
            }

        Returns:
            order_id
        """
        order = Order(
            stock_code=data.get("code", ""),
            stock_name=data.get("name", ""),
            direction=data.get("action", "BUY"),
            strategy=data.get("strategy", "manual"),
            order_price=data.get("price", 0.0),
            order_volume=data.get("volume", 100),
            order_time=datetime.now(),
            trade_date=datetime.now().strftime("%Y-%m-%d"),
            ai_analysis_id=data.get("ai_analysis_id", 0),
            ai_platform=data.get("ai_platform", ""),
            ai_suggestion=data.get("ai_suggestion", ""),
            backtest_run_id=data.get("backtest_run_id", ""),
            memo=data.get("memo", ""),
        )

        self._active_orders[order.order_id] = order
        self._log_operation(order, "挂单")

        return order.order_id

    def update_fill(self, order_id: str, filled_price: float,
                    filled_volume: int, status: str = "FILLED"):
        """更新成交信息

        Args:
            order_id: 订单 ID
            filled_price: 成交价格
            filled_volume: 成交数量
            status: FILLED / PARTIAL_FILLED / CANCELLED / FAILED
        """
        order = self._active_orders.get(order_id)
        if not order:
            logger.warning(f"订单不存在: {order_id}")
            return

        order.filled_price = filled_price
        order.filled_volume = filled_volume
        order.status = status

        if status == "FILLED":
            if order.direction == "BUY":
                stock_states.transition(
                    order.stock_code, StockState.FILLED,
                    entry_price=filled_price,
                    volume=filled_volume,
                )
            elif order.direction == "SELL":
                stock_states.transition(
                    order.stock_code, StockState.SOLD,
                    sold_price=filled_price,
                )

            event_bus.emit(EVT_ORDER_FILLED, {
                "order_id": order_id,
                "code": order.stock_code,
                "direction": order.direction,
                "price": filled_price,
                "volume": filled_volume,
            })
            self._log_operation(order, f"成交 {filled_volume}股 @ {filled_price}")

        elif status == "CANCELLED":
            event_bus.emit(EVT_ORDER_CANCELLED, {"order_id": order_id})
            self._log_operation(order, "撤单")

        elif status == "FAILED":
            event_bus.emit(EVT_ORDER_FAILED, {
                "order_id": order_id,
                "memo": order.memo,
            })
            self._log_operation(order, f"失败: {order.memo}")

        # 如果订单结束，移出活跃列表
        if status in ("FILLED", "CANCELLED", "FAILED"):
            self._history.append(order)
            del self._active_orders[order_id]

    def get_order(self, order_id: str) -> Optional[Order]:
        return self._active_orders.get(order_id)

    def get_active_orders(self) -> List[Order]:
        return list(self._active_orders.values())

    def get_history(self, limit: int = 50) -> List[Order]:
        return self._history[-limit:]

    def get_position_summary(self) -> dict:
        """获取持仓汇总"""
        positions = stock_states.get_active_positions()
        total_cost = sum(p.entry_price * p.volume for p in positions)
        return {
            "position_count": len(positions),
            "total_cost": total_cost,
            "positions": [
                {
                    "code": p.code,
                    "name": p.name,
                    "price": p.entry_price,
                    "volume": p.volume,
                    "strategy": p.strategy,
                }
                for p in positions
            ],
        }

    def _log_operation(self, order: Order, action: str):
        """记录操作日志"""
        logger.info(
            f"[操作] {action} | {order.stock_code} {order.stock_name} "
            f"| {order.direction} | 策略: {order.strategy} "
            f"| 价格: {order.order_price} | 数量: {order.order_volume}"
        )

    def reset(self):
        self._active_orders.clear()
        self._history.clear()


# 全局单例
order_tracker = OrderTracker()

# 自动监听订单创建事件
def _on_order_created(data):
    order_tracker.create_order(data)

event_bus.on(EVT_ORDER_CREATED, _on_order_created)
