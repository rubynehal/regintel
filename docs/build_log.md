# Build log

## Day 1: Scope, corpus, parsing (Dec 17, 2026)

### Built
- Repo structure: `src/regintel/{ingest,rag,agent,guardrails,api}`, `data/`, `eval/`, `tests/`, `docs/`.
- `docs/design.md`: problem, users, corpus, 16 example questions, answer rules, success criteria.
- `data/manifest.csv`: 11 official documents with issuer, type, regulated entity, topic, title,
  issue date, "updated as on" date, source URL and file name.
- `src/regintel/ingest/parse_pdfs.py`: PDF → clean page-level text with manifest metadata on every page.
- `notebooks/explore_pages.py`: corpus profiling (size per document, numbering patterns,
  leftover repeated lines, random samples).

### Corpus
| Regulator | Documents |
|---|---|
| RBI (Commercial Banks Directions, 2025/2026) | KYC · Credit Facilities (incl. Digital Lending) · Fraud Risk Management · Managing Risks in Outsourcing · Responsible Business Conduct · Credit & Debit Cards |
| SEBI (Master Circulars) | Mutual Funds (Mar 2026) · Stock Brokers (Jun 2025) · KYC (Oct 2023) · Online Dispute Resolution (Dec 2023) · Depositories (Dec 2024) |

### Results
| Metric | Value |
|---|---|
| Documents | 11 (6 RBI, 5 SEBI), all parsed |
| Pages | 2,049 total → **2,036 kept** |
| Empty pages skipped | 13 (9 in sebi_depositories) |
| Hindi pages skipped | 0 |
| Text | 3.88M characters ≈ **970K tokens** |

| Document | Pages kept | Share of text |
|---|---|---|
| sebi_mutual_funds | 747 | 34% |
| sebi_stock_brokers | 397 | 21% |
| sebi_depositories | 300 | 16% |
| rbi_business_conduct | 161 | 8% |
| rbi_credit_facilities | 153 | 8% |
| rbi_kyc | 103 | 5% |
| sebi_kyc | 43 | 2% |
| rbi_outsourcing | 44 | 2% |
| rbi_cards | 34 | 2% |
| sebi_odr | 29 | 2% |
| rbi_fraud_risk | 25 | 1% |

### Parser decisions
- Removed running headers/footers statistically: any line (digits ignored) appearing on ≥ 50% of
  a document's pages.
- Removed bare page-number lines and "Page X of Y".
- Skipped empty pages (< 40 characters) and pages that are > 30% Devanagari.
- Rejoined words split across lines; removed soft hyphens.
- Copied all manifest fields onto every page, so every later chunk can be cited and filtered.

### Problems and fixes
| Problem | Fix |
|---|---|
| RBI reorganised its rules into entity-wise "Commercial Banks ... Directions, 2025"; old topic names (Digital Lending, Internal Ombudsman) no longer exist as separate documents | Mapped topics to the new documents: digital lending → Credit Facilities (Ch. III); customer service and grievances → Responsible Business Conduct |
| rbi.org.in blocked my network ("You are not authorized to view this page") | Used the Wayback Machine as a fallback and added `clean_web_print()` to strip site menus and footers from browser-printed pages. When the site opened again, I replaced them with the official PDFs. |
| SEBI titles on the Master Circulars list differ from common names (e.g. "Online Resolution of Disputes", not "SCORES") | Searched by exact title; recorded the latest versions and dates from page 1 of each PDF |
| The SEBI Mutual Funds Master Circular was replaced in Mar 2026 (aligned with the MF Regulations, 2026) | Used the Mar 20, 2026 version |
| PowerShell showed Hindi and dashes as garbage (`à¤­...`, `â€“`) | Display issue only: Windows PowerShell reads files as Windows-1252. The file is valid UTF-8 (`Get-Content -Encoding UTF8` shows it correctly). |
| PyMuPDF warning: the `fitz` import name is deprecated | Switched to `import pymupdf as fitz` |

### Observations for chunking (Day 3)
- **Imbalance:** the three big SEBI circulars are 71% of the text, so they could crowd out RBI
  results. Plan: metadata filters (issuer, topic) and a cap on chunks per document.
- **Table-of-contents pages** are dot-leader noise that would match many queries. Skip them.
- **Numbering differs by regulator:** RBI uses `60.` paragraphs with `(3)`, `(i)` sub-clauses and
  `D.1` section headings; SEBI uses deep outline numbers (`7.19.3.`, `4.66.3.5.1.1`).
  Chunks will follow this numbering so one chunk = one rule, and the number becomes the citation.
