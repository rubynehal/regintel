"""Tools the agent can call (Day 7).

Every tool returns plain text with ids the agent must cite:
  regulations -> [rbi_cards:00029]   (a chunk id from search_regulations)
Bank tools (customer records, rule checks) are in bank_tools.py; the complaint classifier tool
(Day 9) is in complaint_tools.py.
"""
from langchain_core.tools import tool

MAX_TEXT = 1200          # characters of each passage shown to the model


def format_hits(hits):
    if not hits:
        return "No passages found."
    blocks = []
    for h in hits:
        para = h.get("para_ref") or h.get("para") or "-"
        blocks.append(f"[{h['chunk_id']}] {h.get('issuer', '')} · {h['doc_id']} · para {para} · "
                      f"pages {h.get('page_start')}-{h.get('page_end')}\n{h['text'][:MAX_TEXT].strip()}")
    return "\n\n---\n\n".join(blocks)


@tool
def search_regulations(query: str, k: int = 5) -> str:
    """Search the official RBI and SEBI regulation documents.

    Use this for any question about what a rule, limit, deadline or penalty is.
    Write the query in plain words, e.g. "credit card closure timeline penalty".
    Returns up to k passages (default 5, max 8). Each starts with a source id in square
    brackets, like [rbi_cards:00029]; cite that id after every sentence that uses the passage.
    """
    from regintel.rag.retrieve import get_retriever
    k = max(1, min(int(k), 8))
    return format_hits(get_retriever().search(query, k=k))


def default_tools():
    tools = [search_regulations]
    try:
        from regintel.agent.bank_tools import BANK_TOOLS
        tools += BANK_TOOLS
    except ImportError:
        pass
    try:
        from regintel.agent.complaint_tools import COMPLAINT_TOOLS
        tools += COMPLAINT_TOOLS
    except ImportError:
        pass
    return tools
