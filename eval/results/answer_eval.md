# Answer evaluation (openai/gpt-oss-120b, k=6)

## Gold questions (answerable)

| Metric | Result |
|---|---|
| Answered (not refused) | 37/38 (97%) |
| Correct paragraph among the sources (retrieval ceiling) | 36/38 (95%) |
| Cites a correct paragraph | 36/38 (95%) |
| Cites a correct paragraph, when it was in the sources | 36/36 (100%) |
| Answers with invalid citation labels | 0/38 (0%) |
| Answers where an uncited sentence was dropped | 0/37 (0%) |
| Answers with numbers not in cited sources | 0/37 (0%) |
| JSON parse errors | 0 |

## Out-of-scope questions (should refuse)

Correct refusals: **10/10 (100%)**

### Gold questions refused

- G29: model refused (correct para in sources: False)

### Gold answers citing the wrong paragraph

- G12: cited ['rbi_outsourcing 57'] (correct para in sources: False)

