# Retrieval evaluation: smoke set (12 questions)

| Configuration | Hit@1 | Hit@3 | Hit@5 | MRR | ms/query |
|---|---|---|---|---|---|
| vector only | 9/12 | 12/12 | 12/12 | 0.88 | 19 |
| hybrid + routing (Day 4) | 10/12 | 12/12 | 12/12 | 0.90 | 28 |
| + glossary | 11/12 | 12/12 | 12/12 | 0.96 | 26 |
| + glossary + rerank | 12/12 | 12/12 | 12/12 | 1.00 | 6994 |
| vector + rerank (no hybrid) | 11/12 | 11/12 | 12/12 | 0.94 | 7400 |

## By regulator (Hit@1 | Hit@3 | Hit@5 | MRR)

| Configuration | RBI | SEBI |
|---|---|---|
| vector only | 8/10 | 10/10 | 10/10 | 0.90 | 1/2 | 2/2 | 2/2 | 0.75 |
| hybrid + routing (Day 4) | 8/10 | 10/10 | 10/10 | 0.88 | 2/2 | 2/2 | 2/2 | 1.00 |
| + glossary | 9/10 | 10/10 | 10/10 | 0.95 | 2/2 | 2/2 | 2/2 | 1.00 |
| + glossary + rerank | 10/10 | 10/10 | 10/10 | 1.00 | 2/2 | 2/2 | 2/2 | 1.00 |
| vector + rerank (no hybrid) | 10/10 | 10/10 | 10/10 | 1.00 | 1/2 | 1/2 | 2/2 | 0.62 |

## Router

Correct 11/12 · searched both 1/12 · **wrong 0/12** (a wrong route removes the answer from the search)
