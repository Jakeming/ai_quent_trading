"""
同花顺交易客户端自动化（适配平安证券）

通过模拟键盘快捷键操作同花顺客户端：
- F12: 打开交易客户端
- F1: 买入 | F2: 卖出 | F3: 撤单 | F4: 查询
- 通过 F4 查询界面 + 剪贴板获取成交回报

券商特定数据目录：
  mx_508621458\平安证券\ — 平安证券加密二进制数据文件
  交易数据通过 F4 查询界面获取，不直接解析加密文件
"""
import time
import os
import json
import subprocess
from typing import Dict, List, Optional, Tuple
from pathlib import Path
from datetime import datetime
from loguru import logger

from core.event_bus import (
    event_bus, EVT_ORDER_CREATED, EVT_ORDER_FILLED,
    EVT_SYSTEM_ERROR,
)
from execution.order_tracker import order_tracker, OrderStatus


# ==================== 同花顺快捷键映射 ====================

THS_SHORTCUTS = {
    "open_client": "F12",
    "buy": "F1",
    "sell": "F2",
    "cancel": "F3",
    "cancel_all": "z",
    "cancel_buy": "x",
    "cancel_sell": "c",
    "cancel_last": "g",
    "cancel_selected": "del",
    "query": "F4",
}


# ==================== 键盘模拟层 ====================

class KeyboardSimulator:
    """键盘模拟器（抽象层，支持多种后端）"""

    def __init__(self, backend: str = "auto"):
        self.backend = backend
        self._initialized = False

    def init(self):
        """初始化键盘后端"""
        if self._initialized:
            return

        if self.backend == "auto":
            # 优先使用 keyboard 库
            try:
                import keyboard
                self._press = lambda k: keyboard.press_and_release(k)
                self._write = lambda t: keyboard.write(t)
                self.backend = "keyboard"
                logger.info("键盘后端: keyboard")
            except ImportError:
                # 降级为 pyautogui
                try:
                    import pyautogui
                    self._press = lambda k: pyautogui.press(k)
                    self._write = lambda t: pyautogui.write(t)
                    self.backend = "pyautogui"
                    logger.info("键盘后端: pyautogui")
                except ImportError:
                    logger.error("无可用键盘后端，请安装 keyboard 或 pyautogui")
                    raise

        self._initialized = True

    def press(self, key: str):
        """按一个键"""
        self.init()
        self._press(key)
        time.sleep(0.3)

    def write(self, text: str):
        """输入文字"""
        self.init()
        self._write(text)
        time.sleep(0.2)

    def press_combination(self, *keys: str):
        """组合键"""
        self.init()
        if self.backend == "keyboard":
            import keyboard
            keyboard.press_and_release("+".join(keys))
        else:
            import pyautogui
            pyautogui.hotkey(*keys)
        time.sleep(0.3)


# ==================== 同花顺数据读取（通过剪贴板） ====================

class ClipboardReader:
    """剪贴板读取器（从 F4 查询界面复制数据）"""

    def __init__(self):
        self._backend = None
        self._init_backend()

    def _init_backend(self):
        """初始化剪贴板后端"""
        # Windows: 使用 pyperclip 或 ctypes
        try:
            import pyperclip
            self._backend = "pyperclip"
            self._get = pyperclip.paste
            self._set = pyperclip.copy
            logger.info("剪贴板后端: pyperclip")
            return
        except ImportError:
            pass

        # 降级: ctypes (Windows 内置)
        try:
            import ctypes
            CF_TEXT = 1
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32

            def paste():
                user32.OpenClipboard(0)
                if user32.IsClipboardFormatAvailable(CF_TEXT):
                    handle = user32.GetClipboardData(CF_TEXT)
                    text = ctypes.c_char_p(handle).value
                    user32.CloseClipboard()
                    return text.decode('gbk', errors='ignore') if text else ""
                user32.CloseClipboard()
                return ""

            self._backend = "ctypes"
            self._get = paste
            logger.info("剪贴板后端: ctypes (Windows)")
            return
        except:
            pass

        logger.warning("无可用剪贴板后端，请安装 pyperclip: pip install pyperclip")

    def read(self) -> str:
        """读取剪贴板内容"""
        if not self._get:
            return ""
        try:
            return self._get()
        except Exception as e:
            logger.warning(f"读取剪贴板失败: {e}")
            return ""

    def copy_from_query(self) -> str:
        """从 F4 查询界面复制数据

        操作：全选 → 复制 → 读取剪贴板
        """
        try:
            import pyautogui
            pyautogui.hotkey("ctrl", "a")
            time.sleep(0.3)
            pyautogui.hotkey("ctrl", "c")
            time.sleep(0.3)
            return self.read()
        except:
            return ""


