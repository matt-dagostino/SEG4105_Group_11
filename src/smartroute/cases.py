"""
Multi-turn intake, qualification, routing, receipts and admin override.

Preserves Phase 2 inquiry/dispatch rows while adding case_state, turns,
lead_profile, receipts and overrides.
"""

from __future__ import annotations

import sqlite3
import time
import uuid
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from typing import Any, Optional, Sequence

from smartroute.integrations.connectors import RemoteReceipt, dispatch_remote, fetch_remote_record
from smartroute.integrations.provider import (
    active_provider_mode,
    classify_and_retrieve,
    extract_lead_fields,
    polish_customer_reply,
)
from smartroute.models import Destination, FaqEntry, Intent
from smartroute.redact import contact_on_file, redact_text
from smartroute.routing import lead_complete
from smartroute.models import RawInquiry


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


REQUIRED_LEAD_FIELDS = ("budget", "company_size", "urgency", "contact")

# Phase 2 acceptance: after override, admin must see the new owner.
OWNER_BY_DESTINATION: dict[str, str] = {
    "crm": "Sales representative",
    "helpdesk": "Support agent",
    "review_queue": "Human review queue",
}


def owner_for_destination(destination: Optional[str]) -> Optional[str]:
    if not destination:
        return None
    return OWNER_BY_DESTINATION.get(destination, destination)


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
    *,
    routing_reason: Optional[str] = None,
    question_fingerprint: Optional[str] = None,
) -> None:
    now = _now()
    existing = conn.execute(
        "SELECT routing_reason, question_fingerprint FROM case_state WHERE inquiry_id = ?",
        (inquiry_id,),
    ).fetchone()
    if existing:
        conn.execute(
            "UPDATE case_state SET status = ?, provider_mode = ?, updated_at = ?, "
            "routing_reason = COALESCE(?, routing_reason), "
            "question_fingerprint = COALESCE(?, question_fingerprint) "
            "WHERE inquiry_id = ?",
            (
                status,
                provider_mode,
                now,
                routing_reason,
                question_fingerprint,
                inquiry_id,
            ),
        )
    else:
        conn.execute(
            "INSERT INTO case_state("
            "inquiry_id, status, provider_mode, created_at, updated_at, "
            "routing_reason, question_fingerprint"
            ") VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                inquiry_id,
                status,
                provider_mode,
                now,
                now,
                routing_reason,
                question_fingerprint,
            ),
        )


def _fingerprint(message: str) -> str:
    return " ".join((message or "").lower().split())


def _next_support_case_id(conn: sqlite3.Connection) -> str:
    row = conn.execute(
        "SELECT next_value FROM case_counter WHERE name = 'support'"
    ).fetchone()
    if row is None:
        conn.execute(
            "INSERT INTO case_counter(name, next_value) VALUES ('support', 1043)"
        )
        value = 1042
    else:
        value = int(row["next_value"])
        conn.execute(
            "UPDATE case_counter SET next_value = ? WHERE name = 'support'",
            (value + 1,),
        )
    return f"SR-{value}"


def _find_open_support_case(
    conn: sqlite3.Connection,
    fingerprint: str,
) -> Optional[str]:
    if not fingerprint:
        return None
    row = conn.execute(
        """
        SELECT cs.inquiry_id
        FROM case_state AS cs
        JOIN dispatch AS d ON d.inquiry_id = cs.inquiry_id
        WHERE cs.question_fingerprint = ?
          AND d.destination = 'helpdesk'
          AND cs.status IN ('open', 'routed')
        ORDER BY cs.updated_at DESC
        LIMIT 1
        """,
        (fingerprint,),
    ).fetchone()
    return row["inquiry_id"] if row else None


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
            receipt.detail
        if receipt.handoff_ms is None
        else f"{receipt.detail} handoff_ms={receipt.handoff_ms}".strip(),
            _now(),
        ),
    )


