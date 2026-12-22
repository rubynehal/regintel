"""Read-only tools over the synthetic bank (data/synthetic/regintel.duckdb).

Safety:
  * the database is opened read-only;
  * the LLM never writes SQL: tools run fixed queries with the customer id as a bound parameter;
  * the customer id is validated before any query runs;
  * free-text fields that may hold personal data (complaint descriptions) are never returned.

Citable ids in the output:
  [data:customer:C-1042]          the customer's record
  [data:rule:KYC-01:C-1042]       a rule violation found for that customer
"""
import re

import duckdb
from langchain_core.tools import tool

from regintel.data.rules import RULES

DB_PATH = "data/synthetic/regintel.duckdb"
CUSTOMER_ID_RE = re.compile(r"^C-\d{3,6}$")


def _connect():
    return duckdb.connect(DB_PATH, read_only=True)


def _clean_id(customer_id):
    cid = str(customer_id).strip().upper()
    return cid if CUSTOMER_ID_RE.match(cid) else None


def _fmt(v):
    return "-" if v is None else str(v)


def customer_summary(customer_id, con=None):
    cid = _clean_id(customer_id)
    if not cid:
        return f"Invalid customer id '{customer_id}'. Customer ids look like C-1042."
    own = con is None
    con = con or _connect()
    try:
        row = con.execute("""
            SELECT customer_id, risk_category, onboarding_mode, relationship_start, last_kyc_date,
                   last_risk_review_date, ckycr_uploaded_on, full_cdd_completed_on
            FROM customers WHERE customer_id = ?""", [cid]).fetchone()
        if row is None:
            return f"[data:customer:{cid}] No customer with id {cid} exists in the bank's records."
        as_of = con.execute("SELECT as_of FROM params").fetchone()[0]
        accounts = con.execute("""
            SELECT account_id, account_type, current_balance, fy_credits, max_month_debits
            FROM accounts WHERE customer_id = ? ORDER BY account_id""", [cid]).fetchall()
        loans = con.execute("""
            SELECT product, amount, sanctioned_on, channel
            FROM loans WHERE customer_id = ? ORDER BY sanctioned_on""", [cid]).fetchall()
        cards = con.execute("""
            SELECT card_id, status, issued_on, activated_on, last_used_on, closure_requested_on,
                   closed_on, outstanding_dues
            FROM cards WHERE customer_id = ? ORDER BY card_id""", [cid]).fetchall()
        complaints = con.execute("""
            SELECT complaint_id, product, category, received_on, responded_on, resolved_on, status
            FROM complaints WHERE customer_id = ? ORDER BY received_on""", [cid]).fetchall()
    finally:
        if own:
            con.close()

    lines = [f"[data:customer:{cid}] Customer record (synthetic data, as of {as_of})",
             f"risk category: {row[1]}; onboarding: {row[2]}; customer since: {_fmt(row[3])}",
             f"last KYC: {_fmt(row[4])}; last risk review: {_fmt(row[5])}; "
             f"CKYCR uploaded: {_fmt(row[6])}; full CDD completed: {_fmt(row[7])}"]
    lines.append(f"accounts ({len(accounts)}): " + ("; ".join(
        f"{a[0]} {a[1]}, balance Rs {a[2]}, credits this FY Rs {a[3]}, max monthly debits Rs {a[4]}"
        for a in accounts) or "none"))
    lines.append(f"loans ({len(loans)}): " + ("; ".join(
        f"{l[0]} Rs {l[1]} sanctioned {l[2]} via {l[3]}" for l in loans) or "none"))
    lines.append(f"cards ({len(cards)}): " + ("; ".join(
        f"{k[0]} {k[1]}, issued {_fmt(k[2])}, activated {_fmt(k[3])}, last used {_fmt(k[4])}, "
        f"closure requested {_fmt(k[5])}, closed {_fmt(k[6])}, dues Rs {_fmt(k[7])}"
        for k in cards) or "none"))
    lines.append(f"complaints ({len(complaints)}): " + ("; ".join(
        f"{c[0]} {c[1]}/{c[2]}, received {_fmt(c[3])}, responded {_fmt(c[4])}, "
        f"resolved {_fmt(c[5])}, status {c[6]}" for c in complaints) or "none"))
    return "\n".join(lines)


def customer_rule_check(customer_id, con=None):
    cid = _clean_id(customer_id)
    if not cid:
        return f"Invalid customer id '{customer_id}'. Customer ids look like C-1042."
    own = con is None
    con = con or _connect()
    try:
        if con.execute("SELECT 1 FROM customers WHERE customer_id = ?", [cid]).fetchone() is None:
            return f"[data:customer:{cid}] No customer with id {cid} exists in the bank's records."
        as_of = con.execute("SELECT as_of FROM params").fetchone()[0]
        found = []
        for r in RULES:
            rows = con.execute(
                f"SELECT entity_id, detail FROM ({r['sql']}) AS rule_result WHERE customer_id = ?",
                [cid]).fetchall()
            for entity_id, detail in rows:
                found.append((r, entity_id, detail))
    finally:
        if own:
            con.close()

    blocks = []
    for r, entity_id, detail in found:
        text = (f"[data:rule:{r['rule_id']}:{cid}] Rule {r['rule_id']} VIOLATED for {r['entity_type']} "
                f"{entity_id}: {detail}.\nRule: {r['description']} Source: {r['doc_id']} para {r['paragraph']}.")
        if r["assumption"]:
            text += f" Assumption: {r['assumption']}."
        blocks.append(text)
    summary = (f"[data:rules:{cid}] Checked all {len(RULES)} rules for customer {cid} (as of {as_of}): "
               f"{len(found)} violation(s)" + (f" ({', '.join(sorted({r['rule_id'] for r, _, _ in found}))})."
                                               if found else "; the customer passes every rule checked."))
    return "\n\n---\n\n".join([summary] + blocks)


@tool
def get_customer(customer_id: str) -> str:
    """Look up one customer of the (synthetic) bank by id, e.g. "C-1042".

    Returns their risk category, KYC and risk-review dates, onboarding mode, accounts, loans,
    cards and complaints (no personal details). Cite it as [data:customer:<id>].
    """
    return customer_summary(customer_id)


@tool
def check_customer_rules(customer_id: str) -> str:
    """Run all 13 compliance rule checks (RBI KYC and card rules) for one customer, e.g. "C-2210".

    Returns each violation with the rule id, the facts (dates, days, amounts, penalty) and the
    regulation paragraph it comes from, or says the customer passes every rule.
    Cite violations as [data:rule:<rule>:<id>]. To quote the regulation itself, also call
    search_regulations.
    """
    return customer_rule_check(customer_id)


BANK_TOOLS = [get_customer, check_customer_rules]
