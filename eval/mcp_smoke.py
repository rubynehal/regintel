"""Call the MCP server the way an MCP client does (in memory, no Claude needed). No LLM calls.

    python eval/mcp_smoke.py
"""
import asyncio

from mcp import Client

from regintel.mcp_server.server import build_server


def text_of(result):
    parts = [getattr(c, "text", "") for c in getattr(result, "content", []) or []]
    return "\n".join(p for p in parts if p) or str(getattr(result, "structured_content", result))


async def main():
    async with Client(build_server()) as client:
        tools = await client.list_tools()
        names = [t.name for t in getattr(tools, "tools", tools)]
        print("tools:", names)
        for name, args in [
            ("check_customer_rules", {"customer_id": "C-2210"}),
            ("search_regulations", {"query": "RBI credit card closure within seven working days penalty", "k": 2}),
            ("check_customer_rules", {"customer_id": "C-1; DROP TABLE x"}),
        ]:
            result = await client.call_tool(name, args)
            print(f"\n=== {name}({args}) ===\n{text_of(result)[:700]}")


if __name__ == "__main__":
    asyncio.run(main())
