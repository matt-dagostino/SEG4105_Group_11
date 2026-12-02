"""
Multi-turn intake, qualification, routing, receipts and admin override.

Preserves Phase 2 inquiry/dispatch rows while adding case_state, turns,
lead_profile, receipts and overrides.
"""

from __future__ import annotations

import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional, Sequence

from smartroute.integrations.connectors import RemoteReceipt, dispatch_remote, fetch_remote_record
from smartroute.integrations.provider import active_provider_mode, classify_and_retrieve
from smartroute.models import Destination, FaqEntry, Intent
from smartroute.redact import contact_on_file, redact_text
from smartroute.routing import lead_complete
from smartroute.models import RawInquiry


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


REQUIRED_LEAD_FIELDS = ("budget", "company_size", "urgency", "contact")


@dataclass
class LeadFields:
    budget: Optional[int] = None
    company_size: Optional[int] = None
    urgency: Optional[str] = None
    contact: Optional[str] = None

    def merge(self, other: "LeadFields") -> "LeadFields":
        return LeadFields(
            budget=other.budget if other.budget is not None else self.budget,
            company_size=other.company_size if other.company_size is not None else self.company_size,
            urgency=other.urgency if other.urgency is not None else self.urgency,
            contact=other.contact if other.contact is not None else self.contact,
        )

    def as_raw(self, inquiry_id: str, message: str) -> RawInquiry:
        return RawInquiry(
            id=inquiry_id,
            message=message,
            budget=self.budget,
            company_size=self.company_size,
            urgency=self.urgency,
            contact=self.contact,
        )

    def missing(self) -> list[str]:
        missing: list[str] = []
        if not (isinstance(self.budget, int) and self.budget > 0):
            missing.append("budget")
        if not (isinstance(self.company_size, int) and self.company_size > 0):
            missing.append("company_size")
        if not (self.urgency or "").strip():
            missing.append("urgency")
        if not (self.contact or "").strip():
            missing.append("contact")
        return missing


def _ensure_inquiry(
    conn: sqlite3.Connection,
    inquiry_id: str,
    intent: Intent,
    faq_id: Optional[str],
) -> None:
    conn.execute(
        "INSERT INTO inquiry(inquiry_id, intent, faq_id) VALUES (?, ?, ?) "
        "ON CONFLICT(inquiry_id) DO UPDATE SET "
        "intent = excluded.intent, faq_id = excluded.faq_id",
        (inquiry_id, intent, faq_id),
    )


def _upsert_case_state(
    conn: sqlite3.Connection,
    inquiry_id: str,
    status: str,
    provider_mode: str,
) -> None:
    now = _now()
    existing = conn.execute(
        "SELECT 1 FROM case_state WHERE inquiry_id = ?",
        (inquiry_id,),
    ).fetchone()
    if existing:
        conn.execute(
            "UPDATE case_state SET status = ?, provider_mode = ?, updated_at = ? "
            "WHERE inquiry_id = ?",
            (status, provider_mode, now, inquiry_id),
        )
    else:
        conn.execute(
            "INSERT INTO case_state(inquiry_id, status, provider_mode, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (inquiry_id, status, provider_mode, now, now),
        )


def _add_turn(conn: sqlite3.Connection, inquiry_id: str, role: str, body: str) -> None:
    conn.execute(
        "INSERT INTO case_turn(inquiry_id, role, body_redacted, created_at) VALUES (?, ?, ?, ?)",
        (inquiry_id, role, redact_text(body), _now()),
    )


def _load_lead(conn: sqlite3.Connection, inquiry_id: str) -> LeadFields:
    row = conn.execute(
        "SELECT budget, company_size, urgency, contact FROM lead_profile WHERE inquiry_id = ?",
        (inquiry_id,),
    ).fetchone()
    if row is None:
        return LeadFields()
    return LeadFields(
        budget=row["budget"],
        company_size=row["company_size"],
        urgency=row["urgency"],
        contact=row["contact"],
    )


