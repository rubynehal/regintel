"""RegIntel as an MCP server (Day 13).

Exposes RegIntel's four evidence tools to any MCP client (Claude Desktop, Claude Code, Cursor, ...):
  search_regulations   RBI / SEBI passages with citation ids
  get_customer         one synthetic customer's record (no personal details)
  check_customer_rules the 13 validated SQL rules for one customer, with exact facts
  classify_complaint   a complaint's dates/status + the classifier's predicted issue (PII masked)

The MCP client's own LLM plays the agent: it decides which tools to call and writes the answer.
RegIntel supplies cited evidence only, so these tools use NO LLM calls and NO Groq quota.

Safety (same as the agent): read-only database, no LLM-written SQL, ids validated before use,
free-text input masked by the PII guard, complaint descriptions masked.

Run (stdio, for MCP clients):  python -m regintel.mcp_server.server
"""
import contextlib
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]          # repo root: src/regintel/mcp_server/server.py
CUSTOMER_RE = re.compile(r"^[Cc]-\d{3,6}$")
COMPLAINT_RE = re.compile(r"^[Cc][Mm][Pp]-\d{3,8}$")

INSTRUCTIONS = (
    "RegIntel answers compliance questions about Indian banking (RBI) and securities (SEBI) rules, "
    "and checks a SYNTHETIC bank's customers against 13 validated rules. Workflow: for a customer "
    "question call check_customer_rules first, then search_regulations for each violated rule. "
    "Base every claim on tool output and cite the ids in square brackets exactly as returned, e.g. "
    "[rbi_cards:00028] or [data:rule:CARD-01:C-2210]. Exact facts (days late, penalties) come from "
    "check_customer_rules; do not recompute them. Classifier output is a prediction, not a fact. "
    "If the tools return nothing relevant, say the documents don't cover it."
)

_TOOLS = None


def _tools():
    """The agent's own LangChain tools, built once on first use (loads the index: ~10 s)."""
    global _TOOLS
    if _TOOLS is None:
        os.chdir(ROOT)                               # data paths are relative to the repo root
        with contextlib.redirect_stdout(sys.stderr):
            from regintel.agent.tools import default_tools
            _TOOLS = {t.name: t for t in default_tools()}
    return _TOOLS


def _call(name, args):
    # stdio MCP uses stdout for protocol messages: anything a library prints must go to stderr
    with contextlib.redirect_stdout(sys.stderr):
        return str(_tools()[name].invoke(args))


def search_regulations(query: str, k: int = 5) -> str:
    """Search the official RBI and SEBI documents (11 master directions/circulars) with hybrid
    retrieval. Returns the top passages, each starting with a citation id like [rbi_cards:00028]
    and its document, paragraph and pages. Include the regulator (RBI or SEBI) in the query when
    you know it. k = number of passages (1-10)."""
    from regintel.guard.output import guard_input
    query, _ = guard_input(query)                    # never pass personal data onwards
    k = max(1, min(int(k), 10))
    return _call("search_regulations", {"query": query, "k": k})


def get_customer(customer_id: str) -> str:
    """One synthetic customer's record: risk category, KYC dates, accounts, loans, cards and
    complaint ids with dates and status (no names, phones or emails). customer_id like "C-1042".
    Cite as [data:customer:<id>]."""
    if not CUSTOMER_RE.match(customer_id.strip()):
        return f"Invalid customer id {customer_id!r}: expected the form C-1042."
    return _call("get_customer", {"customer_id": customer_id.strip().upper()})


def check_customer_rules(customer_id: str) -> str:
    """Run all 13 validated compliance rules (KYC, OTP e-KYC, cards, complaints) for one synthetic
    customer. Returns each violation with exact facts (days overdue, working days, penalty), the
    rule and its source paragraph. customer_id like "C-2210". Cite the ids exactly as returned,
    e.g. [data:rule:CARD-01:C-2210]."""
    if not CUSTOMER_RE.match(customer_id.strip()):
        return f"Invalid customer id {customer_id!r}: expected the form C-2210."
    return _call("check_customer_rules", {"customer_id": customer_id.strip().upper()})


def classify_complaint(complaint_id: str) -> str:
    """Look up one of the bank's complaints by id (e.g. "CMP-50716"): its dates and status (to
    check response deadlines), its text with personal data masked, and the classifier's top-3
    predicted issue types. The issue types are a MODEL PREDICTION, not a fact. Cite as
    [data:complaint:<id>]. Complaint ids for a customer are listed by get_customer."""
    if not COMPLAINT_RE.match(complaint_id.strip()):
        return f"Invalid complaint id {complaint_id!r}: expected the form CMP-50716."
    return _call("classify_complaint", {"complaint_id": complaint_id.strip().upper()})


TOOL_FUNCTIONS = [search_regulations, get_customer, check_customer_rules, classify_complaint]


def build_server():
    from mcp.server.mcpserver import MCPServer      # MCP Python SDK v2 (v1 called it FastMCP)
    server = MCPServer("regintel", instructions=INSTRUCTIONS)
    for fn in TOOL_FUNCTIONS:
        server.tool()(fn)                            # name, description and schema from the function
    return server


def main():
    build_server().run()                             # stdio transport (the default)


if __name__ == "__main__":
    main()