- PyMuPDF puts list markers like `(a)` **on their own line**, so the chunker must rejoin them with the next line.
- **Footnote digits stick to words** (`Institutions216`), so strip them before indexing.
- `rbi_business_conduct` ends with ~30 pages of blank forms (claim forms, indemnity bonds), which
  likely add no value. Decide on Day 3.
- Numbering pattern counts: [fill in from explore_pages.py, e.g. `"(a)" 4,100 · "60." 2,300`]

### Next (Day 2)
Synthetic customers, KYC records, loans, cards and complaints in DuckDB, with planted
violations and known ground truth; download the CFPB complaints dataset for the ML part.


## Day 2: Synthetic bank with planted violations, CFPB narratives (Dec 19, 2026)

### Built
- `pyproject.toml` + `-e .` in requirements: the project installs as a package (`regintel`).
- `src/regintel/data/generate_synthetic.py`: a fake bank in DuckDB (2,000 customers, 2,000 accounts,
  887 loans, 1,178 cards, 718 complaints), compliant by construction, with violations planted on purpose.
- `src/regintel/data/rules.py`: 13 rules as SQL, each tied to a document, paragraph and assumptions.
- `src/regintel/data/validate_rules.py`: runs every rule and compares it with the planted ground truth.
- `tests/test_rules.py`: rule = ground truth, hard negatives not flagged, story-customer checks.
- `notebooks/explore_synthetic.py`: answers the design-doc agent questions with plain SQL.
- `src/regintel/data/prepare_cfpb.py`: balanced CFPB complaint-narrative dataset (Parquet).
- `docs/data_model.md`, `docs/rule_sources.md`.

### Results
| Check | Result |
|---|---|
| Planted violations | 161 across 13 rules |
| Detected by SQL | 161: **0 missed, 0 false alarms** on every rule |
| Hard negatives | 21 (15 KYC relaxation, 6 unpaid-dues closures), none flagged |
| Tests | 16 passed |
| Rules verified against PDFs | 13/13 (paragraph and page in `rule_sources.md`) |
| CFPB narratives | 135,820 (30k each for 4 products, 15,820 personal loans), 2024-01 to 2026-06, median 729 chars |

Design-doc questions answered with SQL:
- Q11: C-1042 is overdue for re-KYC by 553 days, and has a card complaint unanswered for 75 days.
- Q12: 16 high-risk customers have overdue KYC (59 to 553 days).
- Q13: C-2210's card closure took 16 working days; penalty Rs 6,500.
- Q14: C-1042 has 2 open complaints; only the one over 30 days is a violation.

### Decisions
- **Ground truth by design:** plant every violation and record it, so the agent can later be scored
  on precision and recall instead of judged by eye.
- **Hard negatives:** records that look like violations but aren't (KYC relaxation "whichever is
  later"; late closure with unpaid dues) catch rules and agents that are too simple.
- **Date dimension for working days:** `working_day_seq` turns "within 7 working days" into a subtraction.
- **Fixed as-of date and seed:** every run gives identical data, so tests are stable.
- **Rules carry their source:** doc_id, paragraph and assumptions sit next to the SQL; the agent
  will cite them.
- **Balanced CFPB sample:** at most 30k per product, repeatable via `hash(complaint_id)`.

### Problems and fixes
| Problem | Fix |
|---|---|
| `.gitignore` was missing the data section (the `.env.example` text had been pasted into it), so Day 1 committed the PDFs and processed files | Restored the data rules; `git rm -r --cached data/raw data/processed`; verified with `git ls-files data` and `git check-ignore` |
| PowerShell broke the quotes in a `python -c` one-liner | Used a small script file instead |
| CFPB website export has no narrative column and is capped at 100k rows | Tried per-product downloads, then the full file |
| The full 6 GB `complaints.csv` also had no narratives: the CFPB stopped publishing them on Aug 14, 2026 | Read a public pre-change Parquet snapshot from Hugging Face with DuckDB (only needed columns, filter pushed down); documented provenance in `data_model.md` |

### Next (Day 3)
Chunk the 2,030 pages along RBI "N." paragraphs and SEBI "N.N" sections, with chapter/section
breadcrumbs and main/annex/format tags; embed with bge-small; first retrieval test.