def _save_lead(conn: sqlite3.Connection, inquiry_id: str, lead: LeadFields) -> None:
    conn.execute(
        "INSERT INTO lead_profile(inquiry_id, budget, company_size, urgency, contact) "
        "VALUES (?, ?, ?, ?, ?) "
        "ON CONFLICT(inquiry_id) DO UPDATE SET "
        "budget = excluded.budget, "
        "company_size = excluded.company_size, "
        "urgency = excluded.urgency, "
        "contact = excluded.contact",
        (inquiry_id, lead.budget, lead.company_size, lead.urgency, lead.contact),
    )


def _set_dispatch(conn: sqlite3.Connection, inquiry_id: str, destination: Optional[Destination]) -> None:
    conn.execute("DELETE FROM dispatch WHERE inquiry_id = ?", (inquiry_id,))
    if destination is not None:
        conn.execute(
            "INSERT INTO dispatch(inquiry_id, destination) VALUES (?, ?)",
            (inquiry_id, destination),
        )


def _record_receipt(conn: sqlite3.Connection, receipt: RemoteReceipt) -> None:
    conn.execute(
        "INSERT INTO dispatch_receipt("
        "inquiry_id, destination, remote_id, status, attempt, detail, created_at"
        ") VALUES (?, ?, ?, ?, ?, ?, ?)",
        (
            receipt.inquiry_id,
            receipt.destination,
            receipt.remote_id,
            receipt.status,
            receipt.attempt,
            receipt.detail,
            _now(),
        ),
    )


def _handoff_payload(inquiry_id: str, intent: Intent, lead: LeadFields, message: str) -> dict[str, Any]:
    return {
        "inquiry_id": inquiry_id,
        "intent": intent,
        "message_redacted": redact_text(message),
        "budget": lead.budget,
        "company_size": lead.company_size,
        "urgency": lead.urgency,
        "contact_on_file": contact_on_file(lead.contact),
        # Contact is sent only to the CRM mock at the outbound boundary.
        "contact": lead.contact if lead.contact else None,
    }


def _prompt_for(field: str) -> str:
    prompts = {
        "budget": "What is your approximate budget (positive integer)?",
        "company_size": "What is your company size (number of employees)?",
        "urgency": "How urgent is this (for example: this week, this quarter)?",
        "contact": "What email should sales use to reach you?",
    }
    return prompts[field]


def parse_lead_updates(
    message: str,
    budget: Optional[int] = None,
    company_size: Optional[int] = None,
    urgency: Optional[str] = None,
    contact: Optional[str] = None,
) -> LeadFields:
    """Accept structured UI fields; also scrape simple patterns from free text."""
    text = message or ""
    parsed = LeadFields(
        budget=budget,
        company_size=company_size,
        urgency=urgency.strip() if isinstance(urgency, str) and urgency.strip() else None,
        contact=contact.strip() if isinstance(contact, str) and contact.strip() else None,
    )

    if parsed.budget is None:
        match = re_search_int(r"budget\s*[:=]?\s*(\d+)", text) or re_search_int(
            r"\$\s*(\d+)", text
        )
        if match is not None:
            parsed.budget = match
    if parsed.company_size is None:
        match = re_search_int(r"company(?:\s*size)?\s*[:=]?\s*(\d+)", text) or re_search_int(
            r"(\d+)\s*employees", text
        )
        if match is not None:
            parsed.company_size = match
    if parsed.urgency is None:
        import re

        urg = re.search(
            r"urgency\s*[:=]?\s*([A-Za-z0-9 _-]+)",
            text,
            flags=re.IGNORECASE,
        )
        if urg:
            parsed.urgency = urg.group(1).strip()
    if parsed.contact is None:
        import re

        email = re.search(
            r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
            text,
        )
        if email:
            parsed.contact = email.group(0)
    return parsed


def re_search_int(pattern: str, text: str) -> Optional[int]:
    import re

    match = re.search(pattern, text, flags=re.IGNORECASE)
    if not match:
        return None
    value = int(match.group(1))
    return value if value > 0 else None


