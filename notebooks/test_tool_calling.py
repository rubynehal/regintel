"""Check that the LLM in .env can call tools (1-2 API calls)."""
from langchain_core.tools import tool

from regintel.agent.graph import make_llm


@tool
def add(a: int, b: int) -> int:
    """Add two whole numbers."""
    return a + b


llm = make_llm().bind_tools([add])
msg = llm.invoke("Use the add tool to add 17 and 25.")
print("tool calls:", msg.tool_calls)
