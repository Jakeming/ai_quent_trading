"""
AI 平台处理器工厂
根据平台配置自动选择合适的处理器
"""
from typing import Dict
from .base import BaseHandler
from .textarea import TextareaHandler
from .contenteditable import ContentEditableHandler


def create_handler(platform_config) -> BaseHandler:
    """根据平台配置创建对应的处理器实例"""
    name = platform_config.name

    # 每个平台指定对应的处理器类型
    handler_map = {
        "deepseek": TextareaHandler,
        "kimi": TextareaHandler,
        "tongyi": TextareaHandler,
        "yiyan": ContentEditableHandler,
        "doubao": TextareaHandler,
    }

    handler_cls = handler_map.get(name, TextareaHandler)
    return handler_cls(platform_config)