@dataclass
class TurnResult:
    case_id: str
    intent: Intent
    status: str
    reply: str
    faq_id: Optional[str] = None
    source: Optional[str] = None
    destination: Optional[Destination] = None
    missing_fields: Optional[list[str]] = None
    receipt: Optional[dict[str, Any]] = None
    provider_mode: str = "mock"


def submit_turn(
    conn: sqlite3.Connection,
    faqs: Sequence[FaqEntry],
    message: str,
    *,
    case_id: Optional[str] = None,
    budget: Optional[int] = None,
    company_size: Optional[int] = None,
    urgency: Optional[str] = None,
    contact: Optional[str] = None,
    simulate_lost_ack: bool = False,
) -> TurnResult:
    if not (message or "").strip() and all(
        v is None for v in (budget, company_size, urgency, contact)
    ):
        raise ValueError("message or lead fields required")

    inquiry_id = (case_id or "").strip() or f"C-{uuid.uuid4().hex[:10]}"
    text = (message or "").strip() or "(updated qualification fields)"
    provider_mode = active_provider_mode()

    existing = conn.execute(
        "SELECT intent, faq_id FROM inquiry WHERE inquiry_id = ?",
        (inquiry_id,),
    ).fetchone()
    lead = _load_lead(conn, inquiry_id).merge(
        parse_lead_updates(text, budget, company_size, urgency, contact)
    )

    classification = classify_and_retrieve(text, faqs)
    # Continue qualification if case already sales/qualifying and not FAQ grounded this turn.
    if existing and existing["intent"] == "sales" and classification.faq is None:
        intent: Intent = "sales"
        faq = None
    elif classification.faq is not None:
        intent = "support"
        faq = classification.faq
    else:
        intent = classification.intent
        faq = None

    provider_mode = classification.provider_mode
    _ensure_inquiry(conn, inquiry_id, intent, faq.faq_id if faq else None)
    _add_turn(conn, inquiry_id, "customer", text)
    _save_lead(conn, inquiry_id, lead)

    # Grounded FAQ answer
    if faq is not None:
        _set_dispatch(conn, inquiry_id, None)
        reply = faq.answer
        _add_turn(conn, inquiry_id, "assistant", reply)
        _upsert_case_state(conn, inquiry_id, "answered", provider_mode)
        conn.commit()
        return TurnResult(
            case_id=inquiry_id,
            intent="support",
            status="answered",
            reply=reply,
            faq_id=faq.faq_id,
            source=faq.faq_id,
            destination=None,
            provider_mode=provider_mode,
        )

    # Sales qualification across turns
    if intent == "sales":
        missing = lead.missing()
        if missing:
            _set_dispatch(conn, inquiry_id, None)
            reply = (
                "Thanks — I can connect you with sales once qualification is complete. "
                + _prompt_for(missing[0])
            )
            _add_turn(conn, inquiry_id, "assistant", reply)
            _upsert_case_state(conn, inquiry_id, "qualifying", provider_mode)
            conn.commit()
            return TurnResult(
                case_id=inquiry_id,
                intent="sales",
                status="qualifying",
                reply=reply,
                missing_fields=missing,
                provider_mode=provider_mode,
            )

        assert lead_complete(lead.as_raw(inquiry_id, text))
        destination: Destination = "crm"
        receipt = _dispatch_with_retry(
            conn,
            inquiry_id,
            destination,
            _handoff_payload(inquiry_id, intent, lead, text),
            simulate_lost_ack=simulate_lost_ack,
        )
        _ensure_inquiry(conn, inquiry_id, "sales", None)
        _set_dispatch(conn, inquiry_id, destination)
        reply = (
            f"Qualified lead routed to CRM. Status: {receipt.status}. "
            f"Reference: {receipt.remote_id or 'pending'}."
        )
        _add_turn(conn, inquiry_id, "assistant", reply)
        _upsert_case_state(conn, inquiry_id, "routed", provider_mode)
        conn.commit()
        return TurnResult(
            case_id=inquiry_id,
            intent="sales",
            status="routed",
            reply=reply,
            destination=destination,
            receipt=_receipt_dict(receipt),
            provider_mode=provider_mode,
        )

    # Support without FAQ → helpdesk
    if intent == "support":
        destination = "helpdesk"
        receipt = _dispatch_with_retry(
            conn,
            inquiry_id,
            destination,
            _handoff_payload(inquiry_id, intent, lead, text),
            simulate_lost_ack=simulate_lost_ack,
        )
        _set_dispatch(conn, inquiry_id, destination)
        reply = (
            "I could not ground an answer in approved FAQ material, so this was "
            f"escalated to the helpdesk. Status: {receipt.status}. "
            f"Reference: {receipt.remote_id or 'pending'}."
        )
        _add_turn(conn, inquiry_id, "assistant", reply)
        _upsert_case_state(conn, inquiry_id, "routed", provider_mode)
        conn.commit()
        return TurnResult(
            case_id=inquiry_id,
            intent="support",
            status="routed",
            reply=reply,
            destination=destination,
            receipt=_receipt_dict(receipt),
            provider_mode=provider_mode,
        )

    # Ambiguous → human review
    destination = "review_queue"
    receipt = _dispatch_with_retry(
        conn,
        inquiry_id,
        destination,
        _handoff_payload(inquiry_id, intent, lead, text),
        simulate_lost_ack=False,
    )
    _set_dispatch(conn, inquiry_id, destination)
    reply = (
        "Your message looks ambiguous, so a human reviewer will take it from here. "
        f"Case status: review. Reference: {receipt.remote_id or inquiry_id}."
    )
    _add_turn(conn, inquiry_id, "assistant", reply)
    _upsert_case_state(conn, inquiry_id, "review", provider_mode)
    conn.commit()
    return TurnResult(
        case_id=inquiry_id,
        intent="review",
        status="review",
        reply=reply,
        destination=destination,
        receipt=_receipt_dict(receipt),
        provider_mode=provider_mode,
    )


