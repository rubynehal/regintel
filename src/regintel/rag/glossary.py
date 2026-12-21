"""Acronym glossary for query expansion (Day 5).

expand_query() adds the full form when a query uses an acronym, and the acronym when a
query uses the full form, so BM25 can match either spelling in the regulations.

The list was written from the regulations' own abbreviations BEFORE the gold set was
evaluated. Do not add entries to fix individual gold misses: that would leak the test set.
"""
import re

GLOSSARY = {
    "fmr": "fraud monitoring return",
    "ovd": "officially valid document",
    "v-cip": "video based customer identification process",
    "ckycr": "central kyc records registry",
    "kfs": "key fact statement",
    "lsp": "lending service provider",
    "dla": "digital lending app",
    "ews": "early warning signals",
    "crilc": "central repository of information on large credits",
    "str": "suspicious transaction report",
    "ctr": "cash transaction report",
    "pmla": "prevention of money laundering act",
    "odr": "online dispute resolution",
    "amc": "asset management company",
    "kra": "kyc registration agency",
    "nfo": "new fund offer",
    "sif": "specialized investment fund",
    "dp": "depository participant",
    "bo": "beneficial owner",
}

_ABBR_RE = {
    abbr: re.compile(rf"(?<![a-z0-9]){re.escape(abbr)}s?(?![a-z0-9])")
    for abbr in GLOSSARY
}


def expand_query(query: str) -> str:
    """Return the query with matching acronyms / full forms appended (both directions)."""
    low = query.lower()
    extra = []
    for abbr, full in GLOSSARY.items():
        if _ABBR_RE[abbr].search(low):
            if full not in low:
                extra.append(full)
        elif full in low:
            extra.append(abbr)
    return f"{query} {' '.join(extra)}" if extra else query