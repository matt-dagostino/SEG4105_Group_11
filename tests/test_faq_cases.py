"""FAQ retrieval, answer-or-case, retry dedupe, and demo case reads."""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from smartroute.cases import get_case_detail, list_cases, submit_turn  # noqa: E402
from smartroute.db import migrate  # noqa: E402
from smartroute.pipeline import load_faq_seed, seed_faqs  # noqa: E402
from smartroute.routing import match_faq  # noqa: E402


class FaqRetrievalTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.faqs = load_faq_seed(ROOT / "data" / "faq_seed.json")

    def test_exact_password_reset(self) -> None:
        faq = match_faq("How do I reset my password?", self.faqs)
        self.assertIsNotNone(faq)
        self.assertEqual(faq.faq_id, "F02")
        self.assertIn("Forgot password", faq.answer)

    def test_paraphrases(self) -> None:
        for message in (
            "I forgot my password",
            "Where can I change my login password?",
        ):
            faq = match_faq(message, self.faqs)
            self.assertIsNotNone(faq, message)
            self.assertEqual(faq.faq_id, "F02", message)

    def test_misspelled_forgot_password_still_matches(self) -> None:
        faq = match_faq("WHAT DO I DO IF I FOROGT MY PASSWORD", self.faqs)
        self.assertIsNotNone(faq)
        self.assertEqual(faq.faq_id, "F02")

    def test_bulk_reset_does_not_match_individual_faq(self) -> None:
        faq = match_faq(
            "Can an admin reset passwords for everyone in bulk?",
            self.faqs,
        )
        self.assertIsNone(faq)


class AnswerOrCaseTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "app.db"
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        migrate(self.conn)
        self.faqs = load_faq_seed(ROOT / "data" / "faq_seed.json")
        seed_faqs(self.conn, self.faqs)
        os.environ["PROVIDER_MODE"] = "mock"
        os.environ.pop("CRM_URL", None)
        os.environ.pop("HELPDESK_URL", None)

    def tearDown(self) -> None:
        self.conn.close()
        self._tmpdir.cleanup()

    def test_password_question_during_sales_is_not_a_budget_reply(self) -> None:
        sales = submit_turn(self.conn, self.faqs, "Book a demo for our team")
        self.assertEqual(sales.status, "qualifying")
        answer = submit_turn(
            self.conn,
            self.faqs,
            "WHAT DO I DO IF I FOROGT MY PASSWORD",
            case_id=sales.case_id,
        )
        self.assertEqual(answer.faq_id, "F02")
        self.assertIn("Forgot password", answer.reply)
        self.assertNotIn("budget", answer.reply.lower())
        follow = submit_turn(self.conn, self.faqs, "budget 25000", case_id=sales.case_id)
        self.assertEqual(follow.case_id, sales.case_id)
        self.assertEqual(follow.status, "qualifying")

    def test_demo_request_does_not_replace_support_case(self) -> None:
        support = submit_turn(
            self.conn,
            self.faqs,
            "Can an admin reset passwords for everyone in bulk?",
        )
        demo = submit_turn(
            self.conn,
            self.faqs,
            "Book a demo for our team",
            case_id=support.case_id,
        )
        self.assertEqual(demo.status, "qualifying")
        self.assertNotEqual(demo.case_id, support.case_id)
        detail = get_case_detail(self.conn, support.case_id)
        self.assertEqual(detail["intent"], "support")

    def test_password_and_purchase_stay_different(self) -> None:
        reset = submit_turn(self.conn, self.faqs, "How do I reset my password?")
        self.assertEqual(reset.status, "answered")
        self.assertIn("Forgot password", reset.reply)
        self.assertIn("Source: Reset your password", reset.reply)
        self.assertIsNone(reset.case_id)

        purchase = submit_turn(
            self.conn,
            self.faqs,
            "I have a question about purchasing a product",
        )
        self.assertEqual(purchase.intent, "sales")
        self.assertEqual(purchase.status, "qualifying")
        self.assertIn("sales", purchase.reply.lower())
        self.assertIn("budget", purchase.reply.lower())

        again = submit_turn(
            self.conn,
            self.faqs,
            "What do I do if I forgot my password?",
            case_id=purchase.case_id,
        )
        self.assertIn("Forgot password", again.reply)
        self.assertIn("Source: Reset your password", again.reply)
        self.assertNotIn("budget", again.reply.lower())

    def test_faq_answer_has_source_and_no_case(self) -> None:
        result = submit_turn(self.conn, self.faqs, "How do I reset my password?")
        self.assertEqual(result.status, "answered")
        self.assertIsNone(result.case_id)
        self.assertEqual(result.source, "Reset your password")
        self.assertIn("Source: Reset your password", result.reply)
        self.assertEqual(list_cases(self.conn), [])

    def test_unsupported_creates_support_case(self) -> None:
        result = submit_turn(
            self.conn,
            self.faqs,
            "Can an admin reset passwords for everyone in bulk?",
        )
        self.assertEqual(result.status, "routed")
        self.assertEqual(result.destination, "helpdesk")
        self.assertTrue(result.case_id and result.case_id.startswith("SR-"))
        self.assertIn(result.case_id, result.reply)
        detail = get_case_detail(self.conn, result.case_id)
        self.assertEqual(detail["routing_reason"], "unsupported_faq_no_approved_answer")
        self.assertTrue(detail["history"])

    def test_retry_same_question_reuses_case(self) -> None:
        message = "Can an admin reset passwords for everyone in bulk?"
        first = submit_turn(self.conn, self.faqs, message)
        second = submit_turn(self.conn, self.faqs, message)
        self.assertEqual(first.case_id, second.case_id)
        cases = list_cases(self.conn)
        self.assertEqual(len(cases), 1)

    def test_seed_faqs_idempotent(self) -> None:
        seed_faqs(self.conn, self.faqs)
        seed_faqs(self.conn, self.faqs)
        count = self.conn.execute("SELECT COUNT(*) AS n FROM faq").fetchone()["n"]
        self.assertEqual(count, len(self.faqs))


class DemoOpenReadTestCase(unittest.TestCase):
    def test_demo_flag_allows_case_reads_without_token(self) -> None:
        from smartroute import api as api_module

        previous = api_module.DEMO_OPEN_CASE_READ
        api_module.DEMO_OPEN_CASE_READ = True
        try:
            class Dummy(api_module.SmartRouteHandler):  # type: ignore[misc]
                def __init__(self) -> None:
                    self.headers = {}

            self.assertTrue(Dummy()._can_read_cases())
        finally:
            api_module.DEMO_OPEN_CASE_READ = previous


if __name__ == "__main__":
    unittest.main(verbosity=2)
