"""Jasmora gateway scanner: a Python copy of the extension's main detectors
(extension/src/detectors). Same category names (contract C2), same checks:
Verhoeff for Aadhaar, Luhn for cards, context words for weak patterns.

scan(text) -> Result(categories, matches, score). Never logs or stores the text.

Not copied (on purpose, to keep the gateway fast and safe on JSON traffic):
high-entropy guessing, source-code detection, base64/encoded tricks, split keys.
The extension keeps those for typed text.
"""
import re
from dataclasses import dataclass, field

# ---------- checksums ----------

_D = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 2, 3, 4, 0, 6, 7, 8, 9, 5],
      [2, 3, 4, 0, 1, 7, 8, 9, 5, 6], [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
      [4, 0, 1, 2, 3, 9, 5, 6, 7, 8], [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
      [6, 5, 9, 8, 7, 1, 0, 4, 3, 2], [7, 6, 5, 9, 8, 2, 1, 0, 4, 3],
      [8, 7, 6, 5, 9, 3, 2, 1, 0, 4], [9, 8, 7, 6, 5, 4, 3, 2, 1, 0]]
_P = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 5, 7, 6, 2, 8, 3, 0, 9, 4],
      [5, 8, 0, 3, 7, 9, 6, 1, 4, 2], [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
      [9, 4, 5, 3, 1, 2, 6, 8, 7, 0], [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
      [2, 7, 9, 3, 8, 0, 6, 4, 1, 5], [7, 0, 4, 6, 9, 1, 3, 2, 5, 8]]
_INV = [0, 4, 3, 2, 1, 5, 6, 7, 8, 9]


def verhoeff(digits: str) -> bool:
    if not digits.isdigit():
        return False
    c = 0
    for i, ch in enumerate(reversed(digits)):
        c = _D[c][_P[i % 8][int(ch)]]
    return c == 0


def verhoeff_check_digit(digits: str) -> int:
    """Only for building FAKE test numbers."""
    c = 0
    for i, ch in enumerate(reversed(digits)):
        c = _D[c][_P[(i + 1) % 8][int(ch)]]
    return _INV[c]


def luhn(digits: str) -> bool:
    if not digits.isdigit():
        return False
    total, double = 0, False
    for ch in reversed(digits):
        n = int(ch)
        if double:
            n *= 2
            if n > 9:
                n -= 9
        total += n
        double = not double
    return total % 10 == 0


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


# ---------- patterns (same as pii.ts / secrets.ts; separators allowed in numbers) ----------

RE = {
    "AADHAAR": re.compile(r"(?<!\d)[2-9]\d{3}[ -]?\d{4}[ -]?\d{4}(?!\d)"),
    "PAN": re.compile(r"(?<![A-Za-z0-9])[A-Za-z]{5}[ -]?\d{4}[ -]?[A-Za-z](?![A-Za-z0-9])"),
    "CREDIT_CARD": re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)"),
    "EMAIL": re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]{1,63}"
                        r"(?:\.[A-Za-z0-9-]{1,63}){0,8}\.[A-Za-z]{2,24}(?![A-Za-z])"),
    "PHONE_IN": re.compile(r"(?<![\d+])(?:\+91[ -]?|91[ -]?|0)?[6-9]\d{4}[ -]?\d{5}(?!\d)"),
    "IFSC": re.compile(r"(?<![A-Za-z0-9])[A-Za-z]{4}0[A-Za-z0-9]{6}(?![A-Za-z0-9])"),
    "PASSPORT_IN": re.compile(r"(?<![A-Za-z0-9])[A-Z]\d{7}(?![A-Za-z0-9])"),
    "BANK_ACCOUNT": re.compile(r"(?<!\d)\d{9,18}(?!\d)"),
    "AWS_KEY": re.compile(r"(?<![A-Z0-9])(?:AKIA|ASIA)[A-Z0-9]{16}(?![A-Z0-9])"),
    "GOOGLE_API_KEY": re.compile(r"(?<![A-Za-z0-9_-])AIza[0-9A-Za-z_-]{35}(?![A-Za-z0-9_-])"),
    "OPENAI_KEY": re.compile(r"(?<![A-Za-z0-9_-])sk-(?:proj-)?[A-Za-z0-9_-]{20,}"),
    "GITHUB_TOKEN": re.compile(r"(?<![A-Za-z0-9_])(?:gh[pousr]_[A-Za-z0-9]{36}|"
                               r"github_pat_[A-Za-z0-9_]{22,})(?![A-Za-z0-9_])"),
    "JWT": re.compile(r"(?<![A-Za-z0-9_-])eyJ[A-Za-z0-9_-]{5,}\.\s*[A-Za-z0-9_-]{5,}\.\s*[A-Za-z0-9_-]{5,}"),
    "PRIVATE_KEY": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?"
                              r"(?:-----END [A-Z ]*PRIVATE KEY-----|$)"),
    "CONFIDENTIAL_MARKER": re.compile(r"\b(?:strictly\s+)?(?:confidential|internal only|"
                                      r"do not distribute|proprietary)\b", re.I),
}

