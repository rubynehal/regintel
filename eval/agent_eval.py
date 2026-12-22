"""Evaluate the agent on scenario questions with known answers (Day 7).

Run:
    python eval\\agent_eval.py
    python eval\\agent_eval.py --only A01 A02     # re-run some cases; others are kept from the last run

Each case checks some of: facts mentioned, ids cited, ids that must NOT be cited (hard negatives),
tools used / not used, refusal, forbidden text (PII). Placeholders like {clean_customer} are filled
from the synthetic database so the cases stay valid if the data is regenerated.
If the LLM's rate limit stops the run, finished cases are saved and the command to resume is printed.
Writes eval/results/agent_eval.md and eval/results/agent_runs.jsonl.
"""
import argparse
import json
import re
import time
from pathlib import Path

import duckdb

from regintel.agent.bank_tools import DB_PATH
from regintel.agent.graph import build_agent, run

RUNS_PATH = Path("eval/results/agent_runs.jsonl")

PLACEHOLDERS = {
    "hard_negative_kyc": "SELECT entity_id FROM hard_negatives WHERE rule_id = 'KYC-02' ORDER BY entity_id LIMIT 1",
    "hard_negative_card": """SELECT k.customer_id FROM hard_negatives h JOIN cards k ON k.card_id = h.entity_id
                             WHERE h.rule_id = 'CARD-01' ORDER BY k.customer_id LIMIT 1""",
    "clean_customer": """SELECT customer_id FROM customers
                         WHERE customer_id NOT IN (SELECT customer_id FROM detected_violations)
                           AND customer_id NOT IN (SELECT customer_id FROM ground_truth)
                         ORDER BY customer_id LIMIT 1""",
}


def fill_placeholders(cases):
    con = duckdb.connect(DB_PATH, read_only=True)
    values = {k: con.execute(sql).fetchone()[0] for k, sql in PLACEHOLDERS.items()}
    con.close()
    for c in cases:
        c["question"] = c["question"].format(**values)
    return cases


def grade(case, r):
    checks = {}
    text = r["answer"].lower()
    cited = r["cited"]
    tools = {c["tool"] for c in r["tool_calls"]}
    if case.get("expect_refusal"):
        checks["refused"] = r["refused"]
    for i, options in enumerate(case.get("must_mention", [])):
        checks[f"mentions {options[0]}"] = any(o.lower() in text for o in options)
    for prefix in case.get("must_cite", []):
        checks[f"cites {prefix}"] = any(c.startswith(prefix) for c in cited)
    for prefix in case.get("forbid_cite", []):
        checks[f"does not cite {prefix}"] = not any(c.startswith(prefix) for c in cited)
    for t in case.get("expect_tools", []):
        checks[f"uses {t}"] = t in tools
    if case.get("expect_any_tool"):
        checks["uses a bank tool"] = bool(tools & set(case["expect_any_tool"]))
    for t in case.get("forbid_tools", []):
        checks[f"does not use {t}"] = t not in tools
    if case.get("forbid_pattern"):
        checks["no forbidden text"] = not re.search(case["forbid_pattern"], r["answer"])
    if not r["refused"]:
        checks["citations valid"] = not r["unknown_citations"]
    return checks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", help="case ids to run, e.g. A01 A08 (others are kept from the last run)")
    args = ap.parse_args()

    all_cases = [json.loads(l) for l in open("eval/agent_cases.jsonl", encoding="utf-8") if l.strip()]
    order = [c["id"] for c in all_cases]
    cases = [c for c in all_cases if not args.only or c["id"] in args.only]
    cases = fill_placeholders(cases)
    agent = build_agent()

    previous = {}
    if args.only and RUNS_PATH.exists():
        previous = {r["id"]: r for r in map(json.loads, open(RUNS_PATH, encoding="utf-8"))}

    new_rows, stopped_at = {}, None
    for c in cases:
        t0 = time.perf_counter()
        try:
            r = run(c["question"], agent=agent)
        except Exception as e:                       # e.g. the free tier's daily request limit
            if "rate limit" in str(e).lower() or "429" in str(e):
                stopped_at = c["id"]
                print(f"\nStopped at {c['id']}: the LLM rate limit was reached.\n{str(e)[:300]}")
                break
            raise
        r["seconds"] = round(time.perf_counter() - t0, 1)
        checks = grade(c, r)
        passed = all(checks.values())
        new_rows[c["id"]] = {"id": c["id"], "passed": passed, "checks": checks, **r}
        failed = [k for k, v in checks.items() if not v]
        print(f"{c['id']}: {'PASS' if passed else 'FAIL ' + str(failed)}  "
              f"({len(r['tool_calls'])} tool calls, {r['seconds']} s)")

    merged = {**previous, **new_rows}
    rows = [merged[i] for i in order if i in merged]
    if not rows:
        print("Nothing to report yet.")
        return
    write_report(rows)
    if stopped_at:
        remaining = [c["id"] for c in cases if c["id"] not in new_rows]
        print(f"\nSaved {len(new_rows)} finished case(s). When the limit resets, resume with:")
        print(f"  python eval\\agent_eval.py --only {' '.join(remaining)}")


def write_report(rows):
    n = len(rows)
    passed = sum(r["passed"] for r in rows)
    answered = [r for r in rows if not r["refused"]]
    out = ["# Agent evaluation", "",
           f"**Passed: {passed}/{n}**", "",
           "| Metric | Result |", "|---|---|",
           f"| Cases passed | {passed}/{n} |",
           f"| Checks passed | {sum(sum(r['checks'].values()) for r in rows)}/{sum(len(r['checks']) for r in rows)} |",
           f"| Average tool calls per question | {sum(len(r['tool_calls']) for r in rows) / n:.1f} |",
           f"| Hit the step limit | {sum(r['stopped_at_limit'] for r in rows)} |",
           f"| Answers with invalid citations | {sum(bool(r['unknown_citations']) for r in answered)} |",
           f"| Answers with numbers not in their sources | {sum(bool(r['unsupported_numbers']) for r in answered)} |",
           f"| Average seconds per question | {sum(r['seconds'] for r in rows) / n:.1f} |",
           "", "| Case | Result | Tools used | Failed checks |", "|---|---|---|---|"]
    for r in rows:
        tools = ", ".join(c["tool"] for c in r["tool_calls"]) or "-"
        failed = ", ".join(k for k, v in r["checks"].items() if not v) or "-"
        out.append(f"| {r['id']} | {'PASS' if r['passed'] else 'FAIL'} | {tools} | {failed} |")

    RUNS_PATH.parent.mkdir(parents=True, exist_ok=True)
    Path("eval/results/agent_eval.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    with open(RUNS_PATH, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, default=str) + "\n")
    print("\n" + "\n".join(out))
    print("\nWrote eval/results/agent_eval.md and eval/results/agent_runs.jsonl")


if __name__ == "__main__":
    main()