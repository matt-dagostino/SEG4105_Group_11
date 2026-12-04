"""Routing service: FAQ grounding, lead completeness, destination selection."""

from __future__ import annotations

from typing import Iterable, Optional

from smartroute.integrations.mock_llm import classify_intent
from smartroute.models import Destination, FaqEntry, Intent, RawInquiry, RoutedInquiry


def _normalize(text: str) -> str:
    return " ".join((text or "").lower().split())


_STOPWORDS = {
    "a",
    "an",
    "the",
    "to",
    "of",
    "for",
    "and",
    "or",
    "my",
    "your",
    "you",
    "i",
    "do",
    "how",
    "can",
    "what",
    "if",
    "is",
    "on",
    "in",
    "it",
}


def _damerau(left: str, right: str) -> int:
    if left == right:
        return 0
    rows = len(left) + 1
    cols = len(right) + 1
    dp = [[0] * cols for _ in range(rows)]
    for i in range(rows):
        dp[i][0] = i
    for j in range(cols):
        dp[0][j] = j
    for i in range(1, rows):
        for j in range(1, cols):
            cost = 0 if left[i - 1] == right[j - 1] else 1
            dp[i][j] = min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + cost)
            if (
                i > 1
                and j > 1
                and left[i - 1] == right[j - 2]
                and left[i - 2] == right[j - 1]
            ):
                dp[i][j] = min(dp[i][j], dp[i - 2][j - 2] + 1)
    return dp[-1][-1]


def _tokens_close(left: str, right: str) -> bool:
    if left == right:
        return True
    if abs(len(left) - len(right)) > 2:
        return False
    limit = 1 if min(len(left), len(right)) < 5 else 2
    return _damerau(left, right) <= limit


def _content_tokens(phrase: str) -> list[str]:
    return [token for token in phrase.split() if token not in _STOPWORDS and len(token) > 2]


def _fuzzy_phrase(phrase: str, message_tokens: list[str]) -> bool:
    """Approved words appear in order, allowing a small typo in each word.

    Order matters so "password reset" does not count as "reset my password".
    """
    needed = _content_tokens(phrase)
    if len(needed) < 2:
        return False
    start = 0
    first = None
    last = None
    for token in needed:
        found = None
        for index in range(start, len(message_tokens)):
            if _tokens_close(token, message_tokens[index]):
                found = index
                break
        if found is None:
            return False
        if first is None:
            first = found
        last = found
        start = found + 1
    # Keep the words close together. "reset ... employee passwords" is not
    # the approved phrase "reset my password".
    return last is not None and first is not None and (last - first + 1) <= len(needed) + 1


def match_faq(message: str, faqs: Iterable[FaqEntry]) -> Optional[FaqEntry]:
    """
    Match approved FAQ phrases/paraphrases.

    Evidence must be a multi-word approved phrase (or an explicit longer paraphrase),
    not a shared keyword alone. Exclude patterns block near-misses such as bulk
    password-reset requests matching individual reset instructions.
    """
    normalized = _normalize(message)
    if not normalized:
        return None

    best: Optional[FaqEntry] = None
    best_len = 0

    for faq in faqs:
        excluded = False
        for rule in faq.exclude:
            needle = _normalize(rule)
            if needle and needle in normalized:
                excluded = True
                break
        if excluded:
            continue

        candidates = [faq.phrase, *list(faq.paraphrases)]
        for candidate in candidates:
            phrase = _normalize(candidate)
            # Require at least two tokens so one shared keyword is not enough evidence.
            if len(phrase.split()) < 2:
                continue
            if phrase in normalized and len(phrase) > best_len:
                best = faq
                best_len = len(phrase)
            elif best is None and _fuzzy_phrase(phrase, normalized.split()):
                best = faq
                best_len = len(phrase)

    return best


def lead_complete(inquiry: RawInquiry) -> bool:
    return (
        isinstance(inquiry.budget, int)
        and inquiry.budget > 0
        and isinstance(inquiry.company_size, int)
        and inquiry.company_size > 0
        and bool((inquiry.urgency or "").strip())
        and bool((inquiry.contact or "").strip())
    )


def choose_destination(
    intent: Intent,
    faq: Optional[FaqEntry],
    inquiry: RawInquiry,
) -> tuple[Optional[str], Optional[Destination], Optional[str]]:
    """
    Returns (faq_id, destination, answer).
    Approved FAQ match → grounded support answer, no dispatch.
    Complete sales profile → CRM. Incomplete sales → review_queue.
    Other support → helpdesk. Review intent → review_queue.
    """
    if faq is not None:
        return faq.faq_id, None, faq.answer

    if intent == "sales":
        if lead_complete(inquiry):
            return None, "crm", None
        return None, "review_queue", None

    if intent == "support":
        return None, "helpdesk", None

    return None, "review_queue", None


def route_inquiry(inquiry: RawInquiry, faqs: Iterable[FaqEntry]) -> RoutedInquiry:
    faq_list = list(faqs)
    faq = match_faq(inquiry.message, faq_list)
    # Grounded FAQ answers are support outcomes even if sales tokens appear.
    if faq is not None:
        intent: Intent = "support"
    else:
        intent = classify_intent(inquiry.message)
    faq_id, destination, answer = choose_destination(intent, faq, inquiry)
    return RoutedInquiry(
        inquiry_id=inquiry.id,
        intent=intent,
        faq_id=faq_id,
        destination=destination,
        answer=answer,
    )
