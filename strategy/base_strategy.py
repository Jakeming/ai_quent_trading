"""
策略基类 — 所有策略的抽象接口
"""
from abc import ABC, abstractmethod
from typing import List, Dict, Optional, Any
from datetime import datetime
from loguru import logger


class BaseStrategy(ABC):
    """策略基类"""

    def __init__(self, name: str):
        self.name = name
        self.enabled = True
        self._stats = {
            "total_signals": 0,
            "executed_trades": 0,
            "last_run": None,
        }

    @abstractmethod
    def on_start(self):
        """策略启动时调用"""
        pass

    @abstractmethod
    def on_data(self, data: List[Dict]):
        """数据更新时调用

        Args:
            data: 涨停股票列表
        """
        pass

    @abstractmethod
    def on_tick(self):
        """盘中定时调用（循环任务）"""
        pass

    @abstractmethod
    def on_shutdown(self):
        """策略关闭时调用"""
        pass

    def get_stats(self) -> Dict:
        return {**self._stats}

    def log(self, msg: str, level: str = "INFO"):
        """带策略名的日志"""
        getattr(logger, level.lower(), logger.info)(f"[{self.name}] {msg}")
