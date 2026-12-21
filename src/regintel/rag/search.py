"""
Search the regulations corpus (hybrid by default).

Run from the repo root:
  python -m regintel.rag.search "How often must high-risk customers update KYC?"
  python -m regintel.rag.search "card closure timeline" --mode vector --no-route
"""
import argparse

from regintel.rag.retrieve import get_retriever


def search(query: str, k: int = 5, **kwargs) -> list[dict]:
    return get_retriever().search(query, k=k, **kwargs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("-k", type=int, default=5)
    ap.add_argument("--mode", choices=["hybrid", "vector", "bm25"], default="hybrid")
    ap.add_argument("--no-route", action="store_true", help="search both regulators")
    ap.add_argument("--all-parts", action="store_true", help="don't down-weight annex/format")
    args = ap.parse_args()
    hits = search(args.query, args.k, mode=args.mode, route=not args.no_route,
                  prefer_main=not args.all_parts)
    print(f"Routed to: {hits[0]['routed_to'] if hits else '-'}")
    for i, h in enumerate(hits, start=1):
        print(f"\n#{i}  rrf {h['score']}  {h['doc_id']}  para {h['para_ref'] or h['para'] or '-'}  "
              f"pages {h['page_start']}-{h['page_end']}  [{h['part']}]")
        print(f"    {h['breadcrumb']}")
        print("    " + h["text"][:250].replace("\n", " ") + " ...")


if __name__ == "__main__":
    main()