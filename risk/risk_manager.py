"""
风控管理器 — 全局风控总控

功能：
- 单日最大亏损限额
- 总仓位上限
- 开盘过滤（涨幅不足 +3% 跳过）
- 熔断机制
- 风控状态通知
"""
from typing import Dict, Optional, List
from datetime import datetime, date
from dataclasses import dataclass
from loguru import logger

from core.event_bus import (
    event_bus, EVT_RISK_DAILY_LIMIT, EVT_RISK_CIRCUIT_BREAK,
    EVT_RISK_STATUS_CHANGE, EVT_SYSTEM_ERROR,
)
from core.state_machine import system_state, stock_states, SystemState


class RiskStatus:
    """风控状态"""
    NORMAL = "normal"
    WARNING = "warning"    # 接近限额
    TRIGGERED = "triggered"  # 已触发限制
    CIRCUIT_BREAK = "circuit_break"  # 熔断


@dataclass
class RiskConfig:
    """风控参数配置"""
    # 日亏损限额
    max_daily_loss_paper: float = 5000.0       # 模拟盘日亏损限额（元）
    max_daily_loss_live_pct: float = 0.05      # 实盘日亏损比例（账户总值 %）

    # 仓位控制
    max_single_stock_ratio: float = 0.05       # 单股最大仓位（模拟盘）
    max_single_stock_ratio_live: float = 0.50  # 单股最大仓位（实盘）
    max_total_position_ratio: float = 0.50     # 总仓位上限（模拟盘）
    max_total_position_ratio_live: float = 1.0 # 总仓位上限（实盘）

    # 止损
    stop_loss_ratio: float = 0.05              # 统一 -5% 止损

    # 开盘过滤
    min_open_change_pct: float = 3.0           # 开盘涨幅不足此值跳过

    # 连续止损熔断
    consecutive_stop_loss_limit: int = 2       # 连续触发止损次数触发熔断


