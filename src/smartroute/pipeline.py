"""
Schema-on-write ETL for one inquiry batch.

Extract → Transform → Load (transaction per batch) → Consume.
Contact and raw message stay transient; only typed operational rows are written.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Iterable, Sequence

from smartroute.db import connect, migrate
from smartroute.integrations.mock_dispatch import acknowledge
from smartroute.models import CaseView, FaqEntry, RawInquiry, RoutedInquiry
from smartroute.routing import route_inquiry

DEFAULT_FIXTURES = Path("data/fixtures.json")
DEFAULT_FAQ_SEED = Path("data/faq_seed.json")


class PipelineError(ValueError):
    """Invalid extract/transform input; caller must roll back the batch."""


def load_faq_seed(path: str | Path = DEFAULT_FAQ_SEED) -> list[FaqEntry]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    faqs: list[FaqEntry] = []
    for item in raw:
        paraphrases = tuple(
            str(p).strip() for p in (item.get("paraphrases") or []) if str(p).strip()
        )
        exclude = tuple(
            str(p).strip() for p in (item.get("exclude") or []) if str(p).strip()
        )
        faqs.append(
            FaqEntry(
                faq_id=str(item["faq_id"]).strip(),
                phrase=str(item["phrase"]).strip(),
                answer=str(item["answer"]).strip(),
                title=str(item.get("title") or item["faq_id"]).strip(),
                paraphrases=paraphrases,
                exclude=exclude,
            )
        )
    return faqs


def load_fixtures(path: str | Path = DEFAULT_FIXTURES) -> list[RawInquiry]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return [parse_raw_inquiry(item) for item in raw]


def parse_raw_inquiry(item: dict[str, Any]) -> RawInquiry:
    inquiry_id = str(item.get("id") or "").strip()
    message = str(item.get("message") or "").strip()
    if not inquiry_id or not message:
        raise PipelineError("blank inquiry id or message")

    budget = item.get("budget")
    company_size = item.get("company_size")
    if budget is not None:
        budget = int(budget)
        if budget <= 0:
            raise PipelineError(f"{inquiry_id}: budget must be a positive integer")
    if company_size is not None:
        company_size = int(company_size)
        if company_size <= 0:
            raise PipelineError(f"{inquiry_id}: company_size must be a positive integer")

    urgency = item.get("urgency")
    contact = item.get("contact")
    return RawInquiry(
        id=inquiry_id,
        message=message,
        budget=budget,
        company_size=company_size,
        urgency=str(urgency).strip() if urgency is not None else None,
        contact=str(contact).strip() if contact is not None else None,
    )


def seed_faqs(conn: sqlite3.Connection, faqs: Iterable[FaqEntry]) -> None:
    """
    Insert seed FAQs. Existing rows keep admin edits to answer/phrase/title;
    empty paraphrases/exclude are filled from the seed once.
    """
    columns = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(faq)").fetchall()
    }
    for faq in faqs:
        para_json = json.dumps(list(faq.paraphrases), ensure_ascii=False)
        exclude_json = json.dumps(list(faq.exclude), ensure_ascii=False)
        if {"title", "phrase", "paraphrases", "exclude"} <= columns:
            conn.execute(
                "INSERT INTO faq(faq_id, answer, phrase, title, paraphrases, exclude) "
                "VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(faq_id) DO UPDATE SET "
                "paraphrases = CASE WHEN COALESCE(faq.paraphrases, '') IN ('', '[]') "
                "THEN excluded.paraphrases ELSE faq.paraphrases END, "
                "exclude = CASE WHEN COALESCE(faq.exclude, '') IN ('', '[]') "
                "THEN excluded.exclude ELSE faq.exclude END",
                (faq.faq_id, faq.answer, faq.phrase, faq.title, para_json, exclude_json),
            )
        elif "title" in columns and "phrase" in columns:
            conn.execute(
                "INSERT INTO faq(faq_id, answer, phrase, title) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(faq_id) DO NOTHING",
                (faq.faq_id, faq.answer, faq.phrase, faq.title),
            )
        elif "phrase" in columns:
            conn.execute(
                "INSERT INTO faq(faq_id, answer, phrase) VALUES (?, ?, ?) "
                "ON CONFLICT(faq_id) DO NOTHING",
                (faq.faq_id, faq.answer, faq.phrase),
            )
        else:
            conn.execute(
                "INSERT INTO faq(faq_id, answer) VALUES (?, ?) "
                "ON CONFLICT(faq_id) DO NOTHING",
                (faq.faq_id, faq.answer),
            )
    conn.commit()


def transform(
    raw_items: Sequence[RawInquiry],
    faqs: Sequence[FaqEntry],
) -> list[RoutedInquiry]:
    seen: set[str] = set()
    routed: list[RoutedInquiry] = []
    for item in raw_items:
        if item.id in seen:
            raise PipelineError(f"repeated batch key: {item.id}")
        seen.add(item.id)
        routed.append(route_inquiry(item, faqs))
    return routed


def load_batch(conn: sqlite3.Connection, routed: Sequence[RoutedInquiry]) -> None:
    """
    Upsert inquiries and replace each dispatch in one transaction.
    FAQ-resolved cases delete any prior dispatch row.
    """
    try:
        for row in routed:
            conn.execute(
                "INSERT INTO inquiry(inquiry_id, intent, faq_id) VALUES (?, ?, ?) "
                "ON CONFLICT(inquiry_id) DO UPDATE SET "
                "intent = excluded.intent, faq_id = excluded.faq_id",
                (row.inquiry_id, row.intent, row.faq_id),
            )
            conn.execute("DELETE FROM dispatch WHERE inquiry_id = ?", (row.inquiry_id,))
            if row.destination is not None:
                conn.execute(
                    "INSERT INTO dispatch(inquiry_id, destination) VALUES (?, ?)",
                    (row.inquiry_id, row.destination),
                )
                acknowledge(row.inquiry_id, row.destination)
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def process_batch(
    conn: sqlite3.Connection,
    raw_items: Sequence[RawInquiry],
    faqs: Sequence[FaqEntry],
) -> list[RoutedInquiry]:
    routed = transform(raw_items, faqs)
    load_batch(conn, routed)
    return routed


def consume(conn: sqlite3.Connection) -> list[CaseView]:
    rows = conn.execute(
        """
        SELECT
            i.inquiry_id,
            i.intent,
            i.faq_id,
            f.answer,
            d.destination
        FROM inquiry AS i
        LEFT JOIN faq AS f ON f.faq_id = i.faq_id
        LEFT JOIN dispatch AS d ON d.inquiry_id = i.inquiry_id
        ORDER BY i.inquiry_id
        """
    ).fetchall()
    return [
        CaseView(
            inquiry_id=row["inquiry_id"],
            intent=row["intent"],
            faq_id=row["faq_id"],
            answer=row["answer"],
            destination=row["destination"],
        )
        for row in rows
    ]


def get_case(conn: sqlite3.Connection, inquiry_id: str) -> CaseView | None:
    for case in consume(conn):
        if case.inquiry_id == inquiry_id:
            return case
    return None


def format_report(cases: Sequence[CaseView]) -> str:
    lines = [
        "inquiry_id\tintent\tfaq_id\tdestination\tanswer",
        "----------\t------\t------\t-----------\t------",
    ]
    for case in cases:
        answer = (case.answer or "").replace("\n", " ")
        lines.append(
            f"{case.inquiry_id}\t{case.intent}\t{case.faq_id or '-'}\t"
            f"{case.destination or '-'}\t{answer or '-'}"
        )
    return "\n".join(lines) + "\n"


def bootstrap(
    db_path: str | Path | None = None,
    faq_path: str | Path = DEFAULT_FAQ_SEED,
) -> tuple[sqlite3.Connection, list[FaqEntry]]:
    conn = connect(db_path)
    migrate(conn)
    faqs = load_faq_seed(faq_path)
    seed_faqs(conn, faqs)
    return conn, faqs


def run_fixtures(
    db_path: str | Path | None = None,
    fixtures_path: str | Path = DEFAULT_FIXTURES,
    faq_path: str | Path = DEFAULT_FAQ_SEED,
) -> list[CaseView]:
    conn, faqs = bootstrap(db_path=db_path, faq_path=faq_path)
    try:
        raw = load_fixtures(fixtures_path)
        process_batch(conn, raw, faqs)
        return consume(conn)
    finally:
        conn.close()