def _handoff_payload(
    inquiry_id: str,
    intent: Intent,
    lead: LeadFields,
    message: str,
    *,
    routing_reason: Optional[str] = None,
) -> dict[str, Any]:
    return {
        "inquiry_id": inquiry_id,
        "intent": intent,
        "message_redacted": redact_text(message),
        "routing_reason": routing_reason,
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


def _customer_reply(draft: str, *must_include: str) -> str:
    return polish_customer_reply(draft, must_include=must_include)


def re_search_int(pattern: str, text: str) -> Optional[int]:
    import re

    match = re.search(pattern, text, flags=re.IGNORECASE)
    if not match:
        return None
    value = int(match.group(1))
    return value if value > 0 else None


@dataclass
class TurnResult:
    case_id: Optional[str]
    intent: Intent
    status: str
    reply: str
    faq_id: Optional[str] = None
    source: Optional[str] = None
    destination: Optional[Destination] = None
    missing_fields: Optional[list[str]] = None
    receipt: Optional[dict[str, Any]] = None
    provider_mode: str = "mock"
    routing_reason: Optional[str] = None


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

    text = (message or "").strip() or "(updated qualification fields)"
    fingerprint = _fingerprint(text)
    provider_mode = active_provider_mode()
    requested_id = (case_id or "").strip() or None

    classification = classify_and_retrieve(text, faqs)
    faq = classification.faq

    # Approved FAQ: answer in chat with source title; do not open a support case.
    if faq is not None and not requested_id:
        source_title = faq.title or faq.faq_id
        reply = f"{faq.answer}\n\nSource: {source_title}"
        return TurnResult(
            case_id=None,
            intent="support",
            status="answered",
            reply=reply,
            faq_id=faq.faq_id,
            source=source_title,
            destination=None,
            provider_mode=classification.provider_mode,
            routing_reason="grounded_faq",
        )

    # Continue an existing sales thread, or start a new sales/support/review case.
    existing = None
    if requested_id:
        existing = conn.execute(
            "SELECT intent, faq_id FROM inquiry WHERE inquiry_id = ?",
            (requested_id,),
        ).fetchone()

    if faq is not None and existing and existing["intent"] == "sales":
        # Side question during qualification. Answer it and keep the same sales case.
        source_title = faq.title or faq.faq_id
        reply = f"{faq.answer}\n\nSource: {source_title}"
        _add_turn(conn, requested_id, "customer", text)
        _add_turn(conn, requested_id, "assistant", reply)
        conn.commit()
        return TurnResult(
            case_id=requested_id,
            intent="support",
            status="answered",
            reply=reply,
            faq_id=faq.faq_id,
            source=source_title,
            destination=None,
            provider_mode=classification.provider_mode,
            routing_reason="grounded_faq",
        )

    if existing and existing["intent"] == "sales" and faq is None:
        if classification.intent == "support":
            # A support question is not the missing budget. Leave this sales case alone.
            requested_id = None
            existing = None
            intent = "support"
        else:
            intent = "sales"
    elif (
        existing
        and existing["intent"] == "support"
        and faq is None
        and classification.intent == "sales"
    ):
        # A demo request does not replace the open support case.
        requested_id = None
        existing = None
        intent = "sales"
    elif classification.direct_reply and faq is None:
        # General conversation. Do not open another review case.
        return TurnResult(
            case_id=None,
            intent="support",
            status="answered",
            reply=classification.direct_reply,
            provider_mode=classification.provider_mode,
            routing_reason="gemini_chat",
        )
    elif faq is not None:
        # FAQ asked while already on a case thread — answer without changing routing.
        source_title = faq.title or faq.faq_id
        reply = f"{faq.answer}\n\nSource: {source_title}"
        inquiry_id = requested_id or f"C-{uuid.uuid4().hex[:10]}"
        _ensure_inquiry(conn, inquiry_id, "support", faq.faq_id)
        _add_turn(conn, inquiry_id, "customer", text)
        _add_turn(conn, inquiry_id, "assistant", reply)
        _upsert_case_state(
            conn,
            inquiry_id,
            "answered",
            classification.provider_mode,
            routing_reason="grounded_faq",
        )
        conn.commit()
        return TurnResult(
            case_id=inquiry_id,
            intent="support",
            status="answered",
            reply=reply,
            faq_id=faq.faq_id,
            source=source_title,
            destination=None,
            provider_mode=classification.provider_mode,
            routing_reason="grounded_faq",
        )
    else:
        intent = classification.intent

    provider_mode = classification.provider_mode
    lead = LeadFields()
    if requested_id:
        lead = _load_lead(conn, requested_id)
    lead = lead.merge(parse_lead_updates(text, budget, company_size, urgency, contact))
    if intent == "sales" and lead.missing():
        extracted = extract_lead_fields(text)
        if extracted:
            lead = lead.merge(
                LeadFields(
                    budget=extracted.get("budget") if isinstance(extracted.get("budget"), int) else None,
                    company_size=(
                        extracted.get("company_size")
                        if isinstance(extracted.get("company_size"), int)
                        else None
                    ),
                    urgency=extracted.get("urgency") if isinstance(extracted.get("urgency"), str) else None,
                    contact=extracted.get("contact") if isinstance(extracted.get("contact"), str) else None,
                )
            )

    # Sales qualification across turns (preserve existing CRM flow).
    if intent == "sales":
        inquiry_id = requested_id or f"C-{uuid.uuid4().hex[:10]}"
        _ensure_inquiry(conn, inquiry_id, "sales", None)
        _add_turn(conn, inquiry_id, "customer", text)
        _save_lead(conn, inquiry_id, lead)
        missing = lead.missing()
        if missing:
            _set_dispatch(conn, inquiry_id, None)
            ask = _prompt_for(missing[0])
            reply = _customer_reply(
                "Thanks — I can connect you with sales once qualification is complete. " + ask,
                "sales",
                ask,
            )
            _add_turn(conn, inquiry_id, "assistant", reply)
            _upsert_case_state(
                conn,
                inquiry_id,
                "qualifying",
                provider_mode,
                routing_reason="sales_qualification",
            )
            conn.commit()
            return TurnResult(
                case_id=inquiry_id,
                intent="sales",
                status="qualifying",
                reply=reply,
                missing_fields=missing,
                provider_mode=provider_mode,
                routing_reason="sales_qualification",
            )

        assert lead_complete(lead.as_raw(inquiry_id, text))
        destination: Destination = "crm"
        receipt = _dispatch_with_retry(
            conn,
            inquiry_id,
            destination,
            _handoff_payload(
                inquiry_id,
                intent,
                lead,
                text,
                routing_reason="qualified_crm_lead",
            ),
            simulate_lost_ack=simulate_lost_ack,
        )
        if not receipt.acknowledged:
            conn.rollback()
            return TurnResult(
                case_id=None,
                intent="sales",
                status="error",
                reply=_customer_reply(
                    "I collected your qualification details, but the CRM handoff did not "
                    "acknowledge. Please try again — no lead was filed."
                ),
                destination=None,
                receipt=_receipt_dict(receipt),
                provider_mode=provider_mode,
                routing_reason="crm_handoff_failed",
            )
        _set_dispatch(conn, inquiry_id, destination)
        reply = _customer_reply(
            f"Qualified lead routed to CRM. Status: {receipt.status}. "
            f"Reference: {receipt.remote_id}.",
            receipt.status or "",
            receipt.remote_id or "",
        )
        _add_turn(conn, inquiry_id, "assistant", reply)
        _upsert_case_state(
            conn,
            inquiry_id,
            "routed",
            provider_mode,
            routing_reason="qualified_crm_lead",
        )
        conn.commit()
        return TurnResult(
            case_id=inquiry_id,
            intent="sales",
            status="routed",
            reply=reply,
            destination=destination,
            receipt=_receipt_dict(receipt),
            provider_mode=provider_mode,
            routing_reason="qualified_crm_lead",
        )

    # Support without FAQ → real helpdesk case (reuse open case on same question).
    if intent == "support":
        reused = requested_id or _find_open_support_case(conn, fingerprint)
        inquiry_id = reused or _next_support_case_id(conn)
        reason = "unsupported_faq_no_approved_answer"
        sales_flag = isinstance(lead.budget, int) and lead.budget > 0
        if sales_flag:
            reason = "unsupported_faq_high_value_buyer"
        try:
            _ensure_inquiry(conn, inquiry_id, "support", None)
            _add_turn(conn, inquiry_id, "customer", text)
            _save_lead(conn, inquiry_id, lead)
            destination = "helpdesk"
            receipt = _dispatch_with_retry(
                conn,
                inquiry_id,
                destination,
                _handoff_payload(
                    inquiry_id, intent, lead, text, routing_reason=reason
                ),
                simulate_lost_ack=simulate_lost_ack,
            )
            if not receipt.acknowledged:
                conn.rollback()
                return TurnResult(
                    case_id=None,
                    intent="support",
                    status="error",
                    reply=_customer_reply(
                        "I couldn't find an approved answer for that, and I wasn't able to "
                        "open a support case just now. Please try again."
                    ),
                    destination=None,
                    receipt=_receipt_dict(receipt),
                    provider_mode=provider_mode,
                    routing_reason=reason,
                )
            _set_dispatch(conn, inquiry_id, destination)
            flag = (
                " A budget was included, so sales has been flagged for manual review."
                if sales_flag
                else ""
            )
            if reused:
                reply = _customer_reply(
                    f"I still don't have an approved FAQ answer for that. "
                    f"Your existing case {inquiry_id} remains open with our support team."
                    + flag,
                    inquiry_id,
                    "sales has been flagged" if sales_flag else "",
                )
            else:
                reply = _customer_reply(
                    "I couldn't find an approved answer for that. "
                    f"I've opened case {inquiry_id} for our support team."
                    + flag,
                    inquiry_id,
                    "sales has been flagged" if sales_flag else "",
                )
            _add_turn(conn, inquiry_id, "assistant", reply)
            _upsert_case_state(
                conn,
                inquiry_id,
                "routed",
                provider_mode,
                routing_reason=reason,
                question_fingerprint=fingerprint,
            )
            conn.commit()
            return TurnResult(
                case_id=inquiry_id,
                intent="support",
                status="routed",
                reply=reply,
                destination=destination,
                receipt=_receipt_dict(receipt),
                provider_mode=provider_mode,
                routing_reason=reason,
            )
        except Exception:
            conn.rollback()
            raise

    # Ambiguous → human review case
    inquiry_id = requested_id or _next_support_case_id(conn)
    reason = "ambiguous_intent"
    destination = "review_queue"
    _ensure_inquiry(conn, inquiry_id, "review", None)
    _add_turn(conn, inquiry_id, "customer", text)
    receipt = _dispatch_with_retry(
        conn,
        inquiry_id,
        destination,
        _handoff_payload(inquiry_id, intent, lead, text, routing_reason=reason),
        simulate_lost_ack=False,
    )
    if not receipt.acknowledged:
        conn.rollback()
        return TurnResult(
            case_id=None,
            intent="review",
            status="error",
            reply=_customer_reply(
                "I couldn't route that for human review just now. Please try again — "
                "no case was opened."
            ),
            receipt=_receipt_dict(receipt),
            provider_mode=provider_mode,
            routing_reason=reason,
        )
    _set_dispatch(conn, inquiry_id, destination)
    reply = _customer_reply(
        "Your message looks ambiguous, so a human reviewer will take it from here. "
        f"I've opened case {inquiry_id}.",
        inquiry_id,
    )
    _add_turn(conn, inquiry_id, "assistant", reply)
    _upsert_case_state(
        conn,
        inquiry_id,
        "review",
        provider_mode,
        routing_reason=reason,
        question_fingerprint=fingerprint,
    )
    conn.commit()
    return TurnResult(
        case_id=inquiry_id,
        intent="review",
        status="review",
        reply=reply,
        destination=destination,
        receipt=_receipt_dict(receipt),
        provider_mode=provider_mode,
        routing_reason=reason,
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
        "handoff_ms": receipt.handoff_ms,
    }


def _dispatch_with_retry(
    conn: sqlite3.Connection,
    inquiry_id: str,
    destination: Destination,
    payload: dict[str, Any],
    *,
    simulate_lost_ack: bool,
) -> RemoteReceipt:
    started = time.perf_counter()

    def stamp(receipt: RemoteReceipt) -> RemoteReceipt:
        elapsed = max(0, int((time.perf_counter() - started) * 1000))
        return replace(receipt, handoff_ms=elapsed)

    first = stamp(
        dispatch_remote(
            inquiry_id,
            destination,
            payload,
            attempt=1,
            simulate_lost_ack=simulate_lost_ack,
        )
    )
    _record_receipt(conn, first)
    if first.acknowledged:
        return first
    second = stamp(
        dispatch_remote(
            inquiry_id,
            destination,
            payload,
            attempt=2,
            simulate_lost_ack=False,
        )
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
            f.title AS faq_title,
            d.destination,
            cs.status,
            cs.provider_mode,
            cs.created_at,
            cs.updated_at,
            cs.routing_reason,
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

    source_title = row["faq_title"] or row["faq_id"]
    history = [dict(turn) for turn in turns]
    first_question = next(
        (
            (turn.get("body_redacted") or "").strip()
            for turn in history
            if turn.get("role") == "customer"
        ),
        "",
    )
    latest_receipt = _receipt_from_row(receipts[-1]) if receipts else None
    override_rows = []
    for item in overrides:
        entry = dict(item)
        entry["previous_owner"] = owner_for_destination(entry.get("previous_destination"))
        entry["new_owner"] = owner_for_destination(entry.get("new_destination"))
        override_rows.append(entry)

    return {
        "case_id": row["inquiry_id"],
        "intent": row["intent"],
        "faq_id": row["faq_id"],
        "answer": row["answer"],
        "source": source_title,
        "destination": row["destination"],
        "owner": owner_for_destination(row["destination"]),
        "status": row["status"] or "open",
        "routing_reason": row["routing_reason"],
        "provider_mode": row["provider_mode"] or active_provider_mode(),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "question": first_question or None,
        "subject": _subject_from_question(first_question, row["inquiry_id"]),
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
        "history": history,
        "receipt": latest_receipt,
        "receipts": [_receipt_from_row(item) for item in receipts],
        "overrides": override_rows,
    }


TERMINAL_CASE_STATUSES = frozenset({"answered", "resolved", "completed"})
ADMIN_SETTABLE_STATUSES = frozenset({"resolved", "completed"})


def _receipt_from_row(row: sqlite3.Row) -> dict[str, Any]:
    item = dict(row)
    detail = str(item.get("detail") or "")
    marker = "handoff_ms="
    if marker in detail:
        raw = detail.rsplit(marker, 1)[-1].split()[0]
        if raw.isdigit():
            item["handoff_ms"] = int(raw)
    return item


def list_cases(
    conn: sqlite3.Connection,
    *,
    actionable_only: bool = True,
    status: Optional[str] = None,
    destination: Optional[str] = None,
    q: Optional[str] = None,
) -> list[dict[str, Any]]:
    """List cases. By default hide FAQ-only / terminal rows from the agent inbox."""
    rows = conn.execute(
        """
        SELECT
            i.inquiry_id AS case_id,
            i.intent,
            i.faq_id,
            d.destination,
            cs.status,
            cs.provider_mode,
            cs.routing_reason,
            cs.created_at,
            cs.updated_at,
            (
                SELECT t.body_redacted
                FROM case_turn AS t
                WHERE t.inquiry_id = i.inquiry_id AND t.role = 'customer'
                ORDER BY t.turn_id
                LIMIT 1
            ) AS question
        FROM inquiry AS i
        LEFT JOIN dispatch AS d ON d.inquiry_id = i.inquiry_id
        LEFT JOIN case_state AS cs ON cs.inquiry_id = i.inquiry_id
        ORDER BY COALESCE(cs.updated_at, i.inquiry_id) DESC
        """
    ).fetchall()
    results = []
    for row in rows:
        item = dict(row)
        question = (item.get("question") or "").strip()
        item["question"] = question or None
        item["subject"] = _subject_from_question(question, item["case_id"])
        results.append(item)

    status_filter = (status or "").strip().lower() or None
    destination_filter = (destination or "").strip().lower() or None
    query = (q or "").strip().lower() or None

    if status_filter:
        results = [row for row in results if (row.get("status") or "").lower() == status_filter]
    if destination_filter:
        results = [
            row for row in results if (row.get("destination") or "").lower() == destination_filter
        ]
    if query:
        results = [
            row
            for row in results
            if query in (row.get("case_id") or "").lower()
            or query in (row.get("subject") or "").lower()
            or query in (row.get("question") or "").lower()
            or query in (row.get("intent") or "").lower()
        ]

    if not actionable_only:
        return results
    return [
        row
        for row in results
        if (row.get("status") or "") not in TERMINAL_CASE_STATUSES
        and (
            row.get("destination")
            or row.get("status")
            in {"qualifying", "routed", "review", "taken_over", "open", "error"}
        )
    ]


def add_case_reply(
    conn: sqlite3.Connection,
    inquiry_id: str,
    *,
    message: str,
    actor: str = "admin",
) -> dict[str, Any]:
    """Append an admin reply to the case conversation thread."""
    body = (message or "").strip()
    if not body:
        raise ValueError("message required")
    detail = get_case_detail(conn, inquiry_id)
    if detail is None:
        raise KeyError(inquiry_id)
    who = (actor or "admin").strip() or "admin"
    # Avoid putting raw emails into the redacted transcript; keep a readable label.
    label = who.split("@", 1)[0].strip() if "@" in who else who
    if not label:
        label = "admin"
    _add_turn(conn, inquiry_id, "admin", f"{label}: {body}")
    _upsert_case_state(
        conn,
        inquiry_id,
        detail.get("status") or "open",
        detail.get("provider_mode") or active_provider_mode(),
    )
    conn.commit()
    updated = get_case_detail(conn, inquiry_id)
    assert updated is not None
    return updated


def set_case_status(
    conn: sqlite3.Connection,
    inquiry_id: str,
    *,
    status: str,
    actor: str = "admin",
) -> dict[str, Any]:
    """Mark a case resolved or completed (admin lifecycle action)."""
    status = (status or "").strip().lower()
    if status not in ADMIN_SETTABLE_STATUSES:
        raise ValueError("status must be 'resolved' or 'completed'")
    detail = get_case_detail(conn, inquiry_id)
    if detail is None:
        raise KeyError(inquiry_id)
    previous = detail.get("status") or "open"
    _upsert_case_state(
        conn,
        inquiry_id,
        status,
        detail.get("provider_mode") or active_provider_mode(),
    )
    _add_turn(
        conn,
        inquiry_id,
        "admin",
        f"Status set to {status} by {actor} (was {previous}).",
    )
    conn.commit()
    updated = get_case_detail(conn, inquiry_id)
    assert updated is not None
    return updated


def delete_case(conn: sqlite3.Connection, inquiry_id: str) -> dict[str, Any]:
    """Permanently remove a case and all related rows."""
    detail = get_case_detail(conn, inquiry_id)
    if detail is None:
        raise KeyError(inquiry_id)
    # Explicit statements keep static_check happy (no dynamic SQL).
    conn.execute("DELETE FROM case_turn WHERE inquiry_id = ?", (inquiry_id,))
    conn.execute("DELETE FROM dispatch_receipt WHERE inquiry_id = ?", (inquiry_id,))
    conn.execute("DELETE FROM route_override WHERE inquiry_id = ?", (inquiry_id,))
    conn.execute("DELETE FROM lead_profile WHERE inquiry_id = ?", (inquiry_id,))
    conn.execute("DELETE FROM case_state WHERE inquiry_id = ?", (inquiry_id,))
    conn.execute("DELETE FROM dispatch WHERE inquiry_id = ?", (inquiry_id,))
    conn.execute("DELETE FROM inquiry WHERE inquiry_id = ?", (inquiry_id,))
    conn.commit()
    return {"deleted": True, "case_id": inquiry_id}


def _subject_from_question(question: str, case_id: str) -> str:
    text = " ".join((question or "").split())
    if not text:
        return f"Case {case_id}"
    if len(text) <= 72:
        return text
    return text[:69].rstrip() + "…"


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
        "previous_owner": owner_for_destination(previous),
        "new_destination": new_destination,
        "new_owner": owner_for_destination(new_destination),
        "actor": actor,
        "reason": reason,
        "receipt": _receipt_dict(receipt),
        "remote": fetch_remote_record(new_destination, inquiry_id),
    }


def performance_report(conn: sqlite3.Connection) -> dict[str, Any]:
    """F6 admin performance snapshot: counts by intent, destination, and status."""

    def _counts(sql: str) -> dict[str, int]:
        rows = conn.execute(sql).fetchall()
        return {str(row[0] or "none"): int(row[1]) for row in rows}

    by_intent = _counts(
        "SELECT intent, COUNT(*) FROM inquiry GROUP BY intent ORDER BY intent"
    )
    by_destination = _counts(
        "SELECT COALESCE(d.destination, 'none'), COUNT(*) "
        "FROM inquiry AS i LEFT JOIN dispatch AS d ON d.inquiry_id = i.inquiry_id "
        "GROUP BY d.destination ORDER BY 1"
    )
    by_status = _counts(
        "SELECT COALESCE(cs.status, 'none'), COUNT(*) "
        "FROM inquiry AS i LEFT JOIN case_state AS cs ON cs.inquiry_id = i.inquiry_id "
        "GROUP BY cs.status ORDER BY 1"
    )
    receipt_ok = conn.execute(
        "SELECT COUNT(*) FROM dispatch_receipt WHERE status = 'acknowledged'"
    ).fetchone()[0]
    receipt_fail = conn.execute(
        "SELECT COUNT(*) FROM dispatch_receipt WHERE status != 'acknowledged'"
    ).fetchone()[0]
    overrides = conn.execute("SELECT COUNT(*) FROM route_override").fetchone()[0]
    faqs = conn.execute("SELECT COUNT(*) FROM faq").fetchone()[0]
    return {
        "generated_at": _now(),
        "inquiries": sum(by_intent.values()),
        "faqs": faqs,
        "by_intent": by_intent,
        "by_destination": by_destination,
        "by_status": by_status,
        "receipts": {"acknowledged": int(receipt_ok), "other": int(receipt_fail)},
        "overrides": int(overrides),
    }