class ThsDataParser:
    """同花顺数据解析器（基于 F4 查询界面）

    通过 F4 调出查询界面 → 复制数据 → 解析文本
    """

    THS_INSTALL_PATHS = [
        "D:/同花顺软件/同花顺",
        "C:/同花顺", "C:/THS", "D:/THS",
    ]

    def __init__(self, install_path: str = None,
                 broker: str = "平安证券"):
        self.install_path = install_path or self._detect_path()
        self.broker = broker
        self.clipboard = ClipboardReader()

        # Broker-specific data directories (from scan results)
        self.broker_dir = None
        self._detect_broker_dir()

    def _detect_path(self) -> Optional[str]:
        for p in self.THS_INSTALL_PATHS:
            if os.path.exists(p):
                return p
        return None

    def _detect_broker_dir(self):
        """检测券商数据目录"""
        if not self.install_path:
            return

        # 扫描 mx_* 目录下的券商子目录
        mx_dir = Path(self.install_path)
        for d in mx_dir.glob("mx_*"):
            broker_path = d / self.broker
            if broker_path.exists():
                self.broker_dir = str(broker_path)
                logger.info(f"检测到券商数据目录: {self.broker_dir}")
                return

        logger.warning(f"未检测到 {self.broker} 数据目录")

    def parse_position_text(self, text: str) -> List[Dict]:
        """解析持仓文本（从 F4 查询界面复制）

        Args:
            text: 从 F4 窗口复制的文本

        Returns:
            [{code, name, current_price, cost_price, volume, profit_pct}, ...]
        """
        positions = []
        lines = text.strip().split("\n")

        for line in lines:
            # 跳过表头/空行
            if not line.strip() or "代码" in line or "名称" in line:
                continue

            # 尝试按空格/制表符分割
            parts = [p for p in line.replace("\t", " ").split(" ") if p.strip()]
            if len(parts) < 4:
                continue

            # 查找6位股票代码
            code = None
            for p in parts:
                if p.isdigit() and len(p) == 6:
                    code = p
                    break

            if not code:
                continue

            # 解析数字值（尝试找价格和数量）
            numbers = []
            for p in parts:
                try:
                    numbers.append(float(p))
                except ValueError:
                    pass

            position = {
                "code": code,
                "name": parts[parts.index(code) + 1] if code in parts else "",
                "current_price": numbers[0] if len(numbers) > 0 else 0,
                "cost_price": numbers[1] if len(numbers) > 1 else 0,
                "volume": int(numbers[2]) if len(numbers) > 2 else 0,
                "profit_pct": numbers[-1] if len(numbers) > 3 else 0,
            }
            positions.append(position)

        return positions

    def parse_trade_text(self, text: str) -> List[Dict]:
        """解析成交文本

        Returns:
            [{code, name, price, volume, time, bs_flag}, ...]
        """
        trades = []
        lines = text.strip().split("\n")

        for line in lines:
            if not line.strip():
                continue

            parts = [p for p in line.replace("\t", " ").split(" ") if p.strip()]

            code = None
            for p in parts:
                if p.isdigit() and len(p) == 6:
                    code = p
                    break

            if not code:
                continue

            numbers = [float(p) for p in parts if p.replace(".", "").replace("-", "").isdigit()]

            trade = {
                "code": code,
                "name": "",
                "price": numbers[0] if len(numbers) > 0 else 0,
                "volume": int(numbers[1]) if len(numbers) > 1 else 0,
                "time": "",
            }
            trades.append(trade)

        return trades

    def parse_cancel_text(self, text: str) -> List[Dict]:
        """解析撤单列表文本"""
        orders = []
        lines = text.strip().split("\n")
        for line in lines:
            parts = [p for p in line.replace("\t", " ").split(" ") if p.strip()]
            code = None
            for p in parts:
                if p.isdigit() and len(p) == 6:
                    code = p
                    break
            if code:
                orders.append({"code": code, "raw": line.strip()})
        return orders

    def watch_data_file_changes(self) -> Optional[dict]:
        """监控平安证券数据文件变化（检测是否有新成交）

        监控 broker_dir 下文件修改时间来判断是否有新交易数据

        Returns:
            最近修改的文件信息，或 None
        """
        if not self.broker_dir:
            return None

        latest = None
        latest_time = 0

        try:
            for fname in os.listdir(self.broker_dir):
                fpath = os.path.join(self.broker_dir, fname)
                if os.path.isfile(fpath):
                    mtime = os.path.getmtime(fpath)
                    if mtime > latest_time:
                        latest_time = mtime
                        latest = {
                            "file": f"mx_*\\{self.broker}\\{fname}",
                            "size": os.path.getsize(fpath),
                            "modified": datetime.fromtimestamp(mtime).strftime("%H:%M:%S"),
                        }
        except Exception as e:
            logger.warning(f"监控数据目录失败: {e}")

        return latest


