from typing import Any

from langchain.tools import ToolRuntime

from l_harness.agents.thread_state import ThreadState

Runtime = ToolRuntime[dict[str, Any], ThreadState]




