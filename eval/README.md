# Evaluation sets

## smoke_questions.jsonl (12 questions)
Quick check written on Day 3. The router (Day 4) was tuned while seeing these questions,
so they are not a fair test of how the system generalises. Kept for continuity.

## gold.jsonl (38 questions)
The main held-out test set, written on Day 5 after the Day 4 router and chunker were tuned.
None of them were changed to fit these questions.

### How the passages were chosen
`sample_for_gold.py` draws a seeded random sample (seed 11) of 41 passages, spread across all
11 documents (3-5 per document). It only uses main-text chunks with a paragraph number and at
least 400 characters, and skips paragraphs already used in the smoke set.

### How the questions were written
Questions were drafted by an AI assistant (Claude) from the sampled passages only, without access to
search results, then reviewed and edited by me. Each question was written by reading one sampled
passage, **before** running any search for it.
1. **One question per passage**, answerable from that passage.
2. **Own words.** Distinctive phrases from the passage are not copied; questions are phrased the
   way a compliance analyst would ask. (Copying exact wording makes keyword search look better than it is.)
3. **A mix of styles**, recorded in `style`:
   - `natural`: a full question
   - `keyword`: short, like a search box
   - `acronym`: uses an abbreviation the text spells out, or the reverse
   - `scenario`: a real-life situation that the rule applies to
4. **Most questions (28 of 38) don't name the regulator** or obvious giveaway words, to test routing.
   The other 10 name RBI or SEBI.
5. **More than one correct answer is allowed:** if another paragraph clearly answers the same
   question, it's added to `answers`.
6. **Answers are checked against the passage**, never against search output.
7. Passages that answer nothing useful (commencement dates, pure cross-references) are skipped.
   3 of the 41 were skipped: C02 (repeal clause), C31 (general cyber-threat text) and
   C33 (circular introduction).

### Final set
- 38 questions: 21 RBI, 17 SEBI
- Styles: 15 natural, 8 acronym, 8 scenario, 7 keyword
- 6 questions accept two paragraphs (the answer sits in a second paragraph inside the same chunk)
- `check_gold.py` validates every line against the chunk file: 0 errors, 0 warnings

### Fields
| Field | Meaning |
|---|---|
| `id` | G01, G02, ... |
| `question` | The question |
| `answers` | List of `{doc_id, para}`; `para` is the top-level paragraph, e.g. "42" (RBI) or "21.4.4" (SEBI) |
| `issuer` | RBI or SEBI (where the answer is) |
| `style` | natural / keyword / acronym / scenario |
| `source_chunk` | The sampled chunk the question was written from |

A retrieved chunk counts as correct if it is from the right document and its paragraph equals
the expected one or is a sub-paragraph of it (e.g. 21.4.4.1 for 21.4.4).

### Metrics (eval/evaluate.py)
Hit@1, Hit@3, Hit@5, MRR, milliseconds per query, results per regulator, and router accuracy
(a wrong route removes the answer from the search, so it is counted separately).