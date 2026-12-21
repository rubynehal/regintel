# RegIntel: agentic compliance copilot (RBI & SEBI)

Ask compliance questions in plain English and get answers grounded only in official RBI and SEBI
documents, citing document, paragraph and page. RegIntel can also check (synthetic) customer,
card and complaint records against those rules using tools, and refuses when the documents
don't support an answer.

**Status:** Day 5 of 14 – hybrid retrieval with routing and acronym expansion, evaluated on a
38-question held-out gold set (0.90 MRR, 35 ms/query)

## Architecture (planned)
```mermaid
flowchart LR
    DOCS[("RBI & SEBI PDFs<br/>+ manifest.csv")] --> PARSE["Parse + clean<br/>PyMuPDF"]
    PARSE --> CHUNK["Structure-aware<br/>chunking"]
    CHUNK --> IDX[("ChromaDB + BM25<br/>vectors + metadata")]
    USER["Analyst question"] --> API["FastAPI (Docker)"]
    API --> AGENT["LangGraph agent"]
    AGENT -->|search_regulations| IDX
    AGENT -->|query_customers| DB[("DuckDB<br/>synthetic bank")]
    AGENT -->|check_rules| RULES["13 cited SQL rules"]
    AGENT -->|classify_complaint| ML["scikit-learn model"]
    AGENT --> GUARD["Guardrails<br/>PII · grounding · refusal"]
    GUARD --> ANSWER["Cited answer"]
    ANSWER -.-> EVAL["Evaluation in CI<br/>+ Langfuse traces"]
```

## Corpus
11 official documents (latest versions, Dec 2026), 2,030 pages, ~953K tokens:

| Regulator | Documents |
|---|---|
| RBI (Commercial Banks Directions) | KYC · Credit Facilities incl. Digital Lending · Fraud Risk Management · Managing Risks in Outsourcing · Responsible Business Conduct · Credit & Debit Cards |
| SEBI (Master Circulars) | Mutual Funds (2026) · Stock Brokers · KYC · Online Dispute Resolution · Depositories |

Every document is listed with its source URL and dates in [`data/manifest.csv`](data/manifest.csv).
PDFs are downloaded locally and not committed.

## Synthetic bank and rules
A fake bank in DuckDB (2,000 customers with accounts, loans, cards and complaints; all people are
Faker-generated) with **161 violations planted on purpose** across 13 rules, plus 21 hard negatives
that look like violations but aren't. Each rule is SQL traced to a paragraph and page in the official
PDFs ([`docs/rule_sources.md`](docs/rule_sources.md)).

| Area | Rules | Source |
|---|---|---|
| KYC | periodic updation by risk, low-risk relaxation, risk review every 6 months, CKYCR upload in 10 days | RBI KYC 41, 42, 65 |
| OTP e-KYC and small accounts | balance, credit and loan limits; one-year limit without full CDD | RBI KYC 25, 28 |
| Cards | closure in 7 working days (Rs 500/day penalty), inactive and unused cards | RBI Cards 11(6), 19, 20 |
| Complaints | card complaints answered within 30 days | RBI Cards 85 |

Validation: **161/161 detected, 0 missed, 0 false alarms**; hard negatives never flagged.

## Run
```bash
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt

# Corpus (download the PDFs listed in data/manifest.csv into data/raw/<issuer>/ first)
python src/regintel/ingest/parse_pdfs.py
python notebooks/explore_pages.py

# Synthetic bank and rules
python -m regintel.data.generate_synthetic
python -m regintel.data.validate_rules
python notebooks/explore_synthetic.py

# CFPB complaint narratives for the classifier
python -m regintel.data.prepare_cfpb

# Chunk, embed, search
python -m regintel.ingest.chunk
python -m regintel.rag.index
python -m regintel.rag.search "How often must high-risk customers update KYC?"   # hybrid + glossary
python -m regintel.rag.search "When is the FMR due?" --rerank                    # slower, higher quality

# Evaluation
python eval/check_gold.py                  # validate the gold set
python eval/evaluate.py --set gold         # all configs on the 38-question gold set
python eval/evaluate.py --set smoke        # the 12-question smoke set
python eval/show_misses.py                 # questions the default config misses
python eval/compare_retrieval.py           # Day 4 comparison (smoke set)

# Tests
pytest -q
```

## Retrieval

Hybrid search (BM25 + `bge-small-en-v1.5` vectors, fused with reciprocal rank fusion), rule-based
routing to RBI / SEBI / both, a soft preference for main text over annexes, and acronym expansion
for BM25. An optional cross-encoder reranker (`bge-reranker-base`) reorders the top 20.

**Gold set (38 held-out questions):**

| Configuration | Hit@1 | Hit@5 | MRR | ms/query |
|---|---|---|---|---|
| vector only | 23/38 | 36/38 | 0.73 | 15 |
| hybrid + routing | 32/38 | 36/38 | 0.89 | 33 |
| **+ glossary (default)** | **33/38** | **36/38** | **0.90** | **35** |
| + glossary + rerank | 32/38 | 37/38 | 0.91 | 7,052 |
| vector + rerank | 34/38 | 38/38 | 0.94 | 7,651 |

- The router made 0 wrong routes on 38 questions; when unsure it searches both regulators.
- The reranker gives the best quality but is about 200x slower on CPU, so it is off by default.
- The smoke set (12 questions) is in `eval/results/smoke_evaluation.md`. The router was tuned on it,
  so the gold set is the number to trust.
- How the gold set was built, including 3 documented label fixes: [`eval/README.md`](eval/README.md).
  Full write-up: [`docs/build_log.md`](docs/build_log.md) (Day 5).

## Docs
[Design](docs/design.md) · [Data model](docs/data_model.md) · [Rule sources](docs/rule_sources.md) · [Build log](docs/build_log.md)