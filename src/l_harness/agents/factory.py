"""
Agent 纯参数工厂：直接接收 model/tools/prompt，不读取 YAML 配置

对应 deer-flow 的 agents/factory.py（最小版）：介于 langchain.agents.create_agent
原语和配置驱动的 lead agent 装配之间。
"""

from __future__ import annotations

from typing import Any

from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware
from langchain_core.language_models import BaseChatModel
from langchain_core.tools import BaseTool


def create_deerflow_agent(
    model: BaseChatModel,
    tools: list[BaseTool] | None = None,
    *,
    system_prompt: str | None = None,
    middleware: list[AgentMiddleware] | None = None,
) -> Any:
    """用纯 Python 参数组装并编译一个 agent graph（不碰配置文件）

    Args:
        model: 已创建好的聊天模型。
        tools: 绑定给模型的工具列表；None 表示不绑定工具。
        system_prompt: 完整系统提示词；None 表示不传。
        middleware: 可选的中间件链，按顺序交给 create_agent()。

    Returns:
        编译后的 LangGraph agent graph，可直接 invoke/stream。
    """
    # 步骤 1：空工具/空中间件用空列表占位，保持调用参数显式
    tool_list = tools or []
    middleware_list = middleware or []

    # 步骤 2：交给 LangChain 的 create_agent 编译成可运行的 graph
    return create_agent(
        model=model,
        tools=tool_list,
        middleware=middleware_list,
        system_prompt=system_prompt,
    )
