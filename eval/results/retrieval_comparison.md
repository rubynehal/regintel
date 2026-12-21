| Configuration | Hit@1 | Hit@5 | MRR |
|---|---|---|---|
| vector only | 9/12 | 12/12 | 0.88 |
| BM25 only | 9/12 | 11/12 | 0.80 |
| hybrid (RRF) | 9/12 | 12/12 | 0.86 |
| hybrid + routing | 10/12 | 12/12 | 0.90 |
| hybrid + routing + main | 10/12 | 12/12 | 0.90 |

Rank of the first correct chunk per question (- = not in top 5):

| Q | vector only | BM25 only | hybrid (RRF) | hybrid + routing | hybrid + routing + main |
|---|---|---|---|---|---|
| S01 | 1 | 1 | 1 | 1 | 1 |
| S02 | 1 | 1 | 1 | 1 | 1 |
| S03 | 1 | 1 | 1 | 1 | 1 |
| S04 | 1 | 1 | 1 | 1 | 1 |
| S05 | 1 | 4 | 1 | 1 | 1 |
| S06 | 2 | 1 | 2 | 1 | 1 |
| S07 | 1 | 3 | 2 | 2 | 2 |
| S08 | 1 | 1 | 1 | 1 | 1 |
| S09 | 1 | 1 | 1 | 1 | 1 |
| S10 | 2 | - | 3 | 3 | 3 |
| S11 | 1 | 1 | 1 | 1 | 1 |
| S12 | 2 | 1 | 1 | 1 | 1 |
