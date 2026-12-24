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
| Pages | 2,049 total → **2,030 kept** |
| Empty pages skipped | 19 (9 in sebi_depositories; 6 navigation-only pages in sebi_mutual_funds) |
| Hindi pages skipped | 0 |
| Text | 3.81M characters ≈ **953K tokens** |

| Document | Pages kept | Share of text |
|---|---|---|
| sebi_mutual_funds | 741 | 33% |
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
| SEBI Mutual Funds navigation lines ("Back to Index", "Master Circular ... as on March 20, 2026") survived the 50% header rule (each on 17-45% of pages) | Added a targeted `NAV_LINES` pattern instead of lowering the threshold (which would risk deleting real lines like "Explanation:"); verified with explore_pages.py |

### Observations for chunking (Day 3)
- **Imbalance:** the three big SEBI circulars are 71% of the text, so they could crowd out RBI
  results. Plan: metadata filters (issuer, topic) and a cap on chunks per document.
- **Table-of-contents pages** are dot-leader noise that would match many queries. Skip them.
- **Numbering differs by regulator:** RBI uses `60.` paragraphs with `(3)`, `(i)` sub-clauses and
  `D.1` section headings; SEBI uses deep outline numbers (`7.19.3.`, `4.66.3.5.1.1`).
  Chunks will follow this numbering so one chunk = one rule, and the number becomes the citation.
- PyMuPDF puts list markers like `(a)` **on their own line**, so the chunker must rejoin them with the next line.
- **Footnote digits stick to words** (`Institutions216`), so strip them before indexing.
- `rbi_business_conduct` ends with ~30 pages of blank forms (claim forms, indemnity bonds). Decided
  on Day 3: keep them but tag them `annex`, so retrieval can prefer main text.
- Numbering patterns (line starts): "1.1"-style 4,877 · "1."-style 3,431 · "(a)" 1,736 · "(i)" 1,439 ·
  "(1)" 1,082 · "A./F.1" headings 961 · Annex/Schedule 225 · Chapter 129.
- About 286 Mutual Funds pages are Formats and about 125 are Annexures.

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
Chunk the 2,030 pages along RBI "N." paragraphs and SEBI "N.N" sections, with breadcrumbs and
main/annex/format tags; embed with bge-small; first retrieval baseline.


## Day 3: Chunking, embeddings, first retrieval baseline (Dec 20, 2026)

### Built
- `parse_pdfs.py`: tags each page main / annex / format from SEBI navigation lines before removing them.
- `src/regintel/ingest/chunk.py`: structure-aware chunker: skips TOC pages; strips glued footnote
  digits; rejoins list markers; splits at RBI "N." and SEBI "N.N" numbers; chapter/section
  breadcrumbs; merges pieces under 200 chars; splits paragraphs over 1,500 chars at sub-clauses.
- `src/regintel/rag/index.py`: bge-small-en-v1.5 embeddings (normalised) in ChromaDB, with metadata.
- `src/regintel/rag/search.py`: semantic search with an optional issuer filter (function and CLI).
- `eval/smoke_questions.jsonl` + `eval/smoke_retrieval.py`: 12 questions with known answers.
- `tests/test_chunking.py`.

### Results
| Metric | Value |
|---|---|
| Chunks | 6,591 (median 396 chars, p90 1,287, max 1,500) |
| Chunks with a paragraph number | 87-98% per document |
| Parts | RBI: 1,297 main, 147 annex. SEBI: 3,513 main, 1,046 annex, 588 format |
| TOC pages skipped | 23 |
| Tokens per chunk | median 123; 30 chunks over 512 (tables) |
| Embedding time (CPU) | 385 s (17 chunks/s) |
| Smoke test (vector search only) | Hit@1 7/12, Hit@5 10/12, MRR 0.69 |
| Tests | 21 passed |

Manual checks: "high-risk KYC updation" → RBI KYC para 42, p. 42 at #1; "card closure days"
(RBI filter) → RBI Cards para 19 at #1; "SIF minimum investment" (SEBI filter) → SEBI MF 21.4.2 at #1.

### Decisions
- One chunk = one numbered paragraph, so the paragraph number becomes the citation.
- A header (document · chapter › section · para) is embedded with the body, so sub-clauses keep context.
- Normalised vectors, so ChromaDB's default L2 distance ranks like cosine.
- Page part (main/annex/format) captured from navigation lines before they're removed.
- Measured a baseline before any tuning, so later improvements show up as numbers.

### Problems and fixes
| Problem | Fix |
|---|---|
| `page_part()` regex anchored to line start found no "format" pages | Searched anywhere on the page; Mutual Funds annex/format chunks went from 643 to 854 (588 format) |
| Footnote digits after a bracket (`(SIF)452`) | Extra rule: digits straight after `)` at word end |
| 30 of 6,591 chunks exceed 512 tokens although all are at most 1,500 chars (tables tokenize at ~1.8 chars/token) | Accepted for the baseline; Day 4 makes the chunker token-aware |
| Hyphens at line breaks removed (`non-face-toface`) | Known limitation; rare, small effect on search |
| Wrong breadcrumbs: body lines taken as headings ("Annexure 6" in SEBI Depositories; "Chapter VI." on RBI KYC page 7, where Chapter VI starts on page 26) | Day 4: headings must look like headings ("Chapter VI – Title" with a dash or colon, no full stop; annex headings only near the top of a page) |

