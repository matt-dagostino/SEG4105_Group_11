"""Deterministic intent adapter at the LLM boundary (no API keys required)."""

from __future__ import annotations

import re

from smartroute.models import Intent

SALES_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\bdemo\b",
        r"\bpricing\b",
        r"\bquote\b",
        r"\bbuy\b",
        r"\bpurchas(?:e|ing)\b",
        r"\bsales\b",
        r"book a demo",
    )
]

SUPPORT_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in (
        r"\brefund\b",
        r"\bsupport\b",
        r"\bpassword\b",
        r"\blogin\b",
        r"\bsso\b",
        r"\breset\b",
        r"\bhelp\b",
        r"\bticket\b",
        r"\berror\b",
        r"\bfailing\b",
    )
]


def _has_match(message: str, patterns: list[re.Pattern[str]]) -> bool:
    return any(pattern.search(message) for pattern in patterns)


def classify_intent(message: str) -> Intent:
    """
    Mock classifier: token overlap decides support, sales, or review.
    Conflicting or absent signals map to review (Phase 2 transform rules).
    """
    text = (message or "").strip()
    sales = _has_match(text, SALES_PATTERNS)
    support = _has_match(text, SUPPORT_PATTERNS)

    if sales and support:
        return "review"
    if sales:
        return "sales"
    if support:
        return "support"
    return "review"