ACCOUNT_WORDS = re.compile(r"\b(account|a/c|acc\.?\s*no)", re.I)
PASSPORT_WORDS = re.compile(r"passport", re.I)
PAN_WORDS = re.compile(r"\bpan\b|permanent account|tax\s*id", re.I)
IFSC_WORDS = re.compile(r"\bifsc\b", re.I)
PHONE_WORDS = re.compile(r"\b(call|phone|mobile|mob|cell|contact|whats\s?app|ph|tel|"
                         r"telephone|sms|dial|reach)\b", re.I)
NEGATION_BEFORE = re.compile(r"\b(?:not|isn'?t|no\s+longer|nothing|non)[\s-]+(?:\w+\s+)?$", re.I)

WEIGHTS = {"AWS_KEY": 0.9, "GOOGLE_API_KEY": 0.9, "OPENAI_KEY": 0.9, "GITHUB_TOKEN": 0.9,
           "JWT": 0.9, "PRIVATE_KEY": 0.9, "HIGH_ENTROPY_SECRET": 0.5,
           "AADHAAR": 0.7, "PAN": 0.7, "CREDIT_CARD": 0.7, "BANK_ACCOUNT": 0.7, "PASSPORT_IN": 0.7,
           "SOURCE_CODE": 0.5, "CONFIDENTIAL_MARKER": 0.5,
           "PHONE_IN": 0.3, "EMAIL": 0.3, "IFSC": 0.3}
RANK = {"high": 3, "medium": 2, "low": 1}


@dataclass
class Match:
    category: str
    start: int
    end: int
    confidence: str


@dataclass
class Result:
    categories: list = field(default_factory=list)
    matches: list = field(default_factory=list)
    score: float = 0.0


def _near(text, s, e, words, window=30):
    return bool(words.search(text[max(0, s - window): e + window]))


def _judge(cat: str, value: str, s: int, e: int, text: str):
    """Returns a confidence, or None to drop the match (same rules as the extension)."""
    if cat == "AADHAAR":
        d = _digits(value)
        return "high" if len(d) == 12 and verhoeff(d) else None
    if cat == "PAN":
        if not re.search(r"[a-z]", value):
            return "high"
        return "medium" if _near(text, s, e, PAN_WORDS) else None
    if cat == "CREDIT_CARD":
        d = _digits(value)
        return "high" if 13 <= len(d) <= 19 and luhn(d) else None
    if cat == "PHONE_IN":
        if re.match(r"^(\+91|91|0)", value):
            return "high"
        plain = value.replace(" ", "").replace("-", "")
        if value == plain or re.fullmatch(r"\d{5} \d{5}", value):
            return "medium"
        return "medium" if _near(text, s, e, PHONE_WORDS) else None
    if cat == "IFSC":
        if not re.search(r"[a-z]", value):
            return "high"
        return "medium" if _near(text, s, e, IFSC_WORDS) else None
    if cat == "PASSPORT_IN":
        return "high" if _near(text, s, e, PASSPORT_WORDS) else "low"
    if cat == "BANK_ACCOUNT":
        return "medium" if _near(text, s, e, ACCOUNT_WORDS) else None
    if cat == "CONFIDENTIAL_MARKER":
        if NEGATION_BEFORE.search(text[max(0, s - 25):s]) or text[e:e + 1] == "?":
            return None
        return "medium"
    return "high"   # the secret patterns are exact formats


def score(categories) -> float:
    safe = 1.0
    for c in categories:
        safe *= 1 - WEIGHTS.get(c, 0)
    return round(1 - safe, 2)


def scan(text: str) -> Result:
    found = []
    for cat, rx in RE.items():
        for m in rx.finditer(text):
            conf = _judge(cat, m.group(0), m.start(), m.end(), text)
            if conf and conf != "low":
                found.append(Match(cat, m.start(), m.end(), conf))
    # overlapping matches: keep the most confident, then most dangerous, then longest
    found.sort(key=lambda m: (-RANK[m.confidence], -WEIGHTS.get(m.category, 0),
                              -(m.end - m.start), m.start))
    kept = []
    for m in found:
        if not any(m.start < k.end and k.start < m.end for k in kept):
            kept.append(m)
    kept.sort(key=lambda m: m.start)
    cats = sorted({m.category for m in kept})
    return Result(cats, kept, score(cats))


def redact_text(text: str, result: Result, categories_to_hide) -> str:
    """Replaces each hidden value with a placeholder like [PAN_1] (same style as the extension)."""
    counters, out, pos = {}, [], 0
    for m in result.matches:
        if m.category not in categories_to_hide:
            continue
        counters[m.category] = counters.get(m.category, 0) + 1
        out.append(text[pos:m.start])
        out.append(f"[{m.category}_{counters[m.category]}]")
        pos = m.end
    out.append(text[pos:])
    return "".join(out)
