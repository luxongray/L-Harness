"""交互式 agent 测试

运行方式：
    uv run pytest -s tests/test_agent.py

启动后就像和 agent 对话一样：输入问题 → agent 自主决定是否调用工具去完成任务 → 输出结果 →
可以继续输入。输入 /exit 或按 Ctrl+C 结束。
"""

from __future__ import annotations

import asyncio
import json
import sys
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from l_harness.agents.lead_agent.agent import assemble_lead_agent
from l_harness.config import reset_app_config


def _text(content: Any) -> str:
    """把消息内容转成纯文本，兼容 str 和 content block 列表两种形态"""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "".join(block.get("text", "") if isinstance(block, dict) else str(block) for block in content)
    return str(content)


def _print_new_messages(messages: list[Any]) -> None:
    """打印新增的消息：AI 回复、工具调用请求或工具执行结果"""
    for message in messages:
        if isinstance(message, AIMessage):
            text = _text(message.content).strip()
            if text:
                print(f"\nAssistant> {text}")
            for call in message.tool_calls or []:
                arguments = json.dumps(call.get("args") or {}, ensure_ascii=False)
                print(f"  [tool call] {call.get('name')}({arguments})")
        elif isinstance(message, ToolMessage):
            preview = _text(message.content)
            if len(preview) > 600:
                preview = preview[:600] + "...[truncated]"
            print(f"  [tool result] {message.name}:\n{preview}")


def test_chat_with_agent():
    """交互式对话：用户输入 → agent 自己决定是否调用工具完成任务 → 输出结果 → 继续输入

    pyproject.toml 已配置 pytest addopts = "-s"（关闭输出捕获），直接运行
    `uv run pytest tests/test_agent.py` 即可正常 input/print。
    """

    async def chat():
        reset_app_config()
        assembly = assemble_lead_agent()
        tools = ", ".join(assembly.descriptor["tools"])
        print(f"L-Harness agent test | model: {assembly.descriptor['model_name']} | tools: {tools}")
        print("输入 /exit 结束对话\n")

        history: list[Any] = []
        while True:
            # 步骤 1：读取用户输入
            try:
                user_input = input("You> ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nbye")
                return
            if not user_input:
                continue
            if user_input in {"/exit", "/quit", "exit", "quit"}:
                print("bye")
                return

            # 步骤 2：把用户输入加入历史；是否调用工具、调用哪个工具完全由模型自己决定
            history_before_turn = list(history)
            history.append(HumanMessage(content=user_input))
            printed = len(history)
            try:
                async for state in assembly.graph.astream(
                    {"messages": history},
                    config={"recursion_limit": 30},
                    stream_mode="values",
                ):
                    messages = state.get("messages", [])
                    _print_new_messages(messages[printed:])
                    printed = len(messages)
                    history = list(messages)
                print()
            except Exception as exc:  # noqa: BLE001 - 交互测试边界兜底，出错后继续等待下一轮输入
                history = history_before_turn
                print(f"\nError: {type(exc).__name__}: {exc}\n", file=sys.stderr)

    asyncio.run(chat())
