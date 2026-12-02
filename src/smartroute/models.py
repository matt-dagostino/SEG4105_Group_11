"""Typed records for the Phase 2 routing slice and FAQ retrieval."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Optional, Sequence

Intent = Literal["support", "sales", "review"]
Destination = Literal["crm", "helpdesk", "review_queue"]


@dataclass(frozen=True)
class FaqEntry:
    faq_id: str
    phrase: str
    answer: str
    title: str = ""
    paraphrases: Sequence[str] = field(default_factory=tuple)
    exclude: Sequence[str] = field(default_factory=tuple)


@dataclass(frozen=True)
class RawInquiry:
    """Transient extract record. Contact/PII is not persisted."""

    id: str
    message: str
    budget: Optional[int] = None
    company_size: Optional[int] = None
    urgency: Optional[str] = None
    contact: Optional[str] = None


@dataclass(frozen=True)
class RoutedInquiry:
    inquiry_id: str
    intent: Intent
    faq_id: Optional[str]
    destination: Optional[Destination]
    answer: Optional[str] = None


@dataclass(frozen=True)
class CaseView:
    inquiry_id: str
    intent: Intent
    faq_id: Optional[str]
    answer: Optional[str]
    destination: Optional[Destination]
