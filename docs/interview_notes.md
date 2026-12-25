# RegIntel: interview notes

## 60-second pitch

RegIntel is an agentic compliance copilot for Indian banking and securities rules. You ask a question
in plain English and get an answer grounded only in 11 official RBI and SEBI documents, with a
citation on every sentence, and a refusal when the documents don't cover it. It can also check a
synthetic bank's customers against 13 rules I wrote as SQL, so it answers questions like "Did the
bank close C-2210's credit card on time, and what penalty does it owe?" with the exact facts from
the database and the regulation paragraph behind them.

The part I'm proudest of is the evaluation: a 38-question held-out gold set for retrieval (MRR 0.90),
161 planted violations the rules must find (161/161, 0 false alarms), 12 agent scenarios including
hard negatives and a prompt injection (12/12), and a PII guard measured like a model (precision and
recall 1.0). It ships as a FastAPI service in Docker, with CI, optional Langfuse tracing, and an MCP
server so Claude Desktop can use the tools directly. All on free tiers.

## Architecture in one breath

PDFs → parse and clean (PyMuPDF) → structure-aware chunks (one numbered paragraph = one chunk) →
hybrid retrieval (BM25 + bge-small vectors, reciprocal rank fusion, regulator routing, acronym
glossary) → LLM answer as a list of sentences, each with its own sources → code checks citations
and numbers → PII guard and optional LLM judge.

Agent: LangGraph with 4 tools (search regulations, get customer, check 13 SQL rules, classify a
complaint). The agent only gathers evidence; a separate step writes the answer from that evidence,
and code appends the exact facts.

Interfaces: CLI, FastAPI (Docker), MCP server. Ops: GitHub Actions CI, Langfuse tracing.

## Key numbers

| Area | Result |
|---|---|
| Corpus | 11 documents, 2,030 pages, ~953K tokens, 6,607 chunks |
| Retrieval (38 held-out questions) | Hit@5 36/38, MRR 0.90 at 35 ms; with reranker 0.94 at ~7 s |
| Answers | correct paragraph cited 36/36 when retrieved; 0 invented sources or numbers; 10/10 out-of-scope refused |
| Manual review of 38 answers | 29 faithful, 7 sentence-level problems, 1 wrong (retrieval miss), 1 refusal |
| Rules on the synthetic bank | 161/161 planted violations found, 0 false alarms, 21 hard negatives never flagged |
| Agent scenarios | 12/12 cases, 48/48 checks |
| Complaint classifier (2026 test set) | macro-F1 0.65, top-3 accuracy 0.95 (baseline 0.02) |
| PII guard | precision 1.000, recall 1.000 on 718 complaints; 2,000/2,000 phones and emails |
| LLM judge (after adjudication) | precision 1.00, recall 0.67 |
| Tests / CI | 88 tests, green in ~2 minutes, no secrets needed |

## Design decisions and trade-offs

1. **Chunk by the document's own numbering.** One numbered paragraph per chunk, so the paragraph
   number is the citation. Chunker v2 alone took smoke MRR from 0.69 to 0.88 with the same search.
2. **Hybrid search with RRF, not a weighted blend.** BM25 and cosine scores are on different scales;
   RRF uses only ranks, so there's nothing to tune. Exact numpy search instead of an approximate
   index: 6,607 vectors take milliseconds, and results are identical on every run.
3. **Reranker off by default.** Best quality (0.94 MRR) but ~200x slower on CPU. Kept as an option.
4. **Per-sentence citations as JSON.** Asking the model to cite inline worked in 1 of 10 answers;
   changing the output shape to sentences-with-sources worked 37/37. Structure beats instructions.
5. **Separate evidence gathering from answer writing.** The first agent answered a GST question
   from memory and attached a real but unrelated citation, so the id check passed. Now the agent
   only gathers evidence and a compose step writes from it with the same checks.
6. **Exact facts from code, not the LLM.** Days overdue, working days and penalties come from
   validated SQL and are appended by code. A prompt fix failed 3 times out of 4; code fixed it.
7. **Synthetic data with planted ground truth.** I can score the rules and the agent on precision
   and recall instead of judging by eye, with hard negatives that look like violations.
8. **Masking depends on where data came from.** A phone number quoted from an RBI paragraph is
   public; a customer's is not. Questions are masked before retrieval, the LLM or tracing see them.
9. **Free tiers as a constraint.** Response cache, resumable evaluations, a second model for the
   judge (separate quota), and MCP tools that use no LLM at all.
10. **MCP: the client's LLM is the agent.** RegIntel exposes evidence tools; the same tool code
    serves my LangGraph agent, the API and any MCP client.

## Problems I hit and what I learned

- **Labels can be wrong, not the model.** 3 of 5 first-run gold misses were labelling issues; the
  "SEBI is weak" finding (MRR 0.67) became 0.84 after the fix. I kept the before-fix results.
- **The LLM judge was right more often than me.** Against my labels it scored 0.25/0.25. Checking
  every disagreement against the sources, it was right in 5 of 6 and found 3 errors I had missed.
- **A rule that "sounds obviously true" broke recall.** "No phone starts with 00" missed 76
  numbers; the evaluation caught it at once. Every guard change was re-measured on all checks.
- **Look at data before modelling.** 13% of CFPB narratives were duplicates; removing them before
  the split prevented inflated scores. Adding the product as input gave +0.10 macro-F1, far more
  than model choice (±0.015).
- **Tracing found what metrics didn't.** The first search in a fresh process takes 11 s (model
  load), and the agent's own queries sometimes name no regulator, so 3 of 5 passages were off-topic.
- **Reproducibility.** ChromaDB's approximate index gave different results between identical runs;
  switching to exact search fixed it. A seeded generator lets CI rebuild the bank and re-check all
  161 violations on every push.

## Limitations (say these before they're asked)

- Small evaluation sets: 38 gold questions, so one question ≈ 0.03 MRR. 1–2 question differences are noise.
- The bank is synthetic; real data would need its own rules review and access controls.
- The judge misses subtle changes of scope (recall 0.67), so it's a second reviewer, not a replacement.
- The classifier is trained on US CFPB complaints and transfers poorly to the bank's own categories,
  so the tool presents its output as a prediction.
- Working days ignore bank holidays; the corpus is 11 documents, not the full rulebook.
- LLM evaluations run locally, not in CI, because the index and cache aren't committed.

## Likely questions

**Why not just use a long-context model with all the documents?** ~953K tokens is too large for most
context windows and expensive per question; retrieval also gives paragraph-level citations.

**How do you know answers are faithful?** Four layers: citations checked against the sources given;
numbers must appear in the cited source; an LLM judge checks each sentence; and a manual review of
all 38 gold answers, adjudicated against the judge.

**What stops hallucination?** Sentences without a valid source are dropped, an answer with no cited
sentence becomes a refusal, and the agent's draft never reaches the user. 10/10 out-of-scope
questions were refused.

**How do you stop SQL injection or data leaks from the agent?** The LLM never writes SQL: fixed
queries with bound parameters, a read-only database, ids validated first, complaint text masked.
A prompt-injection scenario asking for contact details is one of the 12 tests.

**What would you do with more time?** Let the agent pass the regulator to search (the trace showed
why); a bigger, independently labelled gold set; a reranker on GPU; fine-tune the embedding model on
regulation text; extend the rules to more of the corpus.

**How would this run in production?** The API is already containerised with health checks and
rate-limit handling; next would be a managed vector store, a paid LLM tier, auth on the API,
tracing kept on, and the evaluations scheduled against a stored index.
