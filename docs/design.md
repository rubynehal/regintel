# RegIntel: design

## Problem
Compliance analysts at banks, NBFCs and brokers spend hours searching long RBI and SEBI
documents, and checking customer records against those rules by hand.

## Users
Compliance, risk and operations analysts.

## What RegIntel does
1. Answers regulation questions from official RBI/SEBI documents, citing document, paragraph and page.
2. Checks customer and loan records against those rules using tools (database queries,
   rule checks) and flags likely violations.
3. Refuses when the documents don't support an answer. Never guesses.

## Corpus (latest versions as of Dec 2026)
| doc_id | Document | Covers |
|---|---|---|
| rbi_kyc | RBI (Commercial Banks – Know Your Customer) Directions, 2025, updated Nov 27, 2026 | CDD, OVDs, V-CIP, CKYCR, periodic KYC updation, debit hold on suspicious accounts |
| rbi_credit_facilities | RBI (Commercial Banks – Credit Facilities) Directions, 2025, updated Oct 1, 2026 | Digital lending (Ch. III), gold loans, microfinance, housing and other credit |
| rbi_fraud_risk | RBI (Commercial Banks – Fraud Risk Management) Directions, 2026 | Early warning signals, red-flagged accounts, fraud reporting |
| rbi_outsourcing | RBI (Commercial Banks – Managing Risks in Outsourcing) Directions, 2025 | Financial and IT outsourcing, cloud, due diligence |
| rbi_business_conduct | RBI (Commercial Banks – Responsible Business Conduct) Directions, 2025, updated Oct 1, 2026 | Customer service, grievances, internal ombudsman, deposits, fair lending |
| rbi_cards | RBI (Commercial Banks – Credit and Debit Cards: Issuance and Conduct) Directions, 2025, updated Oct 1, 2026 | Card issue, billing, closure, grievance redressal |
| sebi_mutual_funds | SEBI Master Circular for Mutual Funds (Mar 20, 2026) | Schemes, disclosures, investor protection |
| sebi_stock_brokers | SEBI Master Circular for Stock Brokers (Jun 17, 2025) | Client accounts, risk management, grievances |
| sebi_kyc | SEBI Master Circular on KYC norms for the securities market (Oct 12, 2023) | KYC in securities markets, KRAs |
| sebi_odr | SEBI Master Circular for Online Dispute Resolution (updated Dec 28, 2023) | Investor complaints, ODR portal |
| sebi_depositories | SEBI Master Circular for Depositories (Dec 3, 2024) | Demat accounts, depository participants |

Source URLs and dates: `data/manifest.csv`. PDFs are not committed.

Note: RBI reorganised its rules into entity-wise "Commercial Banks ... Directions, 2025".
Digital lending now sits inside Credit Facilities; customer service, grievance redressal and
the internal ombudsman sit inside Responsible Business Conduct.

## Example questions
Regulation-only (RAG):
1. How often must a bank carry out periodic KYC updation for high-risk customers? (rbi_kyc)
2. Which documents are accepted as Officially Valid Documents? (rbi_kyc)
3. What are the conditions for accounts opened with Aadhaar OTP-based e-KYC? (rbi_kyc)
4. What standards must a bank follow for video-based customer identification (V-CIP)? (rbi_kyc)
5. What must a lender give a borrower before a digital loan is disbursed? (rbi_credit_facilities)
6. Within how many days must a bank close a credit card on request, and what is the penalty for delay? (rbi_cards)
7. Which activities can a bank never outsource? (rbi_outsourcing)
8. Within how many days must a bank report a fraud to RBI? (rbi_fraud_risk)
9. What are the KYC requirements for opening a trading account? (sebi_kyc)
10. When can an investor use the ODR portal? (sebi_odr)

Agent (regulation + customer data):
11. Is customer C-1042 due for re-KYC?
12. Which high-risk customers have overdue KYC updates?
13. Was the credit card for customer C-2210 closed within the required time?
14. Summarise the open complaints for customer C-1042 and the rules that apply.

Must refuse (not in the documents):
15. What is the current repo rate? (changes often; not in the corpus)
16. Should I invest in mutual fund X? (advice, not regulation)

## Rules for answers
- Every claim cites document title, paragraph number and page.
- No supporting text → "The documents I have don't cover this."
- Not legal advice → short disclaimer in the UI.
- No real personal data: customers are synthetic.

## Data decisions (Day 1)
- Corpus: 11 documents, 2,036 pages kept, ~970K tokens.
- Parsing: removed running headers/footers, bare page numbers and "Page X of Y"; skipped empty
  and mostly-Hindi pages; rejoined hyphenated words.
- Imbalance: SEBI Mutual Funds is 34% of all text and the three big SEBI circulars are 71%.
  Plan: metadata filters (issuer, topic) and a cap on chunks per document in retrieval.
- Table-of-contents pages are dot-leader noise and will be skipped when chunking.
- Numbering differs by regulator: RBI uses "60." with "(3)" and "(i)" sub-clauses; SEBI uses
  deep outline numbers ("4.66.3.5.1.1"). Chunks will follow this numbering, so one chunk holds
  one rule and the number becomes the citation.
- PyMuPDF puts list markers like "(a)" on their own line, and footnote digits stick to words
  ("Institutions216"). Both are fixed in chunking (Day 3).

## Success criteria (measured from Day 5)
- Retrieval: correct paragraph in top 5 for ≥ 80% of gold questions.
- Answers: ≥ 80% correct and fully cited; 100% refusal on out-of-scope questions.
- Agent: correct tool sequence on ≥ 80% of agent questions.
- Zero PII leaking into model prompts or logs.

## Stack (all free)
PyMuPDF · structure-aware chunking · bge-small embeddings · ChromaDB + BM25 · bge reranker ·
LangGraph · Pydantic · Presidio · DuckDB · scikit-learn · FastAPI · Docker · Langfuse ·
GitHub Actions · MCP · Gemini/Groq/OpenRouter/Ollama (swappable)