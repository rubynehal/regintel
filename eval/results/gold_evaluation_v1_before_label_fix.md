# Retrieval evaluation: gold set (38 questions)

| Configuration | Hit@1 | Hit@3 | Hit@5 | MRR | ms/query |
|---|---|---|---|---|---|
| vector only | 22/38 | 28/38 | 34/38 | 0.69 | 20 |
| hybrid + routing (Day 4) | 29/38 | 33/38 | 33/38 | 0.81 | 40 |
| + glossary | 30/38 | 33/38 | 33/38 | 0.82 | 39 |
| + glossary + rerank | 31/38 | 36/38 | 37/38 | 0.89 | 8609 |
| vector + rerank (no hybrid) | 32/38 | 36/38 | 37/38 | 0.90 | 9449 |

## By regulator (Hit@1 | Hit@3 | Hit@5 | MRR)

| Configuration | RBI | SEBI |
|---|---|---|
| vector only | 15/21 | 19/21 | 21/21 | 0.83 | 7/17 | 9/17 | 13/17 | 0.51 |
| hybrid + routing (Day 4) | 20/21 | 20/21 | 20/21 | 0.95 | 9/17 | 13/17 | 13/17 | 0.63 |
| + glossary | 20/21 | 20/21 | 20/21 | 0.95 | 10/17 | 13/17 | 13/17 | 0.67 |
| + glossary + rerank | 19/21 | 21/21 | 21/21 | 0.95 | 12/17 | 15/17 | 16/17 | 0.81 |
| vector + rerank (no hybrid) | 20/21 | 21/21 | 21/21 | 0.98 | 12/17 | 15/17 | 16/17 | 0.81 |

## Router

Correct 27/38 · searched both 11/38 · **wrong 0/38** (a wrong route removes the answer from the search)
