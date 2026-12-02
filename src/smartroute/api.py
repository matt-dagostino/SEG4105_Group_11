"""
Public HTTP entry point for the Phase 2 routing slice.

Replaces the Node placeholder as the container CMD while preserving port 8080.
No provider keys are required; classification uses the mock LLM adapter.
"""

from __future__ import annotations

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from smartroute import __version__
from smartroute.db import DEFAULT_DB_PATH, connect, migrate
from smartroute.pipeline import (
    PipelineError,
    format_report,
    get_case,
    load_faq_seed,
    load_fixtures,
    parse_raw_inquiry,
    process_batch,
    consume,
    seed_faqs,
)

HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8080"))
FIXTURES_PATH = Path(os.environ.get("FIXTURES_PATH", "data/fixtures.json"))
FAQ_PATH = Path(os.environ.get("FAQ_PATH", "data/faq_seed.json"))
DB_PATH = Path(os.environ.get("DATABASE_PATH", str(DEFAULT_DB_PATH)))


class AppState:
    def __init__(self) -> None:
        # ThreadingHTTPServer serves requests on worker threads.
        self.lock = threading.RLock()
        self.conn = connect(DB_PATH, check_same_thread=False)
        migrate(self.conn)
        self.faqs = load_faq_seed(FAQ_PATH)
        seed_faqs(self.conn, self.faqs)

    def close(self) -> None:
        with self.lock:
            self.conn.close()


STATE: AppState | None = None


def get_state() -> AppState:
    global STATE
    if STATE is None:
        STATE = AppState()
    return STATE


class SmartRouteHandler(BaseHTTPRequestHandler):
    server_version = f"SmartRouteAI/{__version__}"

    def log_message(self, fmt: str, *args: Any) -> None:
        print(f"[http] {self.address_string()} {fmt % args}")

    def _send(self, code: int, payload: dict[str, Any] | str, content_type: str = "application/json") -> None:
        body = payload if isinstance(payload, str) else json.dumps(payload, indent=2)
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", f"{content_type}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length else b"{}"
        if not raw:
            return {}
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path.rstrip("/") or "/"
        state = get_state()

        if path in ("/", "/health"):
            self._send(
                200,
                {
                    "service": "SmartRoute AI",
                    "version": __version__,
                    "status": "ok",
                    "database": str(DB_PATH),
                    "mock_llm": True,
                },
            )
            return

        if path == "/report":
            with state.lock:
                report = format_report(consume(state.conn))
            self._send(200, report, content_type="text/plain")
            return

        if path.startswith("/inquiries/"):
            inquiry_id = path.split("/", 2)[2]
            with state.lock:
                case = get_case(state.conn, inquiry_id)
            if case is None:
                self._send(404, {"error": f"inquiry {inquiry_id} not found"})
                return
            self._send(
                200,
                {
                    "inquiry_id": case.inquiry_id,
                    "intent": case.intent,
                    "faq_id": case.faq_id,
                    "answer": case.answer,
                    "destination": case.destination,
                },
            )
            return

        self._send(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path.rstrip("/") or "/"
        state = get_state()

        try:
            if path == "/inquiries":
                payload = self._read_json()
                raw = parse_raw_inquiry(payload)
                with state.lock:
                    routed = process_batch(state.conn, [raw], state.faqs)[0]
                    case = get_case(state.conn, routed.inquiry_id)
                self._send(
                    200,
                    {
                        "inquiry_id": case.inquiry_id if case else routed.inquiry_id,
                        "intent": case.intent if case else routed.intent,
                        "faq_id": case.faq_id if case else routed.faq_id,
                        "answer": case.answer if case else routed.answer,
                        "destination": case.destination if case else routed.destination,
                    },
                )
                return

            if path == "/batch":
                payload = self._read_json()
                if payload.get("use_fixtures"):
                    raw_items = load_fixtures(FIXTURES_PATH)
                else:
                    raw_items = [parse_raw_inquiry(item) for item in payload.get("inquiries", [])]
                with state.lock:
                    routed = process_batch(state.conn, raw_items, state.faqs)
                    cases = consume(state.conn)
                self._send(
                    200,
                    {
                        "processed": len(routed),
                        "cases": [
                            {
                                "inquiry_id": c.inquiry_id,
                                "intent": c.intent,
                                "faq_id": c.faq_id,
                                "answer": c.answer,
                                "destination": c.destination,
                            }
                            for c in cases
                        ],
                    },
                )
                return
        except PipelineError as exc:
            self._send(400, {"error": str(exc)})
            return
        except json.JSONDecodeError:
            self._send(400, {"error": "invalid JSON"})
            return
        except Exception as exc:  # noqa: BLE001 - surface unexpected failures to client
            self._send(500, {"error": str(exc)})
            return

        self._send(404, {"error": "not found"})


def main() -> None:
    get_state()
    server = ThreadingHTTPServer((HOST, PORT), SmartRouteHandler)
    print(f"SmartRoute AI listening on {HOST}:{PORT} (db={DB_PATH})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Shutting down")
    finally:
        server.server_close()
        if STATE is not None:
            STATE.close()


if __name__ == "__main__":
    main()
