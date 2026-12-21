"""
最小模型工厂：按 ModelConfig 构造 LangChain 的 BaseChatModel 实例
"""

from __future__ import annotations

from typing import Any

from langchain_core.language_models import BaseChatModel

from l_harness.config import AppConfig, get_app_config
from l_harness.reflection import resolve_class

# 只描述模型配置本身、不能传给 LangChain 构造函数的元数据字段
_MODEL_METADATA_FIELDS: frozenset[str] = frozenset(
    {
        "use",
        "name",
        "display_name",
        "description",
    }
)


def create_chat_model(
    name: str | None = None,
    *,
    app_config: AppConfig | None = None,
    model_overrides: dict[str, Any] | None = None,
    **kwargs: Any,
) -> BaseChatModel:
    """按配置名创建 LangChain 聊天模型实例，是模型接入层唯一的对外出口

    Args:
        name: 模型配置名；为 None 时使用 config.yaml 中的第一个模型。
        app_config: 显式传入的应用配置；省略时使用进程缓存的 get_app_config()。
        model_overrides: 调用方覆盖项（如 temperature / max_tokens），None 值会被忽略。
        **kwargs: 直接传给模型构造函数的参数，优先级高于配置。

    Returns:
        BaseChatModel 实例。

    Raises:
        ValueError: 没有配置模型，或找不到指定名称的模型。
        ImportError: 模型类路径无法导入。
        TypeError: 模型类路径解析结果不是类。
        ValueError: 模型类路径不是 BaseChatModel 的子类。
    """
    # 步骤 1：定位模型配置，name 为空时使用第一个模型
    config = app_config or get_app_config()
    if not config.models:
        raise ValueError("No models are configured in config.yaml")
    if name is None:
        name = config.models[0].name
    model_config = config.get_model_config(name)
    if model_config is None:
        raise ValueError(f"Model {name!r} not found in config")

    # 步骤 2：把字符串类路径解析成 LangChain 模型类
    model_class = resolve_class(model_config.use, BaseChatModel)

    # 步骤 3：剥离元数据并去掉 None，剩下的字段就是 provider 构造函数参数
    settings = model_config.model_dump(exclude_none=True, exclude=set(_MODEL_METADATA_FIELDS))

    # 步骤 4：叠加调用方覆盖项，None 不覆盖配置值
    if model_overrides:
        settings.update({key: value for key, value in model_overrides.items() if value is not None})

    # 步骤 5：显式传入的 kwargs 优先级最高，同样忽略 None
    settings.update({key: value for key, value in kwargs.items() if value is not None})

    # 步骤 6：实例化并返回
    return model_class(**settings)