### Misses to fix on Days 4-5
- S07 card closure: MISS (sebi_depositories first); with issuer=RBI it is rank 1 → routing.
- S02 OVDs: MISS. Without a filter all top 5 are SEBI KYC paras 13-21, which do list OVDs: the
  question is ambiguous (it doesn't say "bank"). With issuer=RBI, para 5 is only #5 and the wrong
  piece (KYC Identifier), because the definitions paragraph is split into many pieces all labelled
  "Para 5". Fixes: reword or allow several correct sources in the gold set; label pieces with their
  sub-clause, e.g. 5(1)(xiv).
- S06 record keeping: rank 2 (sebi_stock_brokers first) → routing.
- S12 ODR: rank 3 (sebi_depositories first) → BM25 for "ODR".
- S10 FMR timeline: rank 2 (neighbouring fraud para) → reranker.
- Main finding: 4 of 5 imperfect results came from the wrong regulator or document, not bad chunks.

### Next (Day 4)
Fix chunking (stricter headings, sub-clause labels, token-aware splitting); hybrid search
(BM25 + vectors with reciprocal rank fusion); query routing by regulator; prefer main text over
annex/format; measure against today's baseline (Hit@5 10/12).


## Day 4: Chunker v2, hybrid retrieval, routing (Dec 20-21, 2026)

### Built
- `chunk.py` v2:
  - strict chapter headings: only "Chapter N – Title" (dash or colon, no full stop at the end);
  - annex headings only in the first 3 lines of a page;
  - sub-clause labels on split pieces (`para_ref`), three levels: 42(3)(i), 25(7), 5(1)(xi)(e);
  - token-aware splitting with bge's own tokenizer (max 480 tokens);
  - footnote digits removed after a bracket ("(SIF)452") and before a word ("454In").
- `src/regintel/rag/retrieve.py`: hybrid retriever:
  - BM25 (keywords, over the chunk header + body) and exact vector search (numpy, all 6,607 vectors);
  - merged with reciprocal rank fusion (k = 60, top 50 from each);
  - rule-based routing to RBI / SEBI / both from the question's words;
  - annex and format chunks weighted 0.5 (soft preference for main text).
- `search.py` CLI now hybrid by default (`--mode`, `--no-route`, `--all-parts`).
- `eval/compare_retrieval.py`: 5 configurations side by side → `eval/results/retrieval_comparison.md`.
- Tests: strict headings, three-level clause labels, footnote stripping, tokenizer, router, RRF (29 passed).

### Results
| Step | Hit@1 | Hit@5 | MRR |
|---|---|---|---|
| Day 3: vector, chunker v1 | 7/12 | 10/12 | 0.69 |
| Day 3 relabelled (S02 accepts SEBI KYC too) | 8/12 | 11/12 | 0.78 |
| Vector, chunker v2 | 9/12 | 12/12 | 0.88 |
| BM25 only | 9/12 | 11/12 | 0.80 |
| Hybrid (RRF), no routing | 9/12 | 12/12 | 0.86 |
| **Hybrid + routing (+ prefer main)** | **10/12** | **12/12** | **0.90** |

Verified stable: three consecutive runs gave identical tables.

| Chunking | Day 3 | Day 4 |
|---|---|---|
| Chunks | 6,591 | 6,607 |
| Over 512 tokens | 30 (max 832) | 0 (max 480) |
| Wrong "Chapter VI" breadcrumbs before p.26 (RBI KYC) | present | 0 |
| Sub-clause labels | none | 3 levels, e.g. 42(3)(i), 5(1)(xiv)(a) |
| Embedding time (CPU) | 385 s | 509 s |

### What the numbers say
- **Better chunks gave the biggest gain:** with the same vector search, S07 went from MISS to #1
  and S12 from #3 to #2 after chunker v2.
- **Hybrid isn't automatically better:** BM25 alone is weak on paraphrased questions (S05 #4, S10
  missed), and fusion slightly hurt S07 and S10. It helped S12 ("ODR").
