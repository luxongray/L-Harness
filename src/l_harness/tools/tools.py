"""
工具加载与组装：从配置筛选工具、动态加载 Tool 对象并校验去重
"""

from __future__ import annotations

import logging

from langchain_core.tools import BaseTool

from l_harness.config import AppConfig, ToolConfig, get_app_config
from l_harness.reflection import resolve_variable

logger = logging.getLogger(__name__)


def _select_tool_configs(config: AppConfig, groups: list[str] | None) -> list[ToolConfig]:
    """按分组筛选配置中的工具，保持配置顺序；groups 为 None 时不过滤"""
    # 步骤 1：不指定分组时返回全部工具配置
    if groups is None:
        return list(config.tools)

    # 步骤 2：只保留 group 命中指定集合的配置
    group_filter = set(groups)
    return [tool for tool in config.tools if tool.group in group_filter]


def get_available_tools(
    groups: list[str] | None = None,
    *,
    app_config: AppConfig | None = None,
) -> list[BaseTool]:
    """根据配置筛选并加载可用的工具列表

    Args:
        groups: 只加载这些分组的工具；None 表示加载全部。
        app_config: 显式传入的应用配置；省略时使用进程缓存的 get_app_config()。

    Returns:
        去重后的 BaseTool 列表，可直接交给模型 bind_tools()。

    Raises:
        ImportError: 工具对象路径无法导入。
        ValueError: 工具路径解析出的对象不是 BaseTool 实例。
    """
    # 步骤 1：读取配置
    config = app_config or get_app_config()

    # 步骤 2：按分组筛选工具配置
    selected = _select_tool_configs(config, groups)

    # 步骤 3：逐个动态加载 Tool 对象，校验类型后按工具自身 name 去重
    loaded_tools: list[BaseTool] = []
    seen_names: set[str] = set()
    for tool_config in selected:
        tool = resolve_variable(tool_config.use, BaseTool)
        # 配置名与工具对象的 name 不一致时告警，实际绑定以工具自身的 name 为准
        if tool_config.name != tool.name:
            logger.warning(
                "Tool name mismatch: config name %r does not match tool .name %r (use: %s). The tool's own .name will be used.",
                tool_config.name,
                tool.name,
                tool_config.use,
            )
        # 重名工具只保留先加载的那个，避免模型收到二义性的工具 schema
        if tool.name in seen_names:
            logger.warning("Duplicate tool name %r detected and skipped", tool.name)
            continue
        seen_names.add(tool.name)
        loaded_tools.append(tool)

    return loaded_tools
