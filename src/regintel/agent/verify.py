"""Check an agent's final answer against what its tools actually returned.

A citation is only valid if the id appeared in a tool result during this run.
"""
import re

CITE_RE = re.compile(r"\[([^\[\]]+)\]")
CHUNK_ID_RE = re.compile(r"\b[a-z][a-z_]*:\d{5}\b")
DATA_ID_RE = re.compile(r"\bdata:[A-Za-z0-9_.\-:]+")
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9])")


def ids_in_tool_outputs(tool_outputs):
    seen = set()
    for text in tool_outputs:
        seen |= set(CHUNK_ID_RE.findall(text))
        seen |= set(DATA_ID_RE.findall(text))
    return seen


def cited_ids(answer):
    ids = []
    for group in CITE_RE.findall(answer):
        for part in re.split(r"[,;\s]+", group):
            if CHUNK_ID_RE.fullmatch(part) or DATA_ID_RE.fullmatch(part):
                ids.append(part)
    return ids


def verify_answer(answer, tool_outputs):
    seen = ids_in_tool_outputs(tool_outputs)
    cited = cited_ids(answer)
    unknown = sorted({c for c in cited if c not in seen})
    sentences = [s for s in SENTENCE_RE.split(answer.strip()) if s.strip()]
    uncited = [s for s in sentences if not cited_ids(s)]
    return {
        "cited": sorted(set(cited)),
        "unknown_citations": unknown,          # cited but never returned by a tool
        "uncited_sentences": len(uncited),
        "sentences": len(sentences),
        "grounded": bool(cited) and not unknown,
    }
