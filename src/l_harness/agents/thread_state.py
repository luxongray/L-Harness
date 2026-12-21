from typing import NotRequired

from langchain.agents import AgentState


class ThreadState(AgentState):
    title: NotRequired[str | None]


    