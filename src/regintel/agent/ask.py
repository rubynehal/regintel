"""Ask the agent a question and see which tools it used.

  python -m regintel.agent.ask "Is customer C-1042 compliant with the KYC rules?"
  python -m regintel.agent.ask "What is the GST rate on life insurance?" --draft
"""
import argparse

from regintel.agent.graph import run


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("--draft", action="store_true", help="also show the agent's own draft answer")
    ap.add_argument("--judge", action="store_true", help="check each sentence with the LLM judge (1 extra call)")
    args = ap.parse_args()
    r = run(args.question, judge=args.judge)

    print("\nTools used:")
    for i, c in enumerate(r["tool_calls"], 1):
        print(f"  {i}. {c['tool']}({c['args']})")
    if not r["tool_calls"]:
        print("  (none)")
    if args.draft:
        print(f"\nAgent draft (not shown to users):\n{r['draft']}")
    print(f"\n{r['answer']}\n")
    if r["refused"]:
        print(f"(refused: {r['refusal_reason']})")
    else:
        print(f"citations: {r['cited']}")
    if r["unknown_citations"]:
        print(f"WARNING: cited ids no tool returned: {r['unknown_citations']}")
    if r["unsupported_numbers"]:
        print(f"WARNING: numbers not found in the cited sources: {r['unsupported_numbers']}")
    if r["dropped_sentences"]:
        print(f"note: {r['dropped_sentences']} uncited sentence(s) removed")
    if r["pii_masked"]["question"] or r["pii_masked"]["answer"]:
        print(f"note: personal data masked: {r['pii_masked']}")
    for v in r["judge"]:
        mark = "ok" if v["verdict"] == "supported" else v["verdict"].upper()
        print(f"judge {v['sentence']}: {mark}" + (f" – {v['reason']}" if mark != "ok" else ""))
    if r["stopped_at_limit"]:
        print("WARNING: the agent hit the step limit; answer written from the evidence gathered so far")


if __name__ == "__main__":
    try:
        main()
    finally:
        from regintel.obs.tracing import shutdown
        shutdown()                    # send any buffered traces before exiting
