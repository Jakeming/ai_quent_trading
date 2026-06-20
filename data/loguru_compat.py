"""
Loguru 兼容层
当 loguru 未安装时，使用标准 logging 模块替代
"""
import sys
import logging
from typing import Any


class FallbackLogger:
    """标准 logging 封装，兼容 loguru 接口"""

    def __init__(self):
        self._logger = logging.getLogger("ai_quant")
        self._logger.setLevel(logging.DEBUG)

        # 控制台输出
        if not self._logger.handlers:
            handler = logging.StreamHandler(sys.stdout)
            handler.setFormatter(logging.Formatter(
                '%(asctime)s.%(msecs)03d | %(levelname)-7s | %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            ))
            self._logger.addHandler(handler)

    def debug(self, msg: str, *args: Any, **kwargs: Any):
        self._logger.debug(self._fmt(msg, args))

    def info(self, msg: str, *args: Any, **kwargs: Any):
        self._logger.info(self._fmt(msg, args))

    def warning(self, msg: str, *args: Any, **kwargs: Any):
        self._logger.warning(self._fmt(msg, args))

    def error(self, msg: str, *args: Any, **kwargs: Any):
        self._logger.error(self._fmt(msg, args))

    def success(self, msg: str, *args: Any, **kwargs: Any):
        """loguru 的 SUCCESS 级别 → logging.INFO"""
        self._logger.info(f"[OK] {self._fmt(msg, args)}")

    def exception(self, msg: str, *args: Any, **kwargs: Any):
        self._logger.exception(self._fmt(msg, args))

    @staticmethod
    def _fmt(msg: str, args: tuple) -> str:
        return msg % args if args else msg


# 尝试导入真实 loguru，失败则用兼容层
try:
    from loguru import logger
except ImportError:
    logger = FallbackLogger()  # type: ignore
