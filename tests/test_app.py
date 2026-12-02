"""Integrated application scenarios: chat, qualification, receipts, admin auth."""

from __future__ import annotations

import json
import os
import sqlite3
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from smartroute.cases import (  # noqa: E402
    add_case_reply,
    delete_case,
    get_case_detail,
    list_cases,
    override_route,
    set_case_status,
    submit_turn,
)
from smartroute.knowledge import delete_faq, list_faqs, load_faqs_from_db, upsert_faq  # noqa: E402
from smartroute.db import migrate  # noqa: E402
from smartroute.integrations import mock_connectors_server as mock_server  # noqa: E402
from smartroute.pipeline import load_faq_seed, seed_faqs  # noqa: E402


class AppFeatureTestCase(unittest.TestCase):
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

    def test_faq_answer_includes_source(self) -> None:
        result = submit_turn(
            self.conn,
            self.faqs,
            "Hi, what is your refund policy for unused seats?",
        )
        self.assertEqual(result.status, "answered")
        self.assertIsNone(result.case_id)
        self.assertEqual(result.source, "Refund policy")
        self.assertIn("Refunds are available", result.reply)
        self.assertIn("Source: Refund policy", result.reply)

    def test_multi_turn_sales_qualification(self) -> None:
        first = submit_turn(self.conn, self.faqs, "Book a demo for our team")
        self.assertEqual(first.status, "qualifying")
        case_id = first.case_id
        self.assertIn("budget", first.missing_fields or [])

        second = submit_turn(
            self.conn,
            self.faqs,
            "budget 25000",
            case_id=case_id,
        )
        self.assertEqual(second.case_id, case_id)
        self.assertEqual(second.status, "qualifying")

        third = submit_turn(
            self.conn,
            self.faqs,
            "company size 120",
            case_id=case_id,
        )
        self.assertEqual(third.status, "qualifying")

        fourth = submit_turn(
            self.conn,
            self.faqs,
            "urgency this quarter",
            case_id=case_id,
        )
        self.assertEqual(fourth.status, "qualifying")

        final = submit_turn(
            self.conn,
            self.faqs,
            "contact sales.lead@example.com",
            case_id=case_id,
        )
        self.assertEqual(final.case_id, case_id)
        self.assertEqual(final.status, "routed")
        self.assertEqual(final.destination, "crm")
        self.assertTrue(final.receipt and final.receipt["acknowledged"])

        detail = get_case_detail(self.conn, case_id)
        self.assertTrue(detail["qualification"]["contact_on_file"])
        dump = json.dumps(detail)
        self.assertNotIn("sales.lead@example.com", dump)

    def test_unsupported_support_goes_helpdesk(self) -> None:
        result = submit_turn(
            self.conn,
            self.faqs,
            "My SSO login keeps failing after the last password reset",
        )
        self.assertEqual(result.intent, "support")
        self.assertEqual(result.destination, "helpdesk")
        self.assertEqual(result.status, "routed")

    def test_ambiguous_goes_review(self) -> None:
        result = submit_turn(self.conn, self.faqs, "Hello there, just checking in")
        self.assertEqual(result.intent, "review")
        self.assertEqual(result.destination, "review_queue")

    def test_override_requires_persistence(self) -> None:
        result = submit_turn(
            self.conn,
            self.faqs,
            "My SSO login keeps failing after the last password reset",
        )
        overridden = override_route(
            self.conn,
            result.case_id,
            actor="admin@example.com",
            new_destination="review_queue",
            reason="manual takeover for VIP",
        )
        self.assertEqual(overridden["previous_destination"], "helpdesk")
        self.assertEqual(overridden["new_destination"], "review_queue")
        detail = get_case_detail(self.conn, result.case_id)
        self.assertEqual(detail["destination"], "review_queue")
        self.assertEqual(detail["overrides"][0]["actor"], "admin@example.com")
        self.assertEqual(detail["status"], "taken_over")

    def test_knowledge_base_faq_is_used_by_chat(self) -> None:
        created = upsert_faq(
            self.conn,
            title="Turn on your computer",
            phrase="how do i turn on my computer",
            answer="Press the power button on the case, then wait for the login screen.",
            paraphrases=["turn on computer", "power on my pc"],
        )
        self.assertTrue(created["faq_id"].startswith("KB-"))
        faqs = load_faqs_from_db(self.conn)
        result = submit_turn(
            self.conn,
            faqs,
            "Quick question: how do i turn on my computer please?",
        )
        self.assertEqual(result.status, "answered")
        self.assertIn("power button", result.reply)
        self.assertEqual(result.source, "Turn on your computer")
        deleted = delete_faq(self.conn, created["faq_id"])
        self.assertTrue(deleted["deleted"])
        self.assertFalse(any(item["faq_id"] == created["faq_id"] for item in list_faqs(self.conn)))

    def test_admin_can_reply_to_case(self) -> None:
        opened = submit_turn(
            self.conn,
            self.faqs,
            "My SSO login keeps failing after the last password reset",
        )
        updated = add_case_reply(
            self.conn,
            opened.case_id,
            message="We reset your SSO session — try signing in again.",
            actor="admin@example.com",
        )
        admin_turns = [
            turn
            for turn in updated["history"]
            if turn["role"] == "admin"
            and "try signing in again" in (turn["body_redacted"] or "")
        ]
        self.assertEqual(len(admin_turns), 1)
        self.assertTrue(admin_turns[0]["body_redacted"].startswith("admin:"))

    def test_admin_resolve_complete_delete_and_filter(self) -> None:
        support = submit_turn(
            self.conn,
            self.faqs,
            "My SSO login keeps failing after the last password reset",
        )
        review = submit_turn(self.conn, self.faqs, "Hello there, just checking in")

        resolved = set_case_status(
            self.conn,
            support.case_id,
            status="resolved",
            actor="admin@example.com",
        )
        self.assertEqual(resolved["status"], "resolved")
        self.assertTrue(
            any("resolved" in (turn["body_redacted"] or "") for turn in resolved["history"])
        )

        actionable = list_cases(self.conn, actionable_only=True)
        self.assertFalse(any(item["case_id"] == support.case_id for item in actionable))

        filtered = list_cases(self.conn, actionable_only=False, status="review")
        self.assertEqual([item["case_id"] for item in filtered], [review.case_id])

        searched = list_cases(self.conn, actionable_only=False, q=support.case_id)
        self.assertEqual([item["case_id"] for item in searched], [support.case_id])

        completed = set_case_status(
            self.conn,
            review.case_id,
            status="completed",
            actor="admin@example.com",
        )
        self.assertEqual(completed["status"], "completed")

        deleted = delete_case(self.conn, support.case_id)
        self.assertTrue(deleted["deleted"])
        self.assertIsNone(get_case_detail(self.conn, support.case_id))
        remaining = list_cases(self.conn, actionable_only=False)
        self.assertFalse(any(item["case_id"] == support.case_id for item in remaining))


class ConnectorRetryTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory()
        db_path = Path(cls._tmpdir.name) / "crm.db"
        mock_server.ROLE = "crm"
        mock_server.DB_PATH = db_path
        mock_server.CONN = None
        mock_server._fail_once.clear()
        mock_server.get_conn()
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), mock_server.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.httpd.shutdown()
        cls.httpd.server_close()
        if mock_server.CONN is not None:
            mock_server.CONN.close()
            mock_server.CONN = None
        cls._tmpdir.cleanup()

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
        os.environ["CRM_URL"] = f"http://127.0.0.1:{self.port}"
        os.environ.pop("HELPDESK_URL", None)

    def tearDown(self) -> None:
        self.conn.close()
        self._tmpdir.cleanup()
        os.environ.pop("CRM_URL", None)

    def test_retry_after_lost_ack_single_remote_record(self) -> None:
        result = submit_turn(
            self.conn,
            self.faqs,
            "Book a demo",
            budget=10000,
            company_size=50,
            urgency="now",
            contact="buyer@example.com",
            simulate_lost_ack=True,
        )
        self.assertEqual(result.destination, "crm")
        self.assertTrue(result.receipt["acknowledged"])
        self.assertEqual(result.receipt["attempt"], 2)

        import urllib.request

        with urllib.request.urlopen(
            f"http://127.0.0.1:{self.port}/records/{result.case_id}",
            timeout=5,
        ) as resp:
            remote = json.loads(resp.read().decode("utf-8"))
        self.assertEqual(remote["remote_id"], f"crm-{result.case_id}")

        with urllib.request.urlopen(
            f"http://127.0.0.1:{self.port}/records",
            timeout=5,
        ) as resp:
            listing = json.loads(resp.read().decode("utf-8"))
        matches = [r for r in listing["records"] if r["inquiry_id"] == result.case_id]
        self.assertEqual(len(matches), 1)

        receipts = get_case_detail(self.conn, result.case_id)["receipts"]
        self.assertGreaterEqual(len(receipts), 2)
        self.assertEqual(receipts[0]["status"], "failed")
        self.assertEqual(receipts[-1]["status"], "acknowledged")


class AuthApiTestCase(unittest.TestCase):
    def test_admin_token_gate(self) -> None:
        from smartroute import api as api_module

        previous = api_module.ADMIN_TOKEN
        api_module.ADMIN_TOKEN = "secret-token"
        handler = api_module.SmartRouteHandler
        # Build a minimal request-like check via the helper on a throwaway instance.
        class Dummy(handler):  # type: ignore[valid-type,misc]
            def __init__(self) -> None:
                self.headers = {}

        try:
            denied = Dummy()
            denied.headers = {"X-Admin-Token": "wrong"}
            self.assertFalse(denied._authorized())
            allowed = Dummy()
            allowed.headers = {"X-Admin-Token": "secret-token"}
            self.assertTrue(allowed._authorized())
        finally:
            api_module.ADMIN_TOKEN = previous


if __name__ == "__main__":
    unittest.main(verbosity=2)