def _receipt_dict(receipt: RemoteReceipt) -> dict[str, Any]:
    return {
        "inquiry_id": receipt.inquiry_id,
        "destination": receipt.destination,
        "status": receipt.status,
        "acknowledged": receipt.acknowledged,
        "remote_id": receipt.remote_id,
        "attempt": receipt.attempt,
        "detail": receipt.detail,
    }


def _dispatch_with_retry(
    conn: sqlite3.Connection,
    inquiry_id: str,
    destination: Destination,
    payload: dict[str, Any],
    *,
    simulate_lost_ack: bool,
) -> RemoteReceipt:
    first = dispatch_remote(
        inquiry_id,
        destination,
        payload,
        attempt=1,
        simulate_lost_ack=simulate_lost_ack,
    )
    _record_receipt(conn, first)
    if first.acknowledged:
        return first
    second = dispatch_remote(
        inquiry_id,
        destination,
        payload,
        attempt=2,
        simulate_lost_ack=False,
    )
    _record_receipt(conn, second)
    return second


def get_case_detail(conn: sqlite3.Connection, inquiry_id: str) -> Optional[dict[str, Any]]:
    row = conn.execute(
        """
        SELECT
            i.inquiry_id,
            i.intent,
            i.faq_id,
            f.answer,
            d.destination,
            cs.status,
            cs.provider_mode,
            cs.created_at,
            cs.updated_at,
            lp.budget,
            lp.company_size,
            lp.urgency,
            lp.contact
        FROM inquiry AS i
        LEFT JOIN faq AS f ON f.faq_id = i.faq_id
        LEFT JOIN dispatch AS d ON d.inquiry_id = i.inquiry_id
        LEFT JOIN case_state AS cs ON cs.inquiry_id = i.inquiry_id
        LEFT JOIN lead_profile AS lp ON lp.inquiry_id = i.inquiry_id
        WHERE i.inquiry_id = ?
        """,
        (inquiry_id,),
    ).fetchone()
    if row is None:
        return None

    turns = conn.execute(
        "SELECT turn_id, role, body_redacted, created_at FROM case_turn "
        "WHERE inquiry_id = ? ORDER BY turn_id",
        (inquiry_id,),
    ).fetchall()
    receipts = conn.execute(
        "SELECT receipt_id, destination, remote_id, status, attempt, detail, created_at "
        "FROM dispatch_receipt WHERE inquiry_id = ? ORDER BY receipt_id",
        (inquiry_id,),
    ).fetchall()
    overrides = conn.execute(
        "SELECT override_id, actor, previous_destination, new_destination, reason, created_at "
        "FROM route_override WHERE inquiry_id = ? ORDER BY override_id",
        (inquiry_id,),
    ).fetchall()

    return {
        "case_id": row["inquiry_id"],
        "intent": row["intent"],
        "faq_id": row["faq_id"],
        "answer": row["answer"],
        "source": row["faq_id"],
        "destination": row["destination"],
        "status": row["status"] or "open",
        "provider_mode": row["provider_mode"] or active_provider_mode(),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "qualification": {
            "budget": row["budget"],
            "company_size": row["company_size"],
            "urgency": row["urgency"],
            "contact_on_file": contact_on_file(row["contact"]),
            "missing_fields": LeadFields(
                budget=row["budget"],
                company_size=row["company_size"],
                urgency=row["urgency"],
                contact=row["contact"],
            ).missing(),
        },
        "history": [dict(turn) for turn in turns],
        "receipts": [dict(item) for item in receipts],
        "overrides": [dict(item) for item in overrides],
    }