# ==================== 同花顺自动化主类 ====================

class ThsAutomator:
    """同花顺自动化控制器"""

    def __init__(self):
        self.keyboard = KeyboardSimulator()
        self.data_parser = ThsDataParser()
        self._client_open = False
        self._retry_count = 3
        self._retry_delay = 10  # 秒

    # ========= 客户端管理 =========

    def open_client(self) -> bool:
        """打开同花顺交易客户端（F12）

        Returns:
            True = 成功
        """
        logger.info("打开同花顺交易客户端...")

        for attempt in range(1, self._retry_count + 1):
            try:
                self.keyboard.press("F12")
                time.sleep(2)
                self._client_open = True
                logger.success("交易客户端已打开")
                return True

            except Exception as e:
                logger.warning(f"打开客户端失败 (尝试 {attempt}/{self._retry_count}): {e}")
                if attempt < self._retry_count:
                    time.sleep(self._retry_delay)
                else:
                    logger.error("无法打开交易客户端")
                    event_bus.emit(EVT_SYSTEM_ERROR, {
                        "type": "ths_client",
                        "message": "打开交易客户端失败",
                    })
                    return False

        return False

    def is_logged_in(self) -> bool:
        """检查是否已登录

        通过查找同花顺进程或窗口来判断
        """
        try:
            import pygetwindow as gw
            windows = gw.getWindowsWithTitle("同花顺")
            return len(windows) > 0
        except ImportError:
            # 无 pygetwindow 时假设已打开
            return self._client_open

    # ========= 交易操作 =========

    def buy(self, code: str, price: float, volume: int) -> Optional[str]:
        """买入操作

        Args:
            code: 股票代码
            price: 委托价格
            volume: 委托数量

        Returns:
            order_id（成功） 或 None（失败）
        """
        logger.info(f"买入: {code} 价格={price} 数量={volume}")

        try:
            # F1 → 输入代码 → 输入价格 → 输入数量 → 回车确认
            self.keyboard.press("F1")
            time.sleep(0.5)
            self.keyboard.write(code)
            time.sleep(0.3)

            # 输入价格（同花顺自动填充最新价，手动修改）
            self.keyboard.write(str(price))
            time.sleep(0.2)

            # Tab 到数量输入框
            self.keyboard.press("tab")
            time.sleep(0.1)
            self.keyboard.write(str(volume))
            time.sleep(0.2)

            # 确认买入
            self.keyboard.press("enter")
            time.sleep(0.5)

            # 记录订单
            order_id = order_tracker.create_order({
                "code": code,
                "action": "BUY",
                "price": price,
                "volume": volume,
                "strategy": "manual",
            })

            logger.success(f"买入委托已提交: {code} {price}×{volume}")
            return order_id

        except Exception as e:
            logger.error(f"买入操作失败 [{code}]: {e}")
            event_bus.emit(EVT_ORDER_CREATED, {
                "code": code,
                "action": "BUY",
                "price": price,
                "strategy": "manual",
                "status": "FAILED",
                "memo": str(e),
            })
            return None

    def sell(self, code: str, price: float, volume: int) -> Optional[str]:
        """卖出操作"""
        logger.info(f"卖出: {code} 价格={price} 数量={volume}")

        try:
            self.keyboard.press("F2")
            time.sleep(0.5)
            self.keyboard.write(code)
            time.sleep(0.3)
            self.keyboard.write(str(price))
            time.sleep(0.2)
            self.keyboard.press("tab")
            time.sleep(0.1)
            self.keyboard.write(str(volume))
            time.sleep(0.2)
            self.keyboard.press("enter")
            time.sleep(0.5)

            order_id = order_tracker.create_order({
                "code": code,
                "action": "SELL",
                "price": price,
                "volume": volume,
                "strategy": "manual",
            })

            logger.success(f"卖出委托已提交: {code} {price}×{volume}")
            return order_id

        except Exception as e:
            logger.error(f"卖出操作失败 [{code}]: {e}")
            return None

    def cancel_all(self) -> bool:
        """全部撤单

        F3 → Z
        """
        logger.info("全部撤单...")

        try:
            self.keyboard.press("F3")
            time.sleep(0.5)
            self.keyboard.press("z")
            time.sleep(0.5)
            logger.success("全部撤单操作已执行")
            return True
        except Exception as e:
            logger.error(f"撤单失败: {e}")
            return False

    def cancel_by_stock(self, code: str) -> bool:
        """按股票代码撤单

        F3 进入撤单界面后操作
        """
        logger.info(f"撤单: {code}")
        try:
            self.keyboard.press("F3")
            time.sleep(0.5)
            # 在撤单列表中定位该股票
            # 具体实现取决于同花顺界面
            self.keyboard.write(code)
            time.sleep(0.2)
            self.keyboard.press("del")
            time.sleep(0.3)
            return True
        except Exception as e:
            logger.error(f"撤单失败 [{code}]: {e}")
            return False

    def query_trades(self) -> List[Dict]:
        """查询当日成交"""
        return self.check_fills()

    def check_fills(self) -> List[Dict]:
        """检查策略一的成交情况

        F4 → 查询当日成交 → 复制数据 → 解析

        Returns:
            成交回报列表
        """
        logger.info("检查策略一成交...")

        try:
            # F4 打开查询界面
            self.keyboard.press("F4")
            time.sleep(1)

            # 先定位到"当日成交"标签（可能需要按方向键）
            # 同花顺 F4 默认为持仓页面，按方向键右可切换到成交
            self.keyboard.press("right")
            time.sleep(0.3)

            # 全选 + 复制
            if self.data_parser.clipboard._backend:
                import pyautogui
                pyautogui.hotkey("ctrl", "a")
                time.sleep(0.2)
                pyautogui.hotkey("ctrl", "c")
                time.sleep(0.3)

                text = self.data_parser.clipboard.read()
                if text.strip():
                    trades = self.data_parser.parse_trade_text(text)
                    logger.info(f"查询到 {len(trades)} 笔成交")
                    return trades

            # 如果剪贴板不可用，通过监控 data 文件变化判断
            file_change = self.data_parser.watch_data_file_changes()
            if file_change:
                logger.info(f"数据目录有更新: {file_change}")
                return [file_change]

            logger.info("未查询到成交数据")
            return []

        except Exception as e:
            logger.warning(f"成交查询失败: {e}")
            return []

    # ========= 批量操作 =========

    def batch_buy(self, orders: List[Dict]) -> List[str]:
        """批量买入

        Args:
            orders: [{code, price, volume}, ...]

        Returns:
            成功提交的 order_id 列表
        """
        order_ids = []

        for order in orders:
            try:
                oid = self.buy(
                    order["code"],
                    order["price"],
                    order["volume"],
                )
                if oid:
                    order_ids.append(oid)
                # 操作间隔，避免太快被限制
                time.sleep(1)
            except Exception as e:
                logger.error(f"批量买入失败 [{order.get('code')}]: {e}")

        return order_ids

    def batch_sell(self, orders: List[Dict]) -> List[str]:
        """批量卖出"""
        order_ids = []

        for order in orders:
            try:
                oid = self.sell(
                    order["code"],
                    order["price"],
                    order["volume"],
                )
                if oid:
                    order_ids.append(oid)
                time.sleep(1)
            except Exception as e:
                logger.error(f"批量卖出失败 [{order.get('code')}]: {e}")

        return order_ids

    def close(self):
        """关闭连接"""
        self._client_open = False
        logger.info("同花顺自动化已关闭")


# 全局单例
ths_automator = ThsAutomator()
