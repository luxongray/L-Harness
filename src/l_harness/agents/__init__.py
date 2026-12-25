"""Agent 层：线程状态、纯参数工厂与 Lead Agent 装配"""

from typing import Any

__all__ = ["create_deerflow_agent", "make_lead_agent"]


def make_lead_agent(**kwargs: Any) -> Any:
    """从包根构建 lead graph，保持包导入轻量（对应 deer-flow 的包级入口）"""
    from l_harness.agents.lead_agent import make_lead_agent as factory

    return factory(**kwargs)


def __getattr__(name: str):
    """按需加载 create_deerflow_agent，避免导入包时拉起整个 agent 依赖"""
    if name == "create_deerflow_agent":
        from l_harness.agents.factory import create_deerflow_agent

        globals()[name] = create_deerflow_agent
        return create_deerflow_agent
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