def list_cases(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        """
        SELECT
            i.inquiry_id AS case_id,
            i.intent,
            i.faq_id,
            d.destination,
            cs.status,
            cs.provider_mode,
            cs.updated_at
        FROM inquiry AS i
        LEFT JOIN dispatch AS d ON d.inquiry_id = i.inquiry_id
        LEFT JOIN case_state AS cs ON cs.inquiry_id = i.inquiry_id
        ORDER BY COALESCE(cs.updated_at, i.inquiry_id) DESC
        """
    ).fetchall()
    return [dict(row) for row in rows]


def override_route(
    conn: sqlite3.Connection,
    inquiry_id: str,
    *,
    actor: str,
    new_destination: Destination,
    reason: str,
) -> dict[str, Any]:
    detail = get_case_detail(conn, inquiry_id)
    if detail is None:
        raise KeyError(inquiry_id)
    previous = detail.get("destination")
    lead = _load_lead(conn, inquiry_id)
    intent = detail["intent"]
    message = "admin override"
    if detail["history"]:
        message = detail["history"][-1]["body_redacted"]

    receipt = _dispatch_with_retry(
        conn,
        inquiry_id,
        new_destination,
        _handoff_payload(inquiry_id, intent, lead, message),
        simulate_lost_ack=False,
    )
    _set_dispatch(conn, inquiry_id, new_destination)
    conn.execute(
        "INSERT INTO route_override("
        "inquiry_id, actor, previous_destination, new_destination, reason, created_at"
        ") VALUES (?, ?, ?, ?, ?, ?)",
        (inquiry_id, actor, previous, new_destination, reason, _now()),
    )
    status = "taken_over" if new_destination == "review_queue" else "routed"
    _upsert_case_state(conn, inquiry_id, status, detail.get("provider_mode") or "mock")
    _add_turn(
        conn,
        inquiry_id,
        "admin",
        f"Override by {actor}: {previous or 'none'} → {new_destination}. Reason: {reason}",
    )
    conn.commit()
    return {
        "case_id": inquiry_id,
        "previous_destination": previous,
        "new_destination": new_destination,
        "actor": actor,
        "reason": reason,
        "receipt": _receipt_dict(receipt),
        "remote": fetch_remote_record(new_destination, inquiry_id),
    }
