"""
定时调度器 — 时间驱动的事件触发器

在指定时间触发事件总线事件，支持：
- 一次性定时任务
- 每日周期任务
- 盘中循环任务

用法：
    from core.scheduler import scheduler
    from core.event_bus import EVT_TIME_BEFORE_MARKET

    scheduler.daily_at("09:00", EVT_TIME_BEFORE_MARKET)
    scheduler.daily_at("09:15", EVT_TIME_OPENING_CALL)
    scheduler.start()

    或直接触发：
    scheduler.trigger("15:00")  # 手动触发
"""
import time
import threading
from datetime import datetime, time as dtime
from typing import Dict, List, Callable, Optional
from dataclasses import dataclass
from loguru import logger

from core.event_bus import event_bus


@dataclass
class ScheduledTask:
    """定时任务"""
    time_str: str          # "HH:MM" 格式
    event: str             # 触发事件名
    enabled: bool = True
    last_triggered: Optional[str] = None  # 上次触发日期 "YYYY-MM-DD"


class Scheduler:
    """定时调度器（单例）"""

    def __init__(self):
        self._tasks: List[ScheduledTask] = []
        self._interval_tasks: List[Callable] = []  # 盘中循环任务
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._market_open = False  # 盘中标志

    def daily_at(self, time_str: str, event: str):
        """注册每日定时事件

        Args:
            time_str: "HH:MM" 格式（24小时）
            event: 触发的事件名
        """
        # 验证格式
        try:
            datetime.strptime(time_str, "%H:%M")
        except ValueError:
            raise ValueError(f"时间格式错误（需 HH:MM）: {time_str}")

        self._tasks.append(ScheduledTask(time_str=time_str, event=event))
        logger.info(f"定时任务注册: {time_str} → {event}")
        return self

    def every(self, interval_seconds: int, callback: Callable):
        """注册盘中循环任务

        Args:
            interval_seconds: 间隔秒数
            callback: 回调函数
        """
        self._interval_tasks.append({
            "interval": interval_seconds,
            "callback": callback,
            "last_run": 0,
        })
        logger.info(f"循环任务注册: 每 {interval_seconds}s → {callback.__name__}")

    def start(self):
        """启动调度器（阻塞当前线程）"""
        if self._running:
            logger.warning("调度器已在运行")
            return

        self._running = True
        logger.info("调度器启动")

        while self._running:
            now = datetime.now()
            today_str = now.strftime("%Y-%m-%d")
            time_str = now.strftime("%H:%M")

            # 检查定时任务
            for task in self._tasks:
                if not task.enabled:
                    continue
                if task.time_str == time_str and task.last_triggered != today_str:
                    logger.info(f"⏰ 定时触发: {task.time_str} → {task.event}")
                    event_bus.emit(task.event, {"time": time_str})
                    task.last_triggered = today_str

            # 检查循环任务
            if self._market_open:
                for t in self._interval_tasks:
                    if time.time() - t["last_run"] >= t["interval"]:
                        try:
                            t["callback"]()
                        except Exception as e:
                            logger.error(f"循环任务异常 [{t['callback'].__name__}]: {e}")
                        t["last_run"] = time.time()

            # 每秒检查一次
            time.sleep(1)

    def start_async(self):
        """异步启动调度器（后台线程）"""
        if self._running:
            return
        self._thread = threading.Thread(target=self.start, daemon=True)
        self._thread.start()
        logger.info("调度器异步启动")

    def stop(self):
        """停止调度器"""
        self._running = False
        logger.info("调度器停止")

    def trigger(self, time_str: str):
        """手动触发指定时间的任务

        Args:
            time_str: "HH:MM" 格式
        """
        for task in self._tasks:
            if task.time_str == time_str:
                event_bus.emit(task.event, {"time": time_str, "manual": True})
                task.last_triggered = datetime.now().strftime("%Y-%m-%d")

    def set_market_status(self, is_open: bool):
        """设置盘中状态"""
        self._market_open = is_open

    def get_tasks(self) -> List[dict]:
        """获取任务列表"""
        return [
            {"time": t.time_str, "event": t.event, "enabled": t.enabled}
            for t in self._tasks
        ]

    @property
    def is_running(self) -> bool:
        return self._running


# ============ 交易时间常量 ============

TRADING_SCHEDULE = {
    "08:55": "系统提前启动，登录同花顺",
    "09:00": "盘前准备（数据预取、AI 盘前分析）",
    "09:15": "集合竞价·策略一挂单",
    "09:30": "开盘·核查成交·撤未成交转策略二",
    "盘中": "策略二监控 / 止损 / 风控",
    "14:50": "卖出日默认清仓",
    "15:00": "收盘·盘后分析",
}


# 全局单例
scheduler = Scheduler()
