"""Routing service: FAQ grounding, lead completeness, destination selection."""

from __future__ import annotations

from typing import Iterable, Optional

from smartroute.integrations.mock_llm import classify_intent
from smartroute.models import Destination, FaqEntry, Intent, RawInquiry, RoutedInquiry


def _normalize(text: str) -> str:
    return " ".join((text or "").lower().split())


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