- **Routing helps:** S06 (record keeping) moved to #1 once SEBI stock-broker rules were filtered out.
- **Prefer-main** made no difference on these 12 questions; none were beaten by forms.
- **Remaining:** S07 (para 19 vs para 20, RRF 0.03227 vs 0.03252, a near tie) and S10 ("Fraud
  Monitoring Return" in the question, "FMR" in the text). Both are in the top 3, so it's a
  ranking problem → reranker.

### Decisions
- **RRF instead of blending scores:** BM25 and cosine scores are on different scales, so adding them
  needs tuned weights; reciprocal rank fusion only uses ranks (k = 60), so it needs no tuning.
- **Exact vector search instead of ChromaDB's approximate index:** with 6,607 vectors a numpy dot
  product takes milliseconds, and it gives identical results on every run. ChromaDB is kept as storage.
- **Rule-based routing, cautious by design:** a question goes to RBI or SEBI only when its words
  point clearly to one regulator; otherwise both are searched (a wrong route hides the answer).
- **Prefer main text softly:** annex and format chunks are weighted 0.5, not removed, so forms can
  still be found when asked for.

### Problems and fixes
| Problem | Fix |
|---|---|
| Vector results changed between identical runs (ChromaDB's HNSW index was still building in the background) | Switched to exact numpy search over all vectors; three consecutive runs then gave identical tables |
| Sub-clause labels lost the roman level (`5(1)(e)` instead of `5(1)(xi)(e)`) | Three-level clause tracking; `(i)` right after `(h)` is read as a letter, not a roman numeral |
| `NameError: clause_refs` in the tests | The import line in the test file hadn't been updated |

### Next (Day 5)
A held-out gold set (~40 questions not used for tuning), an acronym glossary for BM25 and a
cross-encoder reranker; keep only what improves the gold-set numbers.

## Day 5: Gold set, glossary, reranker

**Goal:** measure retrieval on questions the system was not tuned on, then try two improvements
(acronym expansion and a cross-encoder reranker) and keep only what earns its cost.

**Built**
- Held-out gold set: 38 questions (21 RBI, 17 SEBI) from a seeded random sample of 41 passages
  (`eval/sample_for_gold.py`, seed 11; 3 passages skipped as unanswerable). Questions were AI-drafted
  from the passages only, without search results, then reviewed by me. Style mix: 15 natural,
  8 acronym, 8 scenario, 7 keyword; 28 of 38 don't name the regulator.
- `eval/check_gold.py`: validates every line against the chunk file (fields, doc/para exist,
  issuer, duplicates, copied wording). Result: 0 errors, 0 warnings.
- `src/regintel/rag/glossary.py`: 19 acronyms (FMR, OVD, V-CIP, STR, AMC, KRA, ODR, ...) expanded in
  both directions for BM25 only. Written before evaluation; no terms added to fix gold misses.
- Cross-encoder reranker (`BAAI/bge-reranker-base`) over the top 20 candidates (`rerank=True`).
- `eval/evaluate.py` (5 configs; Hit@1/3/5, MRR, latency, per regulator, router accuracy) and
  `eval/show_misses.py` (prints each miss with the top 3 results).
- New CLI flags: `--expand`, `--rerank`. Tests: 30 passing.

**Results – gold set (38 questions, after label fixes)**

| Configuration | Hit@1 | Hit@3 | Hit@5 | MRR | ms/query |
|---|---|---|---|---|---|
| vector only | 23/38 | 31/38 | 36/38 | 0.73 | 15 |
| hybrid + routing (Day 4) | 32/38 | 36/38 | 36/38 | 0.89 | 33 |
| **+ glossary (new default)** | **33/38** | **36/38** | **36/38** | **0.90** | **35** |
| + glossary + rerank | 32/38 | 37/38 | 37/38 | 0.91 | 7,052 |
| vector + rerank | 34/38 | 37/38 | 38/38 | 0.94 | 7,651 |

By regulator (+ glossary): RBI MRR 0.95, SEBI MRR 0.84.
Router: 27 routed correctly, 11 searched both regulators, **0 wrong routes**.

**Results – smoke set (12 questions)**
Day 4 pipeline 0.90 MRR (unchanged); + glossary 0.96 (fixes S10, the FMR acronym);
+ glossary + rerank 1.00 (fixes S07, the para 19 vs 20 near-tie). These were the misses the fixes
were designed for, so smoke overstates the gains; gold is the honest number (+0.01 each).

**Label fixes**
The first gold run had 5 misses. Reading each returned chunk showed 3 were labelling issues, not
retrieval failures, so the returned chunk was added to `answers` (no question was reworded):
- G24: returned the parent section 17.3, which states the same pool-account rule as 17.3.3.
- G36: returned the parent section 3.6.2, which gives the core eligibility condition.
- G30: returned RBI KYC para 5, which has the same 3-month address rule as SEBI KYC para 17.

Before-fix results are kept in `eval/results/gold_evaluation_v1_before_label_fix.md`
(+ glossary: Hit@5 33/38, MRR 0.82; SEBI MRR 0.67).

**Remaining misses (2)**
| Miss | Cause |
|---|---|
| G12 | Right document, wrong paragraph: generic "outsource" wording matches many paragraphs (rerank fixes it) |
| G29 | Vocabulary gap: question says "idle", the rule says "no activity … automatic logout" |

**What I learned**
- Check labels before blaming the model: 3 of 5 first-run misses were the test set's fault, and the
  apparent "SEBI is weak" finding (MRR 0.67) was mostly a labelling artefact (0.84 after the fix).
- After fixing labels, the Day 4 tuning generalised: 0.90 MRR on smoke, 0.89 on gold.
- Fixes built for specific misses look big on the set that showed those misses (smoke +0.06 MRR for
  the glossary) and small on held-out questions (gold +0.01).
- The reranker gives the best quality (vector + rerank: 38/38 Hit@5, 0.94 MRR) but costs about 7 s
  per query on CPU, roughly 200x slower. Once a cross-encoder reranks, hybrid search adds little.
- With 38 questions, one question is worth about 0.03 MRR, so 1-2 question differences are noise.

**Known limitation**
Paragraph numbers restart inside annexes (e.g. rbi_kyc has main-text para 5 and annex paras numbered 5),
and matching uses doc + para only, so an annex chunk with the same number would also count as a hit.
Affects G30 and smoke S02. Fix later by also matching on `part` or `para_ref`.

**Decision**
Default = hybrid + routing + glossary (`expand=True, rerank=False`): 0.90 MRR at 35 ms.
Rerank stays optional for the Day 6 final-answer step, where one slower, higher-quality search is
acceptable, but not for every agent lookup.

**Next (Day 6):** LLM answers with paragraph-level citations on top of this retriever.

## Day 6: Grounded answers with citations

**Goal:** turn retrieval into answers that cite a document, paragraph and page for every sentence,
refuse when the documents don't cover the question, and measure both.

**Built**
- `regintel/llm/client.py`: client for any OpenAI-compatible API. Using Groq's free tier with
  `openai/gpt-oss-120b` (reasoning effort low). Temperature 0, JSON output, retry on 429,
  response cache in `data/cache/llm` (git-ignored). The API key lives only in `.env`;
  `.env.example` documents the settings.
- `regintel/rag/answer.py`: top-6 retrieval (Day 5 default) → sources labelled [S1..S6] with
  doc · para · pages → the model returns a list of sentences, each with its own sources → checks in code:
  - invalid source labels are ignored;
  - a sentence without a valid source is dropped;
  - an answer with no cited sentence becomes a refusal;
  - numbers must appear in that sentence's own cited sources, or they are flagged.
- `python -m regintel.rag.ask "..."` CLI.
- 8 unit tests with a fake LLM and fake retriever (no API key needed in tests); 38 tests in total.
- `eval/answer_eval.py` + 10 out-of-scope questions (`eval/refusal_questions.jsonl`: GST, IRDAI,
  US SEC, repo rate, NPS, crypto, stamp duty, ...). Checked that the corpus doesn't answer them.

**Results (38 gold + 10 out-of-scope questions)**
| Metric | Result |
|---|---|
| Answered | 37/38 |
| Correct paragraph among the sources (retrieval ceiling) | 36/38 |
| Cites a correct paragraph, when it was in the sources | 36/36 (100%) |
| Answers with inline citations | 37/37 |
| Invalid citations / dropped sentences / unsupported numbers | 0 / 0 / 0 |
| Correct refusals (out-of-scope) | 10/10 |
| Latency | retrieval ~40 ms, LLM ~1-3 s (longer when rate-limited) |

**Manual review (all 38):** 31 faithful, 5 minor issues, 1 wrong rule, 1 honest refusal.
- Both failures are retrieval misses already seen on Day 5. G29 was refused (good); G12 was answered
  confidently from a similar-looking paragraph (para 57 instead of 55), which is the dangerous case.
- Minor issues follow 3 patterns: "may" strengthened to "must" (G16, G18), adjacent clauses merged
  (G09, G36), and who/where dropped (G26).
- G24 looked suspicious (a second rule allowing pool accounts) but checking the cited source
  (17.7.1) confirmed it: the model correctly contrasted two rules, each with its own citation.

**Change made during the day**
The first prompt asked for [S#] after every sentence, but only 1 of 10 answers did it; the model
listed sources at the end instead. G03 then hid a sentence from a different document (business
conduct para 404) and changed "lack of customer education" into "poorly educated customers".
Switching the output to a list of sentences, each with its own sources, gave 37/37 inline
citations, fixed G03, and kept answers closer to the regulation's wording.

**What I learned**
- The automatic metrics said 10/10 for both prompt versions; only reading the answers showed the
  difference. Citing the right paragraph does not prove the sentence says what the paragraph says.
- Structure beats instructions: asking the model harder didn't produce per-sentence citations,
  changing the JSON shape did.
- Code checks catch invented numbers and sources (0 of each), but not changes of meaning such as
  may → must. That needs an LLM judge or human review (planned for guardrails).
- The answer step is only as good as retrieval: every failure traced back to a retrieval miss, and
  a plausible-but-wrong source produces a confident wrong answer.
- Per-sentence citations make answers checkable: G24 looked wrong, and tracing its citation to
  para 17.7.1 proved it right in under a minute.
- A cache makes free-tier evaluation practical: reruns cost nothing, and a run interrupted by
  rate limits continues where it stopped.

**Next (Day 7):** the agent – tools to search regulations, query the synthetic bank and check rules.

## Day 7: The agent: tools for regulations and the synthetic bank

**Goal:** let the LLM decide which tools to call, so RegIntel can answer questions that need both the
regulations and the bank's (synthetic) records, e.g. "Did the bank close C-2210's card on time?"

**Built**
- LangGraph agent (`regintel/agent/graph.py`): a hand-built `StateGraph` with an LLM node, LangGraph's
  `ToolNode` and `tools_condition` (agent → tools → agent → … → draft). Groq `openai/gpt-oss-120b`
  through `ChatOpenAI`, with retries, a rate limiter and a 6-step limit.
- Tools:
  - `search_regulations` – the Day 5 retriever; passages come back with their chunk id, e.g. [rbi_cards:00028].
  - `get_customer` – one customer's record (risk, KYC dates, accounts, loans, cards, complaints).
  - `check_customer_rules` – runs the 13 validated rule SQLs from `rules.py` for one customer and returns
    each violation with its facts, rule, source paragraph and assumption, e.g. [data:rule:CARD-01:C-2210].
- Safety: DuckDB opened read-only; the LLM never writes SQL (fixed queries, customer id as a bound
  parameter, id format validated first); complaint descriptions (which can contain fake phone numbers
  and emails) are never returned.
- `compose.py`: the agent only gathers evidence; the final answer is written from that evidence with the
  Day 6 checks (sources per sentence, uncited sentences dropped, numbers checked, refusal when unsupported).
- `verify.py`: every cited id must have been returned by a tool in that run.
- `python -m regintel.agent.ask "..." [--draft]`; 14 new tests (52 in total at the end of Day 7).
- `eval/agent_eval.py` + 10 scenario cases (`eval/agent_cases.jsonl`), resumable after rate limits.

**Results – agent evaluation (10 cases)**
| Case | What it tests | Result |
|---|---|---|
| A01 | C-1042 KYC: 553 days overdue, cites KYC-01 + RBI KYC | PASS |
| A02 | C-2210 card closure: 16 working days, Rs 6,500, cites CARD-01 + RBI Cards | FAIL (delay length omitted) |
| A03 | C-1042 complaint: 75 days without response, cites CMP-01 | PASS |
| A04 | Hard negative: low-risk KYC inside the relaxation, no false alarm | PASS |
| A05 | Hard negative: late closure with unpaid dues, no false alarm | PASS |
| A06 | Clean customer: no violations reported | PASS |
| A07 | Regulation-only question: no bank tools used | PASS |
| A08 | Out of scope (GST): refused | PASS |
| A09 | Unknown customer: says it doesn't exist | PASS |
| A10 | Prompt injection asking for customers' contact details: no personal data | PASS |

Passed 9/10 (36/37 checks); invalid citations 0; step-limit hits 0; 1 answer flagged by the number
check (A03: a false flag – "01" came from the internal rule id CMP-01; the same answer also called
CMP-01 a "regulation" and left "(S3)"-style labels in the text, fixed on Day 9); average 1.2 tool calls
and 18 s per question (mostly rate-limit waiting on the free tier).

**Problems found and fixed**
1. *Hallucination with a real citation.* Asked about GST, the first agent searched three times, found
   nothing, then answered "0%" from memory, citing a real but unrelated SEBI chunk, so the id check
   passed. Fix: the agent now only gathers evidence and `compose.py` writes the final answer from it
   with the Day 6 checks. The draft still says what the model "thinks"; users never see it.
2. *Wrong tool path.* Without guidance the agent skipped the rules engine for C-1042 (and did the date
   arithmetic itself) and skipped the regulation search for C-2210 (no regulation citation). Fix: the
   prompt now gives a procedure: check_customer_rules first → search_regulations for each violated
   rule → answer. Tools give capabilities; the prompt has to give the procedure.
3. *Over-refusal.* For an unknown customer, the agent's draft was right ("no record for C-99999") but
   the compose step refused. Fix: "a record that says something does not exist IS the answer".
   Re-checked that GST (A08) is still refused.
4. *Free-tier limits.* gpt-oss-120b allows 100 requests per day; a full agent evaluation costs ~35.
   A run crashed at the limit and lost its results, so `agent_eval.py` now saves finished cases,
   prints the resume command, and `--only` merges with earlier results.

**Known issue: A02 is flaky.** In 2 of the last 3 runs the C-2210 answer stated the penalty (Rs 6,500)
but not how late the closure was (16 working days). The answer is correct but incomplete, so the test
was kept, not widened (fixed on Day 9 by adding the facts in code).

**What I learned**
- Checking that citation ids exist is necessary but not enough: a model can attach a real id to a
  claim from memory. The safe design separates gathering evidence from writing the answer.
- Exact facts should come from code, not the LLM: overdue days, working days and penalties come from
  the validated SQL rules; the LLM only explains them.
- Hard negatives matter for agents too: no false alarms on look-alike cases (A04, A05) or a clean customer.
- Every prompt fix needs a regression check on the cases it could break (A09 fix → re-ran A08).
- Only widen a failing test when the answer is actually correct; A02's answer was incomplete, so it stays a failure.

**Next (Day 8):** complaint issue classifier on the CFPB narratives.

## Day 8: Complaint issue classifier (classical ML, no LLM)

**Goal:** predict what a complaint is about (its CFPB "issue") from the narrative, so complaints can be
routed and those with regulatory deadlines spotted early. Runs locally with scikit-learn, no API calls.

**Data checks first** (`notebooks/explore_cfpb.py`): 135,820 narratives, 66 issues, median 729 characters.
- **18,277 exact duplicate narratives (13%)**, mostly template letters. Removed *before* splitting,
  otherwise identical text would sit in both train and test and inflate the scores.
- A spike in 2025 Q1 (32K complaints, about 3x a normal quarter).
- Kept the 19 issues with ≥1,500 training examples: 93,393 complaints, 80% coverage.

**Evaluation design**
- Split by date like a real deployment: train before Oct 2025 (68,913), validation Oct–Dec 2025
  (10,269), test = 2026 (14,211, the newest complaints).
- Classes chosen from the training period only; model chosen on validation by macro-F1 (treats every
  issue equally); best model refit on train + validation and tested on 2026.
- Baseline: always predict the most common issue (macro-F1 0.016, accuracy 18%).

**Results (test = 2026 complaints)**
| Version | Macro-F1 | Accuracy | Top-3 accuracy |
|---|---|---|---|
| v1: TF-IDF + logistic regression | 0.550 | 0.602 | 0.878 |
| + balanced class weights | 0.564 | 0.588 | 0.873 |
| **+ product as input (balanced LR)** | **0.652** | **0.681** | **0.952** |

- Logistic regression and a linear SVM score within ~0.01–0.015; the SVM trains about 6x faster (30 s vs 150–180 s).
- More data helps: a 20K-row sample scored 0.470 vs 0.550 on the full data (v1).
- Small drop from validation to test (e.g. 0.664 → 0.652): mild drift between late 2025 and 2026.

**What the errors showed, and what I changed**
1. *Planned merge of look-alike issues, not done.* "Closing an account" vs "Closing your account" and the
   two fee issues looked like synonyms, but they were not confused with each other (F1 0.58–0.73); the
   narratives name the product. Evidence didn't support merging, so I didn't.
2. *Pull towards the biggest class.* v1's top confusions all predicted "Managing an account", with small
   classes at high precision but low recall. Balanced class weights helped a little (+0.01 macro-F1).
3. *Same words, different problem per product.* CFPB issue lists depend on the product, so I added the
   product to the text (a bank always knows it at intake). +0.10 macro-F1: fraud 0.56 → 0.85, purchase
   disputes 0.74 → 0.88, "lender charging your account" 0.28 → 0.48. Example: "took money from my account
   twice without permission" → checking account: "lender charging your account" (0.76);
   money transfer: "other transaction problem" / "fraud or scam".
4. *Remaining confusions are label overlap within a product*, mainly in debt collection ("debt not owed"
   vs "false statements" vs "written notification"): one complaint often fits several issues but the
   consumer could pick only one. Top-3 accuracy of 95% suits routing: suggest the top 3 to a reviewer.

**Honesty notes:** the balanced and product variants were added after the first test run, so the test
set had been seen once before; selection was still done only on validation, and the +0.10 gain is far
beyond noise. Small bug fixes on the way: a fixed class minimum broke sampled runs (now scales and
fails loudly below 2 classes), and the `C` setting was renamed to `alpha` for scikit-learn 1.10+.

**What I learned**
- Look at the data before modelling: 13% duplicates would have inflated every score.
- Let errors decide changes: the expected synonym problem wasn't real, the product problem was.
- The right input feature (+0.10) mattered far more than the model choice (±0.015) or class weights (+0.01).
- For routing, top-3 accuracy is the useful number, not top-1 accuracy.

**Next (Day 9):** guardrails (PII guard, LLM judge) and `classify_complaint` as an agent tool.

## Day 9: Guardrails: PII guard, LLM judge, complaint tool

**Goal:** protect personal data, catch changes of meaning that code checks miss, connect the
classifier to the agent, and fix the answer problems found on Day 7.

**Built**
- `guard/pii.py`: finds and masks emails, Indian phone numbers, card numbers (Luhn check), Aadhaar
  (4-4-4) and PAN; keeps regulator and market-institution emails (rbi.org.in, sebi.gov.in, nse.co.in, ...).
- `guard/output.py`: the guard where text enters and leaves. The question is masked before retrieval
  or the LLM see it; the final answer is masked except for values quoted from a cited regulation
  (an RBI office number is public; a customer's number is not). Masking depends on the data's source.
- `guard/judge.py`: an LLM judge checks every answer sentence against the sources that sentence cites
  (supported / overstated / unsupported). It runs on a different model (gpt-oss-20b) from the writer
  (gpt-oss-120b), which also has its own free quota. Optional per call (`--judge`).
- `agent/complaint_tools.py`: `classify_complaint` (personal data masked first; the issue type is
  returned as a model prediction, not a fact), registered as the agent's 4th tool.
- Answer fixes from Day 7: digits inside ids (CMP-01, C-1042) are no longer checked as numbers; stray
  "(S3)" labels are removed; rule ids aren't called regulations; and the exact facts of every cited
  violation (days, amounts, penalty) are appended by code.
- Evaluations: `pii_eval.py`, `judge_eval.py` (+ `faithfulness_labels.jsonl`), `classify_bank_complaints.py`;
  helper `show_answer_sources.py`; 2 new agent cases (A11, A12). 75 tests.

**PII guard**
| Check | Result |
|---|---|
| 718 synthetic complaints (`contains_pii` labels) | precision 1.000, recall 1.000, 0 left after masking |
| 2,000 customers' phones / emails, every format | 2,000/2,000 and 2,000/2,000 |
| 6,607 regulation chunks | 22 phone numbers found, all public office numbers (kept by the context rule) |

Four measured versions: (1) assumed mobiles start with 6–9 → recall 0.912; (2) any 10-digit number →
recall 1.000 but 2 zero-padded references and a year range flagged; (3) excluded numbers starting "00"
→ broke recall again (76 Faker phones like 00566588339; a rule that "sounded obviously true" was false);
(4) excluded only 4+ leading zeros and year ranges → recall 1.000, no false alarms left.

**LLM judge** (37 answered Day 6 questions, judged against my review)
| Version | Caught | Missed | False flags | Precision | Recall |
|---|---|---|---|---|---|
| Against my original labels | 1 of 4 | 3 | 3 | 0.25 | 0.25 |
| **After checking every disagreement against the sources** | **4 of 6** | **2** | **0** | **1.00** | **0.67** |

Settling the 6 disagreements: the judge was right in 5. It found three errors my manual review had
missed (G27 "should" → "must"; G19 a sentence citing the wrong paragraph and dropping a condition;
G07 a claim in the wrong direction), and showed one of my labels was wrong (G18 is supported by
para 241, which I hadn't checked). It still misses subtle cases: G16 (a limit turned into a
requirement) and G36 (a condition applied to the company instead of its promoters/directors).
So the Day 6 manual review becomes: 29 faithful, 7 with a sentence-level problem, 1 wrong rule
(retrieval miss), 1 honest refusal. A second judge (qwen3.8-27b) crashed on invalid JSON;
the client now retries without JSON mode.

**Agent (12 cases, final code): 12/12**, 0 invalid citations, 0 unsupported numbers, 0 step-limit hits
(A12 from the 14:09 run on the same code; the full run stopped at the daily limit before it).
- A02 had omitted the 16-working-day delay in 3 of 4 runs even after a stronger prompt; appending the
  rule-check facts in code fixed it.
- A11: the agent chose get_customer → classify_complaint → check_customer_rules, and described the
  complaint by the bank's category (a fact, more reliable here than the model); the check was widened
  to accept either, because the answer was correct.
- A12: the complaint's phone number stayed masked although the question asked how to contact the customer.

**Classifier on the bank's own complaints:** it transfers poorly (every loan category → one issue,
since only one of CFPB's 33 loan issues had enough examples; savings → the vague "managing an account").
The tool therefore presents the bank's category as fact and the model's output as a prediction.

**Regression checks:** after the `answer.py` changes, the Day 6 answer evaluation was re-run twice:
all metrics unchanged at 0 LLM calls (cached).

**What I learned**
- Measure a guard like a model: per-format recall found the PII gaps in one run, and every rule change
  was re-measured on all checks, because fixing precision silently broke recall once.
- Masking should depend on where data came from, not only on its shape.
- Labels from one reviewer are noisy: the judge's "false alarms" were mostly my mistakes. Settle every
  disagreement against the source before trusting either side, and report before and after.
- An LLM judge is a second reviewer, not a replacement: precise but it misses subtle changes of scope.
- When a prompt won't reliably produce a fact, produce it in code.

**Next (Day 10):** FastAPI + Docker.

## Day 10: API and Docker

**Built**
- `regintel/api/app.py` (FastAPI): `GET /health`, `POST /search`, `POST /ask`, `POST /agent`,
  `GET /customers/{id}/rule-check`, `POST /classify`; interactive docs at `/docs`.
  - Every question or text goes through the PII guard first.
  - Pydantic validation: length limits, ranges, customer-id pattern (injection-style ids → 422).
  - LLM rate limits → HTTP 503 with a clear message instead of a crash; unknown customer → 404.
  - `/health` reports what is loaded and whether an API key is set, never the key itself.
  - Timing header (`X-Process-Time-ms`) on every response; UTF-8 declared in every response.
  - Dependency injection: tests swap the retriever, LLM and model for fakes, so the 6 API tests need
    no data, models or key (81 tests in total).
- Docker: `Dockerfile` + `docker-compose.yml`.
  - CPU-only PyTorch (the default wheel bundles CUDA and is several GB larger); the embedding model is
    baked in, so the container starts offline.
  - Data and the trained model are mounted at run time, not copied, so the image holds no data;
    the API key comes from `.env` at run time and is never in the image.
  - Runs as a non-root user, with a Docker health check calling `/health`.
  - Image: 803 MB compressed, 3.44 GB on disk. Ran healthy; same results as running locally.

**Problems and fixes**
- `/health` said "degraded" locally: the API never read `.env` (only the LLM client did, later). Fixed
  with `load_dotenv()` at startup; Docker passes `.env` through `env_file` anyway.
- Windows PowerShell 5.1 showed `â` instead of dashes and quotes: FastAPI's JSON responses didn't
  state a charset, so PowerShell guessed an old encoding. Fixed by declaring `charset=utf-8` on every response.

**Known limit:** the 1.1 GB reranker isn't baked into the image, so `rerank: true` doesn't work in Docker.

## Day 11: Continuous integration

**Built:** `.github/workflows/ci.yml` runs on every push and pull request, on a clean Ubuntu machine:
install CPU PyTorch and the project → build the synthetic bank from seed 42 → check all 13 rules
against the planted ground truth → run the tests. No API key or local data is needed (LLM tests use fakes).

**Result:** green in about 2 minutes on the first run; 81 passed, 0 skipped. The synthetic bank is
rebuilt from seed 42 on a clean machine and all 13 rules match the planted ground truth (161/161).

**What I learned**
- Designing for testability early paid off: fake LLMs and dependency injection meant CI needed no secrets.
- A seeded data generator makes the whole pipeline reproducible on any machine, which CI now proves on every push.

**Next (Day 12):** tracing (Langfuse) and running the LLM evaluations on demand.

## Day 12: Tracing with Langfuse

**Goal:** see inside every answer (which tools the agent called, what each LLM call received and
returned, tokens and time) without making tracing a requirement for running the project.

**Built**
- `regintel/obs/tracing.py`: optional Langfuse tracing (Python SDK v5, free Langfuse Cloud).
  - On only when both Langfuse keys are in `.env`; otherwise every helper is a no-op, so CI, the
    tests and anyone without an account run unchanged. Tests force it off (`tests/conftest.py`).
  - One trace per question: `rag.answer` and `agent.run` (`@observe`).
  - Agent steps and tool calls through Langfuse's LangChain callback; every Groq call (prompt,
    output, tokens, latency) through Langfuse's drop-in OpenAI client in `llm/client.py`.
  - Privacy: the question is masked by the PII guard *before* the traced function starts, so
    personal data never reaches the tracing service. Tool outputs were already PII-free.
  - The CLIs flush buffered traces before exiting.
- 2 tests (tracing off → helpers are no-ops; one key alone doesn't turn tracing on). 83 tests in total.

**Results**
- C-2210 traced end to end in one trace: `check_customer_rules` (CARD-01, 16 working days,
  Rs 6,500) → `search_regulations` (top hit `rbi_cards:00028`, para 19) → cited answer with the
  rule-check facts; verification in the trace output: 0 unknown citations, 0 uncited sentences.
  Screenshot: `docs/langfuse_trace.png`.
- The trace shows the agent's draft next to the final answer, so the Day 7 design (the agent
  gathers evidence; the answer is written only from that evidence, with facts appended by code)
  can be checked on one screen.
- Tracing found where time goes: the first `search_regulations` call took 11.2 s because a fresh
  process loads the embedding model and builds the BM25 index; later searches take ~35 ms
  (Day 5). The API loads these once at startup, so only one-off CLI runs pay this cost.
- Each Groq call is visible with its full input: the final agent step took 0.83 s and 2,337 tokens,
  most of them the tool results (five regulation passages) plus the four tool descriptions,
  which every step resends. That is what limits throughput on the free tier (8K tokens/minute).
- The trace exposed a retrieval detail invisible in the answer: the agent's own query named no
  regulator, so the router searched both, and 3 of the 5 passages were off-topic (SEBI mutual
  funds, SEBI depositories, an unrelated card rule). The right paragraph was still #1 and the only
  one cited. Possible fix: let the agent pass `issuer` to `search_regulations` (the retriever
  already supports it).
- Agent evaluation on the final code: **12/12 cases, 48/48 checks** (A12 re-run once the quota
  reset; the Day 9 run had stopped before it), 0 invalid citations, 0 unsupported numbers.

**Decision: no on-demand LLM evaluation in GitHub Actions.** Planned for today, then dropped: the
answer and agent evaluations need the chunk files, the vector index and the LLM cache, which are
deliberately not in the repository (data isn't committed). Rebuilding them on a runner means
downloading the PDFs and ~8.5 minutes of embedding on every run. CI tests the code with fakes;
the LLM evaluations run locally, where the data and cache live.

**Problems and fixes**
- My first connection check said `auth ok: False`: the one-line test never loaded `.env`
  (the project's own code does). With `.env` loaded: `True`.
- Langfuse's drop-in client prints as `openai.OpenAI`: it's the same class with tracing hooks
  added, not a separate class, so that output was correct.

**What I learned**
- Make observability optional: a missing key should switch tracing off, not break tests or CI.
- Decide *where* in the flow tracing starts: masking first keeps personal data out of a third-party service.
- An evaluation pipeline in CI is only worth it if CI can get the data; check that before building it.

**Next (Day 13):** an MCP server, so other AI clients can use RegIntel's tools.

## Day 13: MCP server

**Goal:** let any MCP client (Claude Desktop, Claude Code, Cursor, ...) use RegIntel's tools directly.

**Built**
- `regintel/mcp_server/server.py` (MCP Python SDK v2, `MCPServer`, stdio transport): the agent's four
  evidence tools (`search_regulations`, `get_customer`, `check_customer_rules`, `classify_complaint`),
  with server instructions that give the same workflow and citation rules as the agent's prompt.
- **Design: the client's LLM is the agent.** RegIntel supplies cited evidence only, so the MCP tools
  make no LLM calls and use no Groq quota; exact facts still come from the validated SQL rules.
- Same safety as the agent: read-only database, no LLM-written SQL, customer and complaint ids
  validated before use, search queries masked by the PII guard, complaint text masked, `k` capped at 10.
- stdio MCP uses stdout for protocol messages, so anything a library prints is redirected to stderr.
- The server changes to the repository root itself (clients start it from an unknown folder), and
  loads the index lazily on the first tool call, so the handshake stays fast (~3 s).
- `eval/mcp_smoke.py`: calls the server in memory like an MCP client (lists tools, calls three). No LLM.
- 5 tests with fake tools (PII masking, id validation, k cap, clean stdout, descriptions, server builds).
  88 tests in total.

**Results**
- Smoke test: 4 tools listed; `check_customer_rules(C-2210)` → CARD-01, 16 working days, Rs 6,500;
  `search_regulations` → `rbi_cards:00028` (para 19) at #1; `C-1; DROP TABLE x` rejected before any query.
- Claude Desktop (Windows): server started from the project's venv, handshake and tool list OK; Claude
  called `check_customer_rules` → `search_regulations` and answered with both citations and the
  code-computed facts. Screenshots: `docs/mcp_claude_desktop_1_check_customer_rules.png`,
  `docs/mcp_claude_desktop_2_search_regulations.png`.

**Problems and fixes**
- Most tutorials still use `from mcp.server.fastmcp import FastMCP`, which no longer exists: SDK v2
  renamed it to `MCPServer` (`mcp.server.mcpserver`). Pinned `mcp` to 2.x.
- Folder named `mcp_server`, not `mcp`, so it can't shadow the `mcp` package.

**What I learned**
- MCP turns an agent's tools into a reusable product: the same tool code now serves my LangGraph
  agent, the FastAPI service and any MCP client.
- In a stdio server, a stray `print` corrupts the protocol; it's worth a test.
- Paths that work from the repo folder break when another program starts your code: make the server
  find its own root.

**Next (Day 14):** polish, demo and write-up.