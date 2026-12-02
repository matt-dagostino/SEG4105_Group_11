"""
Dynamic tests for the SmartRoute Phase 2 ETL/routing slice.

Exercises the application service (pipeline.process_batch / consume) against
an isolated SQLite database — not a second classifier or schema.
"""

from __future__ import annotations

import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from smartroute.db import migrate  # noqa: E402
from smartroute.models import RawInquiry  # noqa: E402
from smartroute.pipeline import (  # noqa: E402
    PipelineError,
    consume,
    load_faq_seed,
    load_fixtures,
    process_batch,
    seed_faqs,
)


class PipelineTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "test.db"
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        migrate(self.conn)
        self.faqs = load_faq_seed(ROOT / "data" / "faq_seed.json")
        seed_faqs(self.conn, self.faqs)
        self.fixtures = load_fixtures(ROOT / "data" / "fixtures.json")

    def tearDown(self) -> None:
        self.conn.close()
        self._tmpdir.cleanup()

    def _by_id(self) -> dict[str, object]:
        return {case.inquiry_id: case for case in consume(self.conn)}

    def test_grounded_faq_answer(self) -> None:
        process_batch(self.conn, self.fixtures, self.faqs)
        q01 = self._by_id()["Q01"]
        self.assertEqual(q01.intent, "support")
        self.assertEqual(q01.faq_id, "F01")
        self.assertIsNone(q01.destination)
        self.assertIn("Refunds are available within 30 days", q01.answer or "")

    def test_intent_labels_match_fixtures(self) -> None:
        process_batch(self.conn, self.fixtures, self.faqs)
        cases = self._by_id()
        expected_intents = {
            "Q01": "support",
            "Q02": "sales",
            "Q03": "sales",
            "Q04": "support",
            "Q05": "review",
            "Q06": "review",
        }
        for inquiry_id, intent in expected_intents.items():
            self.assertEqual(cases[inquiry_id].intent, intent, inquiry_id)

    def test_dispatch_destinations(self) -> None:
        process_batch(self.conn, self.fixtures, self.faqs)
        cases = self._by_id()

        self.assertIsNone(cases["Q01"].destination)
        self.assertEqual(cases["Q02"].destination, "crm")
        self.assertEqual(cases["Q03"].destination, "review_queue")
        self.assertEqual(cases["Q04"].destination, "helpdesk")
        self.assertEqual(cases["Q05"].destination, "review_queue")
        self.assertEqual(cases["Q06"].destination, "review_queue")

    def test_replay_is_idempotent(self) -> None:
        process_batch(self.conn, self.fixtures, self.faqs)
        process_batch(self.conn, self.fixtures, self.faqs)
        dispatches = self.conn.execute("SELECT inquiry_id FROM dispatch ORDER BY inquiry_id").fetchall()
        self.assertEqual(len(dispatches), 5)
        self.assertEqual(
            [row["inquiry_id"] for row in dispatches],
            ["Q02", "Q03", "Q04", "Q05", "Q06"],
        )

    def test_revised_input_clears_obsolete_dispatch(self) -> None:
        process_batch(self.conn, self.fixtures, self.faqs)
        self.assertEqual(self._by_id()["Q02"].destination, "crm")

        # Corrected Q02 now matches approved FAQ text → FAQ resolution, no CRM row.
        revised = RawInquiry(
            id="Q02",
            message="Please confirm: what is your refund policy for unused seats?",
        )
        process_batch(self.conn, [revised], self.faqs)
        q02 = self._by_id()["Q02"]
        self.assertEqual(q02.intent, "support")
        self.assertEqual(q02.faq_id, "F01")
        self.assertIsNone(q02.destination)
        remaining = self.conn.execute(
            "SELECT destination FROM dispatch WHERE inquiry_id = ?",
            ("Q02",),
        ).fetchone()
        self.assertIsNone(remaining)

    def test_duplicate_id_rolls_back_batch(self) -> None:
        process_batch(self.conn, self.fixtures, self.faqs)
        before = consume(self.conn)

        duplicate_batch = [
            RawInquiry(id="QX1", message="Book a demo please", budget=1, company_size=10, urgency="now", contact="a@b.c"),
            RawInquiry(id="QX1", message="Book a demo again", budget=1, company_size=10, urgency="now", contact="a@b.c"),
        ]
        with self.assertRaises(PipelineError):
            process_batch(self.conn, duplicate_batch, self.faqs)

        after = consume(self.conn)
        self.assertEqual(
            [(c.inquiry_id, c.intent, c.destination, c.faq_id) for c in before],
            [(c.inquiry_id, c.intent, c.destination, c.faq_id) for c in after],
        )
        orphan = self.conn.execute(
            "SELECT 1 FROM inquiry WHERE inquiry_id = ?",
            ("QX1",),
        ).fetchone()
        self.assertIsNone(orphan)

    def test_orphan_dispatch_violates_foreign_key(self) -> None:
        with self.assertRaises(sqlite3.IntegrityError):
            self.conn.execute(
                "INSERT INTO dispatch(inquiry_id, destination) VALUES (?, ?)",
                ("missing", "crm"),
            )
            self.conn.commit()
        self.conn.rollback()

    def test_data_minimization_excludes_contact(self) -> None:
        process_batch(self.conn, self.fixtures, self.faqs)
        dump = "\n".join(
            str(row)
            for table in ("faq", "inquiry", "dispatch")
            for row in self.conn.execute(f"SELECT * FROM {table}").fetchall()
        )
        self.assertNotIn("buyer@example.com", dump)
        self.assertNotIn("mixed@example.com", dump)


if __name__ == "__main__":
    unittest.main(verbosity=2)
