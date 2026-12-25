"""
Lead Agent 装配：读取配置、创建模型与工具、生成提示词并组装成 graph

对应 deer-flow 的 agents/lead_agent/agent.py 中的 LeadAgentAssembly /
assemble_lead_agent() / make_lead_agent()（最小版）。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from langchain.agents.middleware import AgentMiddleware

from l_harness.agents.factory import create_deerflow_agent
from l_harness.agents.lead_agent.prompt import apply_prompt_template
from l_harness.config import AppConfig, get_app_config
from l_harness.model import create_chat_model
from l_harness.tools import get_available_tools


@dataclass(frozen=True)
class LeadAgentAssembly:
    """Lead Agent 的装配结果：编译后的 graph 以及本次装配的元数据"""

    graph: Any
    descriptor: dict[str, Any]
    effective_model: str | None = None


def assemble_lead_agent(
    model_name: str | None = None,
    groups: list[str] | None = None,
    *,
    agent_name: str | None = None,
    app_config: AppConfig | None = None,
    middleware: list[AgentMiddleware] | None = None,
) -> LeadAgentAssembly:
    """读取配置并装配 Lead Agent，返回 graph 和装配描述

    Args:
        model_name: 使用的模型配置名；None 时使用 config.yaml 中的第一个模型。
        groups: 只加载这些分组的工具；None 表示加载全部工具。
        agent_name: 传给提示词的 Agent 名称；None 时使用模板默认名 "L-Harness"。
        app_config: 显式传入的应用配置；省略时使用进程缓存的 get_app_config()。
        middleware: 可选的中间件列表，按顺序交给纯参数工厂。

    Returns:
        LeadAgentAssembly：graph 可直接 invoke/stream，descriptor 记录本次装配
        使用的模型名、模型 ID、工具名和系统提示词，effective_model 是模型 ID。

    Raises:
        ValueError: 配置中没有模型，或找不到指定名称的模型。
        ImportError: 模型类或工具对象的导入路径无法解析。
    """
    # 步骤 1：读取配置，model_name 为空时使用第一个模型（当前是 DeepSeek V4.1 Flash）
    config = app_config or get_app_config()
    if not config.models:
        raise ValueError("No models are configured in config.yaml")
    if model_name is None:
        model_name = config.models[0].name

    # 步骤 2：创建聊天模型
    model = create_chat_model(name=model_name, app_config=config)

    # 步骤 3：按分组加载工具
    tools = get_available_tools(groups=groups, app_config=config)

    # 步骤 4：生成完整的系统提示词（含 SOUL.md）
    system_prompt = apply_prompt_template(agent_name=agent_name)

    # 步骤 5：交给纯参数工厂编译成 graph
    graph = create_deerflow_agent(
        model=model,
        tools=tools,
        system_prompt=system_prompt,
        middleware=middleware,
    )

    # 步骤 6：记录本次装配信息，便于测试和排查
    descriptor = {
        "agent_name": agent_name or "L-Harness",
        "model_name": model_name,
        "model": model.model_name,
        "tools": [tool.name for tool in tools],
        "system_prompt": system_prompt,
    }
    return LeadAgentAssembly(
        graph=graph,
        descriptor=descriptor,
        effective_model=model.model_name,
    )


def make_lead_agent(**kwargs: Any) -> Any:
    """仅返回编译后的 agent graph（对应 deer-flow 的 graph-only 入口）"""
    return assemble_lead_agent(**kwargs).graph
