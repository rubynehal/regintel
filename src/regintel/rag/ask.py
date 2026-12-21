"""Ask a question and get a cited answer.

Run from the repo root:
  python -m regintel.rag.ask "Within how many days must a credit card be closed after the customer asks?"
  python -m regintel.rag.ask "When is the FMR due?" --sources
"""
import argparse

from regintel.rag.answer import answer


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("-k", type=int, default=6, help="number of chunks given to the LLM")
    ap.add_argument("--rerank", action="store_true", help="rerank retrieval (slower)")
    ap.add_argument("--sources", action="store_true", help="also list every retrieved source")
    args = ap.parse_args()

    r = answer(args.question, k=args.k, rerank=args.rerank)
    print(f"\n{r['answer']}\n")
    if r["refused"]:
        print(f"(refused: {r['refusal_reason']})")
    for c in r["citations"]:
        print(f"  [{c['label']}] {c['issuer']} · {c['doc_id']} · para {c['para_ref'] or c['para']} · pages {c['pages']}")
    if r["invalid_citations"]:
        print(f"  WARNING: cited sources that don't exist: {r['invalid_citations']}")
    if r["unsupported_numbers"]:
        print(f"  WARNING: numbers not found in the cited sources: {r['unsupported_numbers']}")
    if args.sources:
        print("\nAll retrieved sources:")
        for s in r["sources"]:
            print(f"  [{s['label']}] {s['doc_id']} · para {s['para_ref'] or s['para']} · pages {s['pages']}")
    print(f"\nretrieval {r['retrieval_ms']} ms · LLM {r['llm_ms']} ms")


if __name__ == "__main__":
    main()