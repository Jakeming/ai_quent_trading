"""
loguru 兼容模块 — 当真实 loguru 未安装时作为回退
"""
import sys, os
from pathlib import Path

# 检查真实 loguru
try:
    # 排除当前文件所在目录
    _this_dir = os.path.dirname(os.path.abspath(__file__))
    _orig_path = sys.path[:]
    sys.path = [p for p in sys.path if p != _this_dir]
    from loguru import logger as _real_logger
    sys.path = _orig_path
    logger = _real_logger
except ImportError:
    sys.path = _orig_path
    import logging, datetime

    class _FallbackLogger:
        def __init__(self):
            self._logger = logging.getLogger("ai_quant")
            self._logger.setLevel(logging.DEBUG)
            if not self._logger.handlers:
                import sys as _sys
                _h = logging.StreamHandler(_sys.stdout)
                _h.setFormatter(logging.Formatter(
                    '%(asctime)s.%(msecs)03d | %(levelname)-7s | %(message)s',
                    datefmt='%Y-%m-%d %H:%M:%S'
                ))
                self._logger.addHandler(_h)

        def debug(self, msg, *a, **kw): self._logger.debug(self._fmt(msg, a))
        def info(self, msg, *a, **kw): self._logger.info(self._fmt(msg, a))
        def warning(self, msg, *a, **kw): self._logger.warning(self._fmt(msg, a))
        def error(self, msg, *a, **kw): self._logger.error(self._fmt(msg, a))
        def success(self, msg, *a, **kw): self._logger.info(f"[OK] {self._fmt(msg, a)}")
        def exception(self, msg, *a, **kw): self._logger.exception(self._fmt(msg, a))
        def remove(self): pass
        def add(self, *a, **kw): pass

        @staticmethod
        def _fmt(msg, args):
            return msg % args if args else msg

    logger = _FallbackLogger()
