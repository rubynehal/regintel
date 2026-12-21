# RegIntel: agentic compliance copilot (RBI & SEBI)

Ask compliance questions in plain English and get answers grounded only in official RBI and SEBI
documents, citing document, paragraph and page. RegIntel can also check (synthetic) customer,
card and complaint records against those rules using tools, and refuses when the documents
don't support an answer.

**Status:** Day 4 of 14 · 6,607 rule-sized chunks · hybrid retrieval (BM25 + exact vector search, RRF) with regulator routing · smoke Hit@1 10/12, Hit@5 12/12.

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
pytest -q
python notebooks/explore_synthetic.py

# Chunk, embed, search
python -m regintel.ingest.chunk
python -m regintel.rag.index
python -m regintel.rag.search "How often must high-risk customers update KYC?"
python eval/smoke_retrieval.py
python eval/compare_retrieval.py  

# CFPB complaint narratives for the classifier
python -m regintel.data.prepare_cfpb
```
## Retrieval (so far)
Measured on 12 smoke questions with known paragraph answers ([eval/smoke_questions.jsonl](eval/smoke_questions.jsonl)).

| Version | Hit@1 | Hit@5 | MRR |
|---|---|---|---|
| Day 3: vector search (bge-small) | 7/12 | 10/12 | 0.69 |
| Day 4: vector, improved chunking | 9/12 | 12/12 | 0.88 |
| Day 4: hybrid (BM25 + vector, RRF) + regulator routing | 10/12 | 12/12 | 0.90 |

Full comparison: [eval/results/retrieval_comparison.md](eval/results/retrieval_comparison.md).
A larger gold set and a reranker come next.

## Docs
[Design](docs/design.md) · [Data model](docs/data_model.md) · [Rule sources](docs/rule_sources.md) · [Build log](docs/build_log.md)