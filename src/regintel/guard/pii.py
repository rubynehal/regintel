"""Find and mask personal data (PII) in text (Day 9 guardrail).

Types: EMAIL, PHONE (Indian formats incl. +91 / 0 prefixes), CARD (13-19 digits passing the Luhn
check), AADHAAR (12 digits written 4-4-4), PAN (ABCDE1234F).
E-mail addresses of regulators and market institutions (RBI, SEBI, *.gov.in, *.nic.in, stock exchanges,
depositories, AMFI, NPCI) are kept: they are public, and answers sometimes need them (e.g. where to
e-mail a fraud return). Public office phone numbers inside regulation text are handled by context:
the answer guard does not mask a number that appears in the cited regulation itself.

    redact("Call me on +916655914762")  ->  ("Call me on [PHONE]", {"PHONE": 1})
"""
import re
from collections import Counter

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@(?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,}\b")
NUMBER_RE = re.compile(r"(?<![\w+])\+?\d[\d \-]{8,22}\d(?![\w])")
PAN_RE = re.compile(r"\b[A-Z]{5}\d{4}[A-Z]\b")
AADHAAR_RE = re.compile(r"^\d{4}[ -]\d{4}[ -]\d{4}$")
ALLOWED_EMAIL_DOMAINS = ("rbi.org.in", "sebi.gov.in", ".gov.in", ".nic.in", "nse.co.in", "bseindia.com",
                         "nsdl.co.in", "cdslindia.com", "mcxindia.com", "amfiindia.com", "npci.org.in")


def luhn_ok(digits):
    total, odd = 0, True
    for d in reversed(digits):
        n = int(d)
        if not odd:
            n = n * 2 - 9 if n > 4 else n * 2
        total += n
        odd = not odd
    return total % 10 == 0


def number_type(s):
    digits = re.sub(r"\D", "", s)
    n = len(digits)
    if digits.startswith("0000"):
        return None               # zero-padded reference numbers (e.g. 0000060035), not phones
    if re.fullmatch(r"(19|20)\d{2}[-/]\d{2}[-/](19|20)\d{2}", s.strip()):
        return None               # year ranges written like 2007-08-2015
    if 13 <= n <= 19 and luhn_ok(digits):
        return "CARD"
    if n == 12 and AADHAAR_RE.match(s.strip()) and not s.startswith("+"):
        return "AADHAAR"
    if n == 10:
        return "PHONE"            # mobile (98765 43210) or landline with STD code but no 0 (11 2401 0033)
    if n == 11 and digits[0] == "0":
        return "PHONE"            # 0 + 10 digits
    if n == 12 and digits.startswith("91"):
        return "PHONE"            # +91 / 91 + 10 digits
    return None


def find_pii(text):
    """Return a list of (type, start, end, value), sorted by position."""
    text = str(text)
    found = []
    for m in EMAIL_RE.finditer(text):
        domain = m.group(0).split("@")[1].lower()
        if not any(domain == d.lstrip(".") or domain.endswith(d) for d in ALLOWED_EMAIL_DOMAINS):
            found.append(("EMAIL", m.start(), m.end(), m.group(0)))
    for m in PAN_RE.finditer(text):
        found.append(("PAN", m.start(), m.end(), m.group(0)))
    for m in NUMBER_RE.finditer(text):
        kind = number_type(m.group(0))
        if kind:
            found.append((kind, m.start(), m.end(), m.group(0)))
    return sorted(found, key=lambda f: f[1])


def redact(text):
    """Replace each PII span with [TYPE]; return (masked text, counts per type)."""
    text = str(text)
    hits = find_pii(text)
    out, last = [], 0
    for kind, start, end, _ in hits:
        if start < last:                    # overlapping match: keep the first one
            continue
        out.append(text[last:start] + f"[{kind}]")
        last = end
    out.append(text[last:])
    return "".join(out), dict(Counter(h[0] for h in hits))
