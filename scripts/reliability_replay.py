#!/usr/bin/env python3
"""
Phase 2 reliability harness: replay the six fixtures 100 times.

Each cycle opens a temporary SQLite database, processes fixtures, closes the
connection, and asserts six inquiries + five dispatches (FAQ Q01 has none).
"""

from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from smartroute.pipeline import (  # noqa: E402
    load_faq_seed,
    load_fixtures,
    process_batch,
    seed_faqs,
)
from smartroute.db import migrate  # noqa: E402


CYCLES = 100


def one_cycle(faqs, fixtures) -> tuple[int, int]:
    tmp = tempfile.mkdtemp()
    try:
        db_path = Path(tmp) / "replay.db"
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        migrate(conn)
        seed_faqs(conn, faqs)
        process_batch(conn, fixtures, faqs)
        inquiries = conn.execute("SELECT COUNT(*) FROM inquiry").fetchone()[0]
        dispatches = conn.execute("SELECT COUNT(*) FROM dispatch").fetchone()[0]
        conn.close()
        return int(inquiries), int(dispatches)
    finally:
        # Windows may keep the DB handle briefly; ignore cleanup races.
        import shutil

        shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    faqs = load_faq_seed(ROOT / "data" / "faq_seed.json")
    fixtures = load_fixtures(ROOT / "data" / "fixtures.json")
    failures = 0
    for cycle in range(1, CYCLES + 1):
        inquiries, dispatches = one_cycle(faqs, fixtures)
        ok = inquiries == 6 and dispatches == 5
        if not ok:
            failures += 1
            print(f"cycle {cycle}: FAIL inquiries={inquiries} dispatches={dispatches}")
        elif cycle in {1, 25, 50, 75, 100}:
            print(f"cycle {cycle}: ok (6 inquiries, 5 dispatches)")
    print(f"completed {CYCLES} cycles; failures={failures}")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
