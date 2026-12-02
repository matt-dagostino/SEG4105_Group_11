"""Admin-managed FAQ knowledge base backed by SQLite."""

from __future__ import annotations

import json
import re
import sqlite3
from typing import Any, Optional

from smartroute.models import FaqEntry


def _parse_list(raw: Any) -> tuple[str, ...]:
    if raw is None:
        return ()
    if isinstance(raw, (list, tuple)):
        return tuple(str(item).strip() for item in raw if str(item).strip())
    text = str(raw).strip()
    if not text:
        return ()
    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            return tuple(str(item).strip() for item in parsed if str(item).strip())
    except json.JSONDecodeError:
        pass
    # Comma / newline separated fallback for admin form input.
    parts = re.split(r"[\n,;]+", text)
    return tuple(part.strip() for part in parts if part.strip())


def _dump_list(values: Any) -> str:
    return json.dumps(list(_parse_list(values)), ensure_ascii=False)


def faq_to_dict(faq: FaqEntry) -> dict[str, Any]:
    return {
        "faq_id": faq.faq_id,
        "title": faq.title or faq.faq_id,
        "phrase": faq.phrase,
        "answer": faq.answer,
        "paraphrases": list(faq.paraphrases),
        "exclude": list(faq.exclude),
    }


def load_faqs_from_db(conn: sqlite3.Connection) -> list[FaqEntry]:
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(faq)").fetchall()}
    select = ["faq_id", "answer"]
    if "phrase" in columns:
        select.append("phrase")
    if "title" in columns:
        select.append("title")
    if "paraphrases" in columns:
        select.append("paraphrases")
    if "exclude" in columns:
        select.append("exclude")
    rows = conn.execute(
        f"SELECT {', '.join(select)} FROM faq ORDER BY faq_id"
    ).fetchall()
    faqs: list[FaqEntry] = []
    for row in rows:
        phrase = row["phrase"] if "phrase" in row.keys() else ""
        title = row["title"] if "title" in row.keys() else row["faq_id"]
        paraphrases = (
            _parse_list(row["paraphrases"]) if "paraphrases" in row.keys() else ()
        )
        exclude = _parse_list(row["exclude"]) if "exclude" in row.keys() else ()
        faqs.append(
            FaqEntry(
                faq_id=row["faq_id"],
                phrase=phrase or "",
                answer=row["answer"] or "",
                title=title or row["faq_id"],
                paraphrases=paraphrases,
                exclude=exclude,
            )
        )
    return faqs


def list_faqs(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [faq_to_dict(faq) for faq in load_faqs_from_db(conn)]


def _next_kb_id(conn: sqlite3.Connection) -> str:
    rows = conn.execute(
        "SELECT faq_id FROM faq WHERE faq_id LIKE 'KB-%'"
    ).fetchall()
    highest = 0
    for row in rows:
        match = re.fullmatch(r"KB-(\d+)", row["faq_id"] or "")
        if match:
            highest = max(highest, int(match.group(1)))
    return f"KB-{highest + 1:03d}"


def upsert_faq(
    conn: sqlite3.Connection,
    *,
    faq_id: Optional[str] = None,
    title: str,
    phrase: str,
    answer: str,
    paraphrases: Any = (),
    exclude: Any = (),
) -> dict[str, Any]:
    title = (title or "").strip()
    phrase = (phrase or "").strip()
    answer = (answer or "").strip()
    if not title or not phrase or not answer:
        raise ValueError("title, phrase, and answer are required")
    if len(phrase.split()) < 2:
        raise ValueError("phrase must contain at least two words for matching")

    requested_id = (faq_id or "").strip()
    if requested_id:
        clean_id = requested_id
    else:
        clean_id = _next_kb_id(conn)

    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", clean_id):
        raise ValueError("faq_id must be letters, numbers, dots, underscores, or hyphens")

    para_json = _dump_list(paraphrases)
    exclude_json = _dump_list(exclude)
    conn.execute(
        "INSERT INTO faq(faq_id, answer, phrase, title, paraphrases, exclude) "
        "VALUES (?, ?, ?, ?, ?, ?) "
        "ON CONFLICT(faq_id) DO UPDATE SET "
        "answer = excluded.answer, "
        "phrase = excluded.phrase, "
        "title = excluded.title, "
        "paraphrases = excluded.paraphrases, "
        "exclude = excluded.exclude",
        (clean_id, answer, phrase, title, para_json, exclude_json),
    )
    conn.commit()
    detail = get_faq(conn, clean_id)
    assert detail is not None
    return detail


def get_faq(conn: sqlite3.Connection, faq_id: str) -> Optional[dict[str, Any]]:
    for item in list_faqs(conn):
        if item["faq_id"] == faq_id:
            return item
    return None


def delete_faq(conn: sqlite3.Connection, faq_id: str) -> dict[str, Any]:
    existing = get_faq(conn, faq_id)
    if existing is None:
        raise KeyError(faq_id)
    # Drop FK references so approved answers can be retired safely.
    conn.execute("UPDATE inquiry SET faq_id = NULL WHERE faq_id = ?", (faq_id,))
    conn.execute("DELETE FROM faq WHERE faq_id = ?", (faq_id,))
    conn.commit()
    return {"deleted": True, "faq_id": faq_id}
