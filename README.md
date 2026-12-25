# RegIntel: agentic compliance copilot (RBI & SEBI)

[![CI](https://github.com/rubynehal/regintel/actions/workflows/ci.yml/badge.svg)](https://github.com/rubynehal/regintel/actions/workflows/ci.yml)

Ask compliance questions in plain English and get answers grounded only in official RBI and SEBI
documents, citing document, paragraph and page. RegIntel can also check (synthetic) customer,
card and complaint records against those rules using tools, and refuses when the documents
don't support an answer.

**Status:** complete (14-day build, Dec 2026). Full write-up: [build log](docs/build_log.md) ·
[interview notes](docs/interview_notes.md)

### At a glance
| | |
|---|---|
| **Retrieval** | 0.90 MRR on 38 held-out questions (hybrid BM25 + vectors, RRF, routing) |
| **Answers** | a citation on every sentence; 0 invented sources or numbers; 10/10 out-of-scope questions refused |
| **Agent** | LangGraph, 4 tools; 12/12 scenario tests incl. hard negatives and a prompt injection |
| **Rules** | 13 SQL rules from RBI paragraphs; 161/161 planted violations found, 0 false alarms |
| **Guardrails** | PII guard precision/recall 1.0; LLM judge precision 1.00, recall 0.67 |
| **Classifier** | complaint issue type, macro-F1 0.65, top-3 accuracy 0.95 |
| **Engineering** | FastAPI + Docker, CI (88 tests), Langfuse tracing, MCP server for Claude Desktop |

Built on free tiers only: Groq (gpt-oss-120b / 20b), local embeddings, DuckDB.

## Architecture
```mermaid
flowchart LR
    DOCS[("RBI & SEBI PDFs<br/>+ manifest.csv")] --> PARSE["Parse + clean<br/>PyMuPDF"]
    PARSE --> CHUNK["Structure-aware<br/>chunking"]
    CHUNK --> IDX[("ChromaDB + BM25<br/>vectors + metadata")]
    USER["Analyst question"] --> AGENT["LangGraph agent<br/>(gathers evidence)"]
    AGENT -->|search_regulations| IDX
    AGENT -->|get_customer| DB[("DuckDB<br/>synthetic bank, read-only")]
    AGENT -->|check_customer_rules| RULES["13 cited SQL rules"]
    AGENT -->|classify_complaint| ML["Complaint classifier<br/>(PII masked first)"]
    AGENT --> COMPOSE["Grounded answer<br/>sources per sentence"]
    COMPOSE --> VERIFY["Citation + number checks"]
    VERIFY --> GUARD["PII guard + optional LLM judge"]
    GUARD --> ANSWER["Cited answer"]
    USER2["HTTP client"] --> API["FastAPI (Docker)"]
    API --> AGENT
    API -->|/search| IDX
    API -->|/rule-check| RULES
    API -->|/classify| ML
    AGENT --> TRACE["Langfuse tracing<br/>(optional, PII masked first)"]
    MCPC["MCP client<br/>(Claude Desktop, ...)"] --> MCP["MCP server<br/>4 evidence tools, no LLM"]
    MCP --> IDX & DB & RULES & ML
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
copy .env.example .env          # then put your own LLM_API_KEY in .env (never commit it)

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

# Cited answers (needs the LLM key in .env)
python notebooks/test_llm.py                                                     # 1 call, checks the key
python -m regintel.rag.ask "Within how many days must a credit card be closed after the customer asks?"
python -m regintel.rag.ask "I lost the key to my safe deposit locker. Who pays for breaking it open?" --judge

# Agent (tools: regulations, customer records, rule checks, complaint classifier)
python -m regintel.agent.ask "Did the bank close customer C-2210's credit card on time? If not, what penalty does it owe?"
python -m regintel.agent.ask "What is the GST rate on life insurance?" --draft    # shows the draft the checks block

# Complaint classifier (no API key needed)
python notebooks/explore_cfpb.py                         # look at the CFPB data first
python -m regintel.ml.train_classifier --with-product    # train + evaluate (~12 min)
python -m regintel.ml.predict "The company took money from my account twice" --product "Checking or savings account"

# Evaluation
python eval/check_gold.py                  # validate the gold set
python eval/evaluate.py --set gold         # retrieval: all configs on the 38-question gold set
python eval/evaluate.py --set smoke        # retrieval: the 12-question smoke set
python eval/show_misses.py                 # questions the default retrieval misses
python eval/compare_retrieval.py           # Day 4 comparison (smoke set)
python eval/answer_eval.py                 # answers: 38 gold + 10 out-of-scope (48 LLM calls, cached)
python eval/agent_eval.py                  # agent: 12 scenario cases (~45 LLM calls)
python eval/pii_eval.py                    # PII guard: complaints, 2,000 customers, regulations (no LLM)
python eval/classify_bank_complaints.py    # classifier on the bank's own complaints (no LLM)
python eval/judge_eval.py                  # LLM judge vs. reviewed labels (~37 calls on gpt-oss-20b, cached)
python eval/show_answer_sources.py G18     # one answer, sentence by sentence, with the sources it cites

# API
uvicorn regintel.api.app:app --reload           # then open http://127.0.0.1:8000/docs
docker compose up --build                        # same API in Docker

# Tracing (optional): add LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY / LANGFUSE_BASE_URL to .env,
# then any ask / agent command appears as a trace at cloud.langfuse.com

# MCP server (for Claude Desktop / Claude Code; no LLM calls)
python eval/mcp_smoke.py                          # in-memory check: lists and calls the tools
python -m regintel.mcp_server.server              # stdio server (normally started by the MCP client)

# Tests (no API key or network needed)
pytest -q
```

The first run downloads `bge-small-en-v1.5` (about 130 MB) and, only with `--rerank`,
`bge-reranker-base` (about 1.1 GB). After that, `$env:HF_HUB_OFFLINE="1"` skips the online check.
No Hugging Face token is needed.
Cited answers use a free LLM through any OpenAI-compatible API. I use Groq's free tier with
`openai/gpt-oss-120b`; settings are in `.env.example`. A local model through Ollama also works by
changing `.env`. LLM responses are cached in `data/cache/llm/`, so re-running an evaluation costs
no extra requests.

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

## Answers

The top 6 chunks go to the LLM as numbered sources. The model returns a list of sentences, each with
its own sources, and code checks every citation and number before the answer is shown: sentences
without a valid source are dropped, and an answer with no cited sentence becomes a refusal.

| Metric (38 gold + 10 out-of-scope questions) | Result |
|---|---|
| Correct paragraph cited, when it was retrieved | 36/36 |
| Answers with a citation on every sentence | 37/37 |
| Invented sources / unsupported numbers | 0 / 0 |
| Out-of-scope questions refused | 10/10 |
| Manual review of all 38 answers (after adjudication with the LLM judge) | 29 faithful, 7 with a sentence-level problem, 1 wrong (retrieval miss), 1 honest refusal |

Example:

> **Q:** Within how many days must a card issuer close a credit card after the customer asks, and what is the penalty for delay?
>
> **A:** A card issuer must close the credit card within seven working days of the customer's request. [S1]
> If it delays, it must pay a penalty of ₹500 for each calendar day of delay. [S1]
>
> `[S1] RBI · rbi_cards · para 19 · pages 11-12`

Code checks can't catch changes of meaning such as "should" becoming "must"; the LLM judge in
Guardrails catches most of them. Details: [`docs/build_log.md`](docs/build_log.md) (Days 6 and 9).

## Agent

A LangGraph agent decides which tools to call; the final answer is then written only from the
evidence those tools returned, with the same per-sentence citation checks as the answers above.
Exact facts (days overdue, working days, penalties) come from the SQL rule checks, never from the LLM.

| Tool | What it returns | Citation |
|---|---|---|
| `search_regulations` | RBI / SEBI passages (hybrid retrieval) | `[rbi_cards:00028]` |
| `get_customer` | One customer's record (no personal details) | `[data:customer:C-1042]` |
| `check_customer_rules` | Violations of the 13 validated SQL rules, with facts and source paragraph | `[data:rule:CARD-01:C-2210]` |
| `classify_complaint` | A complaint's dates and status, plus the classifier's predicted issue (PII masked first) | `[data:complaint:CMP-50716]` |

Safety: read-only database, no LLM-written SQL (fixed queries with bound parameters), validated ids,
personal data masked or never returned, 6-step limit, and every cited id checked against the tool results.

Example:

> **Q:** Is customer C-1042's periodic KYC up to date? What does RBI require?
>
> **Tools:** `check_customer_rules(C-1042)` → `search_regulations("periodic KYC updation every 2 years high risk")`
>
> **A:** Customer C-1042's periodic KYC is not up to date; the last KYC was on 2023-06-10, was due on
> 2025-06-10 and is overdue by 553 days. [data:rule:KYC-01:C-1042] RBI requires that high-risk customers
> must have their KYC updated at least once every two years from the date of the last KYC updation
> (or account opening). [rbi_kyc:00079]

**Scenario tests: 12/12 passed** (9/10 on Day 7; the failure was a correct but incomplete answer,
fixed on Day 9 by adding the rule-check facts in code): story customers, two hard negatives (no
false alarms), a clean customer, a regulation-only question, an out-of-scope question (refused),
an unknown customer, a prompt-injection attempt, a complaint classified with the model, and a
complaint whose phone number must stay masked. Details: [`eval/results/agent_eval.md`](eval/results/agent_eval.md).

## Complaint classifier

Predicts what a complaint is about (19 CFPB issue types) from its text, to route complaints and spot
those with regulatory deadlines. TF-IDF + logistic regression, trained on 93K real CFPB narratives.

- **Honest evaluation:** 18,277 exact duplicate narratives (template letters) removed before splitting;
  split by date (train before Oct 2025, validate Q4 2025, test on 2026).
- **Results on 2026 complaints:**

| Version | Macro-F1 | Top-3 accuracy |
|---|---|---|
| Baseline (most common issue) | 0.02 | 0.33 |
| Narrative only | 0.55 | 0.88 |
| **Narrative + product** | **0.65** | **0.95** |

The same words can mean different problems for different products ("took money from my account twice"
is a "lender charging your account" issue for a checking account, but "fraud or scam" / "other
transaction problem" for a money-transfer service), so the product, which a bank always knows at intake,
was the biggest improvement. Full report: [`eval/results/classifier_report_product.md`](eval/results/classifier_report_product.md).
On the bank's own (synthetic, short, templated) complaints the model transfers poorly (e.g. every loan
category maps to one issue), so the agent tool shows the bank's category as fact and the model's output
as a prediction ([`eval/results/bank_complaints_classified.md`](eval/results/bank_complaints_classified.md)).

## Guardrails

**PII guard** (`regintel/guard/pii.py`): finds and masks emails, Indian phone numbers, card numbers
(Luhn check), Aadhaar and PAN; keeps public regulator and exchange emails. Measured without an LLM:

| Check | Result |
|---|---|
| 718 complaints (labelled) | precision 1.000, recall 1.000 |
| 2,000 customers' phones and emails, every format | 2,000/2,000 each |
| 6,607 regulation chunks | only public office numbers found |

Getting there took four measured versions: one fix that "sounded obviously true" (no phone starts
with "00") broke recall for 76 numbers and was caught at once by the evaluation.
The guard runs where text enters and leaves: questions are masked before retrieval or the LLM see
them, and answers are masked except for values quoted from a cited regulation (public office numbers).

**LLM judge** (`regintel/guard/judge.py`, optional `--judge`): checks every sentence against the sources
it cites, using a different model (gpt-oss-20b) from the one that wrote the answer.

| Judged against my review of 37 answers | Caught | Missed | False flags | Precision | Recall |
|---|---|---|---|---|---|
| Original labels | 1 of 4 | 3 | 3 | 0.25 | 0.25 |
| After checking every disagreement against the sources | 4 of 6 | 2 | 0 | 1.00 | 0.67 |

The judge's "false alarms" were mostly my mistakes: it found a "should" → "must" change, a wrong
citation and a wrong-direction claim that my manual review had missed. It still misses subtle changes
of scope, so it's a second reviewer, not a replacement.

## API

```bash
uvicorn regintel.api.app:app --reload          # local: http://127.0.0.1:8000/docs
docker compose up --build                       # Docker: same URL; mounts ./data and ./models, reads .env
```

| Endpoint | What it does | LLM |
|---|---|---|
| `GET /health` | What's loaded; whether a key is set (never the key) | No |
| `POST /search` | Hybrid retrieval (query masked for personal data) | No |
| `GET /customers/{id}/rule-check` | The 13 rule checks for one customer | No |
| `POST /classify` | Complaint issue classifier (personal data masked first) | No |
| `POST /ask` | Cited answer, optional `judge` | Yes |
| `POST /agent` | Agent with all 4 tools, optional `judge` | Yes |

Validated inputs, LLM rate limits returned as 503, and a timing header on every response. The Docker
image uses CPU-only PyTorch (803 MB compressed), bakes in the embedding model, mounts the data instead
of copying it, never contains the API key, and runs as a non-root user with a health check.
Not in the image: the 1.1 GB reranker (`rerank: true` works locally only).

## Tracing

Optional tracing with [Langfuse](https://langfuse.com) (free cloud tier). With the keys in `.env`,
every question becomes one trace: the agent's steps, each tool call and every LLM call with its
prompt, output, tokens and latency. Without the keys tracing is off and nothing changes, which is
how the tests and CI run. Questions are masked by the PII guard before tracing starts.

![Langfuse trace of the C-2210 card-closure question](docs/langfuse_trace.png)

The LLM evaluations run locally, not in CI: they need the vector index and LLM cache, which are
not committed.

## MCP server

RegIntel's four evidence tools as an [MCP](https://modelcontextprotocol.io) server, so Claude Desktop,
Claude Code or any MCP client can use them. The client's own model acts as the agent; RegIntel returns
cited evidence only, so the tools make no LLM calls. Same safeguards as the agent: read-only database,
validated ids, PII-masked input.

Claude Desktop (Settings → Developer → Edit Config):
```json
{
  "mcpServers": {
    "regintel": {
      "command": "C:\\path\\to\\regintel\\.venv\\Scripts\\python.exe",
      "args": ["-m", "regintel.mcp_server.server"],
      "env": { "HF_HUB_OFFLINE": "1" }
    }
  }
}
```

| Rule check | Regulation search |
|---|---|
| ![Claude Desktop calling check_customer_rules](docs/mcp_claude_desktop_1_check_customer_rules.png) | ![Claude Desktop calling search_regulations](docs/mcp_claude_desktop_2_search_regulations.png) |

## Design decisions
- **One chunk = one numbered paragraph**, so the paragraph number is the citation.
- **The agent gathers evidence; a separate step writes the answer** from that evidence only, after
  an early agent answered from memory with a real but unrelated citation.
- **Exact facts come from code** (validated SQL), never from the LLM.
- **Masking depends on where data came from**: public regulator numbers stay, customer data never leaves.
- **Measure everything**: every fix was checked on held-out data; before/after results are kept.

More, with trade-offs: [interview notes](docs/interview_notes.md).

## Limitations
- Small evaluation sets (38 gold questions: one question ≈ 0.03 MRR).
- The bank is synthetic; working days ignore bank holidays.
- The LLM judge misses subtle changes of scope (recall 0.67): a second reviewer, not a replacement.
- The classifier is trained on US CFPB complaints and transfers poorly to the bank's own categories.
- LLM evaluations run locally, not in CI (the index and LLM cache aren't committed).

## Docs
[Design](docs/design.md) · [Data model](docs/data_model.md) · [Rule sources](docs/rule_sources.md) · [Build log](docs/build_log.md) · [Interview notes](docs/interview_notes.md)