class RiskManager:
    """风控管理器（单例）"""

    def __init__(self, config: RiskConfig = None, is_live: bool = False):
        self.config = config or RiskConfig()
        self.is_live = is_live

        # 当日统计
        self.today_date: Optional[str] = None
        self.daily_pnl: float = 0.0
        self.daily_loss: float = 0.0           # 今日亏损额
        self.daily_profit: float = 0.0         # 今日盈利额
        self.consecutive_stop_losses: int = 0
        self.total_stop_losses: int = 0
        self.total_trades: int = 0

        # 状态
        self.status: str = RiskStatus.NORMAL
        self._circuit_breakers_triggered: List[str] = []
        self._is_circuit_broken: bool = False

        # 初始化
        self._check_new_day()

    def _check_new_day(self):
        """检查是否新交易日"""
        today = datetime.now().strftime("%Y-%m-%d")
        if self.today_date != today:
            self.today_date = today
            self.daily_pnl = 0.0
            self.daily_loss = 0.0
            self.daily_profit = 0.0
            self.consecutive_stop_losses = 0
            self._is_circuit_broken = False
            logger.info(f"风控初始化: 新交易日 {today}")

    def _update_status(self):
        """更新风控状态"""
        old_status = self.status

        if self._is_circuit_broken:
            self.status = RiskStatus.CIRCUIT_BREAK
        elif self.daily_loss >= self._get_daily_loss_limit():
            self.status = RiskStatus.TRIGGERED
        elif self.daily_loss >= self._get_daily_loss_limit() * 0.8:
            self.status = RiskStatus.WARNING
        else:
            self.status = RiskStatus.NORMAL

        if self.status != old_status:
            event_bus.emit(EVT_RISK_STATUS_CHANGE, {
                "from": old_status,
                "to": self.status,
                "daily_pnl": self.daily_pnl,
            })
            logger.info(f"风控状态变更: {old_status} → {self.status}")

    def _get_daily_loss_limit(self) -> float:
        """获取日亏损限额"""
        if self.is_live:
            # 实盘：按账户总值的百分比
            from data.fetcher import INITIAL_CAPITAL
            capital = 6000.0  # 实盘初始资金
            return capital * self.config.max_daily_loss_live_pct
        return self.config.max_daily_loss_paper

    # ========= 交易前检查 =========

    def can_trade(self) -> bool:
        """检查是否允许继续交易"""
        self._check_new_day()

        if self._is_circuit_broken:
            logger.warning("风控熔断已触发，禁止交易")
            return False

        if self.daily_loss >= self._get_daily_loss_limit():
            logger.warning(f"日亏损已达限额 ({self.daily_loss:.0f}元)，禁止交易")
            event_bus.emit(EVT_RISK_DAILY_LIMIT, {
                "loss": self.daily_loss,
                "limit": self._get_daily_loss_limit(),
            })
            return False

        return True

    def can_open_position(self, stock_code: str, price: float,
                          capital: float) -> tuple:
        """检查是否可开仓

        Args:
            stock_code: 股票代码
            price: 买入价格
            capital: 当前可用资金

        Returns:
            (allowed: bool, max_shares: int, reason: str)
        """
        if not self.can_trade():
            return False, 0, "风控禁止交易"

        # 计算单股最大可买金额
        max_per_stock_ratio = (
            self.config.max_single_stock_ratio_live
            if self.is_live
            else self.config.max_single_stock_ratio
        )
        max_amount = capital * max_per_stock_ratio
        max_shares = int(max_amount / (price * 100)) * 100  # 整手

        if max_shares <= 0:
            return False, 0, "资金不足（不够一手）"

        # 总仓位检查
        positions = stock_states.get_active_positions()
        total_invested = sum(p.entry_price * p.volume for p in positions)

        max_total_ratio = (
            self.config.max_total_position_ratio_live
            if self.is_live
            else self.config.max_total_position_ratio
        )
        max_total = capital * max_total_ratio

        if total_invested + price * max_shares > max_total:
            return False, 0, "总仓位已达上限"

        return True, max_shares, "OK"

    def check_open_price(self, open_change_pct: float) -> bool:
        """开盘价格过滤

        Args:
            open_change_pct: 开盘涨幅（%）

        Returns:
            True = 可交易, False = 跳过
        """
        if open_change_pct < self.config.min_open_change_pct:
            logger.info(f"开盘过滤: 涨幅 {open_change_pct}% < {self.config.min_open_change_pct}%，跳过")
            return False
        return True

    # ========= 交易后记录 =========

    def record_trade(self, pnl: float):
        """记录交易盈亏

        Args:
            pnl: 本次交易盈亏（正=盈利，负=亏损）
        """
        self._check_new_day()
        self.total_trades += 1
        self.daily_pnl += pnl

        if pnl < 0:
            self.daily_loss += abs(pnl)
            self.consecutive_stop_losses += 1
            self.total_stop_losses += 1

            # 检查连续止损熔断
            if self.consecutive_stop_losses >= self.config.consecutive_stop_loss_limit:
                self._trigger_circuit_breaker("连续止损")
        else:
            self.daily_profit += pnl
            self.consecutive_stop_losses = 0  # 盈利后重置计数

        self._update_status()

    def _trigger_circuit_breaker(self, reason: str):
        """触发熔断"""
        self._is_circuit_broken = True
        self._circuit_breakers_triggered.append({
            "time": datetime.now().strftime("%H:%M:%S"),
            "reason": reason,
        })
        self._update_status()

        event_bus.emit(EVT_RISK_CIRCUIT_BREAK, {
            "reason": reason,
            "consecutive_losses": self.consecutive_stop_losses,
            "daily_pnl": self.daily_pnl,
        })

        logger.critical(f"熔断触发: {reason}")

    def reset_circuit_breaker(self):
        """人工恢复熔断"""
        self._is_circuit_broken = False
        self.consecutive_stop_losses = 0
        logger.info("熔断已人工恢复")

    # ========= 查询 =========

    def get_status(self) -> dict:
        """获取风控状态"""
        self._check_new_day()
        return {
            "status": self.status,
            "daily_pnl": round(self.daily_pnl, 2),
            "daily_loss": round(self.daily_loss, 2),
            "daily_profit": round(self.daily_profit, 2),
            "daily_loss_limit": self._get_daily_loss_limit(),
            "total_trades": self.total_trades,
            "total_stop_losses": self.total_stop_losses,
            "consecutive_stop_losses": self.consecutive_stop_losses,
            "is_circuit_broken": self._is_circuit_broken,
            "circuit_breakers": self._circuit_breakers_triggered,
            "is_live": self.is_live,
        }


# 全局单例
risk_manager = RiskManager()
