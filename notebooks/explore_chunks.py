import json

import pandas as pd

rows = [json.loads(l) for l in open("data/processed/chunks.jsonl", encoding="utf-8")]
df = pd.DataFrame(rows)
pd.set_option("display.width", 160)

print("=== Chunks by part ===")
print(df.groupby(["issuer", "part"]).size().unstack(fill_value=0), "\n")


def show(doc_id, para):
    hit = df[(df.doc_id == doc_id) & (df.para == para)]
    print("=" * 110)
    print(f"{doc_id} para {para}: {len(hit)} chunk(s)")
    for _, r in hit.head(2).iterrows():
        print("-" * 110)
        print(f"{r.chunk_id} | pages {r.page_start}-{r.page_end} | {r.breadcrumb}")
        print(r.embed_text[:900])


show("rbi_kyc", "42")       # periodic KYC updation
show("rbi_cards", "19")     # card closure in 7 working days
show("rbi_kyc", "25")       # OTP e-KYC limits

print("=" * 110)
print("=== A random SEBI main-text chunk ===")
r = df[(df.issuer == "SEBI") & (df.part == "main")].sample(1, random_state=3).iloc[0]
print(f"{r.chunk_id} | para {r.para} | pages {r.page_start}-{r.page_end} | {r.breadcrumb}")
print(r.text[:800])
print("=" * 110)
print("=== Day 4 checks ===")
ovd = df[(df.doc_id == "rbi_kyc") & (df.para == "5") & df.text.str.contains("Officially Valid Document", case=False)]
print("RBI KYC para 5 pieces mentioning OVD:", ovd[["chunk_id", "para_ref", "page_start"]].to_string(index=False))
bad = df[(df.doc_id == "rbi_kyc") & (df.page_start < 26) & df.breadcrumb.str.contains("Chapter VI")]
print("RBI KYC chunks before p.26 with a 'Chapter VI' breadcrumb (should be 0):", len(bad))
print("Distinct para_ref examples:", df[df.para_ref != df.para].para_ref.head(8).tolist())