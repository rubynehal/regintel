"""Apply the PII guard where text enters and leaves the system (Day 9).

  * guard_input: mask personal data in the user's question before it reaches retrieval or the LLM.
  * guard_answer: mask personal data in the final answer, EXCEPT values that appear in a cited
    public source (a regulation): e.g. an RBI office phone number the answer correctly quotes.
    The decision depends on where the value came from, not only on what it looks like.
"""
from collections import Counter

from regintel.guard.pii import find_pii, redact


def guard_input(text):
    return redact(text)


def guard_answer(answer, public_texts=()):
    public = " ".join(public_texts)
    out, last, masked = [], 0, Counter()
    for kind, start, end, value in find_pii(answer):
        if start < last or value in public:
            continue                                  # overlapping, or quoted from a public source
        out.append(answer[last:start] + f"[{kind}]")
        last = end
        masked[kind] += 1
    out.append(answer[last:])
    return "".join(out), dict(masked)
