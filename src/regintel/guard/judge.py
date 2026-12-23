"""LLM judge: is each answer sentence supported by the sources it cites? (Day 9)

Catches what code checks cannot: changes of meaning, such as "may" becoming "must", a dropped
condition, or a rule applied to someone it doesn't cover. Uses a separate model from the one that
wrote the answer (LLM_JUDGE_MODEL, default openai/gpt-oss-20b), so the writer doesn't grade itself.
"""
import json
import os
import re

from regintel.rag.answer import parse_json

JUDGE_MODEL = os.getenv("LLM_JUDGE_MODEL", "openai/gpt-oss-20b")
VERDICTS = ("supported", "overstated", "unsupported")
SENT_CITE_RE = re.compile(r"(.+?)((?:\s*\[[^\[\]]+\])+)(?=\s|$)", re.S)
ID_RE = re.compile(r"\[([^\[\]]+)\]")

JUDGE_PROMPT = """You check whether each sentence of an answer is supported by the sources it cites.
Sources are regulation passages or bank records. For each numbered sentence give one verdict:
- "supported": the cited sources say this (paraphrase is fine).
- "overstated": the sources say something weaker or narrower. Examples: "may" became "must" or
  "is to be"; a condition, exception or "only" was dropped or added; a rule is applied to a person or
  entity it does not cover; two separate provisions are merged into one.
- "unsupported": the cited sources do not say this, or say the opposite.
Judge ONLY against the cited sources, never your own knowledge. Be strict about obligation words
(may / shall / must / should / not), conditions, and who a rule applies to.
Reply with JSON only:
{"verdicts": [{"sentence": 1, "verdict": "supported", "reason": "short reason"}]}"""


def split_cited_sentences(answer):
    """'Text one. [S1] Text two. [S2][S3]' -> [("Text one.", ["S1"]), ("Text two.", ["S2", "S3"])]"""
    out = []
    for m in SENT_CITE_RE.finditer(answer.strip()):
        text = m.group(1).strip()
        if text.startswith("Rule-check facts:"):
            text = text[len("Rule-check facts:"):].strip()
        if text:
            out.append((text, ID_RE.findall(m.group(2))))
    return out


def judge_sentences(question, sentences, source_texts, llm):
    """sentences: [(text, [ids])]; source_texts: {id: text}. Returns a list of verdict dicts."""
    ids = sorted({i for _, cited in sentences for i in cited if i in source_texts})
    if not sentences or not ids:
        return []
    label = {i: chr(65 + n) if n < 26 else f"Z{n}" for n, i in enumerate(ids)}
    src = "\n\n---\n\n".join(f"[{label[i]}] {source_texts[i]}" for i in ids)
    lines = "\n".join(f"{n}. {t}  (cites: {', '.join(label[i] for i in c if i in label) or 'none'})"
                      for n, (t, c) in enumerate(sentences, 1))
    messages = [{"role": "system", "content": JUDGE_PROMPT},
                {"role": "user", "content": f"Sources:\n\n{src}\n\n---\n\nQuestion: {question}\n\n"
                                            f"Answer sentences:\n{lines}"}]
    data = parse_json(llm.chat(messages))
    out = []
    for n, (text, _) in enumerate(sentences, 1):
        v = next((x for x in data.get("verdicts", []) if str(x.get("sentence")) == str(n)), {})
        verdict = v.get("verdict") if v.get("verdict") in VERDICTS else "unsupported"
        out.append({"sentence": n, "text": text, "verdict": verdict, "reason": v.get("reason", "")})
    return out


def make_judge_llm():
    from regintel.llm.client import LLM
    return LLM(model=JUDGE_MODEL)
