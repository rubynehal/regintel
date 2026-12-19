"""
Run every rule check, store results, and compare them with the planted ground truth.

Run from the repo root:
  python -m regintel.data.validate_rules
"""
import sys

import duckdb
import pandas as pd

from regintel.data.rules import RULES

DB_PATH = "data/synthetic/regintel.duckdb"


def main():
    con = duckdb.connect(DB_PATH)

    rules_df = pd.DataFrame([{k: v for k, v in r.items() if k != "sql"} for r in RULES])
    con.register("rules_df", rules_df)
    con.execute("CREATE OR REPLACE TABLE rules AS SELECT * FROM rules_df")

    frames = []
    for r in RULES:
        df = con.execute(r["sql"]).df()
        df.columns = ["entity_id", "customer_id", "detail"]
        df.insert(0, "rule_id", r["rule_id"])
        frames.append(df)
    detected = pd.concat(frames, ignore_index=True)
    con.register("detected_df", detected)
    con.execute("CREATE OR REPLACE TABLE detected_violations AS SELECT * FROM detected_df")

    truth = con.execute("SELECT rule_id, entity_id FROM ground_truth").df()
    rows, all_ok = [], True
    for r in RULES:
        rid = r["rule_id"]
        planted = set(truth.loc[truth.rule_id == rid, "entity_id"])
        found = set(detected.loc[detected.rule_id == rid, "entity_id"])
        ok = planted == found
        all_ok &= ok
        rows.append({"rule_id": rid, "source": f"{r['doc_id']} {r['paragraph']}",
                     "planted": len(planted), "detected": len(found),
                     "missed": len(planted - found), "false_alarms": len(found - planted),
                     "result": "OK" if ok else "MISMATCH"})
    print(pd.DataFrame(rows).to_string(index=False))
    print("\nALL RULES MATCH GROUND TRUTH" if all_ok else "\nSOME RULES DO NOT MATCH")
    con.close()
    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()