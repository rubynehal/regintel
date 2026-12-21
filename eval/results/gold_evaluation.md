# Retrieval evaluation: gold set (38 questions)

| Configuration | Hit@1 | Hit@3 | Hit@5 | MRR | ms/query |
|---|---|---|---|---|---|
| vector only | 23/38 | 31/38 | 36/38 | 0.73 | 15 |
| hybrid + routing (Day 4) | 32/38 | 36/38 | 36/38 | 0.89 | 33 |
| + glossary | 33/38 | 36/38 | 36/38 | 0.90 | 35 |
| + glossary + rerank | 32/38 | 37/38 | 37/38 | 0.91 | 7052 |
| vector + rerank (no hybrid) | 34/38 | 37/38 | 38/38 | 0.94 | 7651 |

## By regulator (Hit@1 | Hit@3 | Hit@5 | MRR)

| Configuration | RBI | SEBI |
|---|---|---|
| vector only | 15/21 | 19/21 | 21/21 | 0.83 | 8/17 | 12/17 | 15/17 | 0.61 |
| hybrid + routing (Day 4) | 20/21 | 20/21 | 20/21 | 0.95 | 12/17 | 16/17 | 16/17 | 0.80 |
| + glossary | 20/21 | 20/21 | 20/21 | 0.95 | 13/17 | 16/17 | 16/17 | 0.84 |
| + glossary + rerank | 19/21 | 21/21 | 21/21 | 0.95 | 13/17 | 16/17 | 16/17 | 0.85 |
| vector + rerank (no hybrid) | 20/21 | 21/21 | 21/21 | 0.98 | 14/17 | 16/17 | 17/17 | 0.89 |

## Router

Correct 27/38 · searched both 11/38 · **wrong 0/38** (a wrong route removes the answer from the search)
