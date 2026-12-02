"""Mock CRM / helpdesk receipt adapters (Phase 2 local destination records)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from smartroute.models import Destination


@dataclass(frozen=True)
class DispatchReceipt:
    inquiry_id: str
    destination: Destination
    status: str
    acknowledged: bool


def acknowledge(inquiry_id: str, destination: Destination) -> DispatchReceipt:
    """Simulate an immediate acknowledged handoff under the 30s target."""
    return DispatchReceipt(
        inquiry_id=inquiry_id,
        destination=destination,
        status="acknowledged",
        acknowledged=True,
    )


def describe(destination: Optional[Destination]) -> str:
    if destination is None:
        return "none (FAQ resolved)"
    labels = {
        "crm": "mock CRM lead intake",
        "helpdesk": "mock helpdesk ticket intake",
        "review_queue": "internal review queue",
    }
    return labels.get(destination, destination)
