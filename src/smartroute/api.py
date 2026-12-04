"""
Public HTTP entry point for SmartRoute AI.

Preserves Phase 2 batch ETL routes and adds multi-turn chat, admin override,
static UI, and provider-mode visibility. Default demo is keyless (PROVIDER_MODE=mock).
"""

from __future__ import annotations

import json
import mimetypes
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

from smartroute import __version__
from smartroute.cases import (
    add_case_reply,
    delete_case,
    get_case_detail,
    list_cases,
    override_route,
    performance_report,
    set_case_status,
    submit_turn,
)
from smartroute.db import DEFAULT_DB_PATH, connect, migrate
from smartroute.integrations.provider import active_provider_mode
from smartroute.knowledge import delete_faq, list_faqs, load_faqs_from_db, upsert_faq
from smartroute.pipeline import (
    PipelineError,
    consume,
    format_report,
    get_case,
    load_faq_seed,
    load_fixtures,
    parse_raw_inquiry,
    process_batch,
    seed_faqs,
)
from smartroute.redact import redact_text

HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8080"))
FIXTURES_PATH = Path(os.environ.get("FIXTURES_PATH", "data/fixtures.json"))
FAQ_PATH = Path(os.environ.get("FAQ_PATH", "data/faq_seed.json"))
DB_PATH = Path(os.environ.get("DATABASE_PATH", str(DEFAULT_DB_PATH)))
ADMIN_TOKEN = os.environ.get("ADMIN_TOKEN", "smartroute-admin-demo")
DEMO_OPEN_CASE_READ = (
    os.environ.get("DEMO_OPEN_CASE_READ", "true").strip().lower() in {"1", "true", "yes"}
)
STATIC_DIR = Path(__file__).resolve().parent / "static"


class AppState:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.conn = connect(DB_PATH, check_same_thread=False)
        migrate(self.conn)
        seed = load_faq_seed(FAQ_PATH)
        seed_faqs(self.conn, seed)
        self.faqs = load_faqs_from_db(self.conn)

    def refresh_faqs(self) -> None:
        self.faqs = load_faqs_from_db(self.conn)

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
        print(f"[http] {self.address_string()} {redact_text(fmt % args)}")

    def _send(
        self,
        code: int,
        payload: dict[str, Any] | str | bytes,
        content_type: str = "application/json",
    ) -> None:
        if isinstance(payload, bytes):
            data = payload
        elif isinstance(payload, str):
            data = payload.encode("utf-8")
        else:
            data = json.dumps(payload, indent=2).encode("utf-8")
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

    def _authorized(self) -> bool:
        provided = self.headers.get("X-Admin-Token", "")
        return bool(ADMIN_TOKEN) and provided == ADMIN_TOKEN

    def _can_read_cases(self) -> bool:
        """Demo Compose enables password-free case list/detail reads."""
        return DEMO_OPEN_CASE_READ or self._authorized()

    def _case_filters(self, parsed) -> dict[str, str | None]:
        query = parse_qs(parsed.query)
        def first(name: str) -> str | None:
            values = query.get(name) or []
            value = (values[0] if values else "").strip()
            return value or None
        return {
            "status": first("status"),
            "destination": first("destination"),
            "q": first("q"),
        }

    def _serve_static(self, relative: str) -> None:
        target = (STATIC_DIR / relative).resolve()
        if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
            self._send(404, {"error": "not found"})
            return
        content_type = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        self._send(200, target.read_bytes(), content_type=content_type)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        state = get_state()

        if path in ("/", "/ui"):
            self._serve_static("customer.html")
            return
        if path == "/cases":
            self._serve_static("cases.html")
            return
        if path == "/admin":
            self._serve_static("cases.html")
            return
        if path == "/knowledge":
            self._serve_static("knowledge.html")
            return
        if path.startswith("/static/"):
            self._serve_static(path[len("/static/") :])
            return

        if path == "/health":
            self._send(
                200,
                {
                    "service": "SmartRoute AI",
                    "version": __version__,
                    "status": "ok",
                    "database": str(DB_PATH),
                    "provider_mode": active_provider_mode(),
                    "mock_llm": active_provider_mode() == "mock",
                    "admin_auth": "X-Admin-Token",
                    "demo_open_case_read": DEMO_OPEN_CASE_READ,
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
                detail = get_case_detail(state.conn, inquiry_id)
                if detail is None:
                    case = get_case(state.conn, inquiry_id)
                else:
                    case = None
            if detail is not None:
                self._send(200, detail)
                return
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

        # Phase 2 proposed contract: GET /cases/{id} → state + receipt
        if path.startswith("/cases/") and not path.startswith("/cases/static"):
            case_id = path.split("/", 2)[2]
            if not self._can_read_cases():
                self._send(403, {"error": "unauthorized"})
                return
            with state.lock:
                detail = get_case_detail(state.conn, case_id)
            if detail is None:
                self._send(404, {"error": "case not found"})
                return
            self._send(200, detail)
            return

        if path == "/api/admin/report":
            if not self._can_read_cases():
                self._send(403, {"error": "unauthorized"})
                return
            with state.lock:
                report = performance_report(state.conn)
            self._send(200, report)
            return

        if path == "/api/cases":
            if not self._can_read_cases():
                self._send(403, {"error": "unauthorized"})
                return
            filters = self._case_filters(parsed)
            with state.lock:
                cases = list_cases(state.conn, actionable_only=True, **filters)
            self._send(200, {"cases": cases, "demo_open_case_read": DEMO_OPEN_CASE_READ})
            return

        if path.startswith("/api/cases/"):
            if not self._can_read_cases():
                self._send(403, {"error": "unauthorized"})
                return
            case_id = path.split("/", 3)[3]
            with state.lock:
                detail = get_case_detail(state.conn, case_id)
            if detail is None:
                self._send(404, {"error": "case not found"})
                return
            self._send(200, detail)
            return

        if path == "/api/admin/cases":
            if not self._can_read_cases():
                self._send(403, {"error": "unauthorized"})
                return
            filters = self._case_filters(parsed)
            with state.lock:
                cases = list_cases(state.conn, actionable_only=False, **filters)
            self._send(200, {"cases": cases})
            return

        if path.startswith("/api/admin/cases/"):
            # Reads may be open in demo; writes stay token-gated in POST/DELETE.
            if not self._can_read_cases():
                self._send(403, {"error": "unauthorized"})
                return
            case_id = path.split("/", 4)[4]
            with state.lock:
                detail = get_case_detail(state.conn, case_id)
            if detail is None:
                self._send(404, {"error": "case not found"})
                return
            self._send(200, detail)
            return

        if path == "/api/admin/faqs":
            if not self._can_read_cases():
                self._send(403, {"error": "unauthorized"})
                return
            with state.lock:
                faqs = list_faqs(state.conn)
            self._send(200, {"faqs": faqs, "count": len(faqs)})
            return

        self._send(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path.rstrip("/") or "/"
        state = get_state()

        try:
            if path == "/api/chat":
                payload = self._read_json()
                with state.lock:
                    result = submit_turn(
                        state.conn,
                        state.faqs,
                        message=str(payload.get("message") or ""),
                        case_id=payload.get("case_id"),
                        budget=payload.get("budget"),
                        company_size=payload.get("company_size"),
                        urgency=payload.get("urgency"),
                        contact=payload.get("contact"),
                        simulate_lost_ack=bool(payload.get("simulate_lost_ack")),
                    )
                self._send(
                    200,
                    {
                        "case_id": result.case_id,
                        "intent": result.intent,
                        "status": result.status,
                        "reply": result.reply,
                        "faq_id": result.faq_id,
                        "source": result.source,
                        "destination": result.destination,
                        "missing_fields": result.missing_fields,
                        "receipt": result.receipt,
                        "provider_mode": result.provider_mode,
                        "routing_reason": result.routing_reason,
                    },
                )
                return

            if path.startswith("/api/admin/cases/") and path.endswith("/override"):
                if not self._authorized():
                    self._send(403, {"error": "unauthorized"})
                    return
                case_id = path.split("/")[4]
                payload = self._read_json()
                new_destination = str(payload.get("new_destination") or "").strip()
                reason = str(payload.get("reason") or "").strip()
                actor = str(payload.get("actor") or "admin").strip()
                if new_destination not in {"crm", "helpdesk", "review_queue"} or not reason:
                    self._send(400, {"error": "new_destination and reason required"})
                    return
                with state.lock:
                    result = override_route(
                        state.conn,
                        case_id,
                        actor=actor,
                        new_destination=new_destination,  # type: ignore[arg-type]
                        reason=reason,
                    )
                self._send(200, result)
                return

            if path.startswith("/api/admin/cases/") and path.endswith("/status"):
                if not self._authorized():
                    self._send(403, {"error": "unauthorized"})
                    return
                case_id = path.split("/")[4]
                payload = self._read_json()
                status = str(payload.get("status") or "").strip().lower()
                actor = str(payload.get("actor") or "admin").strip() or "admin"
                with state.lock:
                    result = set_case_status(
                        state.conn,
                        case_id,
                        status=status,
                        actor=actor,
                    )
                self._send(200, result)
                return

            if path.startswith("/api/admin/cases/") and path.endswith("/reply"):
                if not self._authorized():
                    self._send(403, {"error": "unauthorized"})
                    return
                case_id = path.split("/")[4]
                payload = self._read_json()
                message = str(payload.get("message") or "").strip()
                actor = str(payload.get("actor") or "admin").strip() or "admin"
                if not message:
                    self._send(400, {"error": "message required"})
                    return
                with state.lock:
                    result = add_case_reply(
                        state.conn,
                        case_id,
                        message=message,
                        actor=actor,
                    )
                self._send(200, result)
                return

            if path == "/api/admin/faqs":
                if not self._authorized():
                    self._send(403, {"error": "unauthorized"})
                    return
                payload = self._read_json()
                with state.lock:
                    result = upsert_faq(
                        state.conn,
                        faq_id=payload.get("faq_id"),
                        title=str(payload.get("title") or ""),
                        phrase=str(payload.get("phrase") or ""),
                        answer=str(payload.get("answer") or ""),
                        paraphrases=payload.get("paraphrases") or [],
                        exclude=payload.get("exclude") or [],
                    )
                    state.refresh_faqs()
                self._send(200, result)
                return

            if path == "/inquiries":
                # Phase 2 Figure 6 contract + interactive handoff:
                # {"client_message_id":"demo-42","message":"..."} → 202 pending + status URL
                # FAQ hits return 200 with grounded answer; blank message → 400.
                payload = self._read_json()
                message = str(payload.get("message") or "").strip()
                if not message:
                    self._send(400, {"error": "message required"})
                    return
                client_id = str(
                    payload.get("client_message_id")
                    or payload.get("id")
                    or ""
                ).strip() or None
                interactive = bool(payload.get("interactive")) or (
                    "client_message_id" in payload and "id" not in payload
                )
                if interactive or client_id is None:
                    with state.lock:
                        result = submit_turn(
                            state.conn,
                            state.faqs,
                            message=message,
                            case_id=client_id,
                            budget=payload.get("budget"),
                            company_size=payload.get("company_size"),
                            urgency=payload.get("urgency"),
                            contact=payload.get("contact"),
                            simulate_lost_ack=bool(payload.get("simulate_lost_ack")),
                        )
                    case_id = result.case_id
                    if result.status == "answered":
                        self._send(
                            200,
                            {
                                "case_id": case_id,
                                "status": "answered",
                                "intent": result.intent,
                                "faq_id": result.faq_id,
                                "answer": result.reply,
                                "source": result.source,
                                "destination": None,
                            },
                        )
                        return
                    if case_id is None:
                        self._send(500, {"error": "handoff missing case_id"})
                        return
                    status_url = f"/cases/{case_id}"
                    self._send(
                        202,
                        {
                            "case_id": case_id,
                            "status": "pending",
                            "intent": result.intent,
                            "destination": result.destination,
                            "status_url": status_url,
                            "receipt": result.receipt,
                            "routing_reason": result.routing_reason,
                            "missing_fields": result.missing_fields,
                        },
                    )
                    return

                # Batch ETL path (stable fixture ids Q01–Q06)
                raw = parse_raw_inquiry(
                    {
                        "id": client_id,
                        "message": message,
                        "budget": payload.get("budget"),
                        "company_size": payload.get("company_size"),
                        "urgency": payload.get("urgency"),
                        "contact": payload.get("contact"),
                    }
                )
                with state.lock:
                    routed = process_batch(state.conn, [raw], state.faqs)[0]
                    case = get_case(state.conn, routed.inquiry_id)
                body = {
                    "inquiry_id": case.inquiry_id if case else routed.inquiry_id,
                    "case_id": case.inquiry_id if case else routed.inquiry_id,
                    "intent": case.intent if case else routed.intent,
                    "faq_id": case.faq_id if case else routed.faq_id,
                    "answer": case.answer if case else routed.answer,
                    "destination": case.destination if case else routed.destination,
                    "status": "answered"
                    if (case and case.faq_id)
                    else ("pending" if (case and case.destination) else "answered"),
                }
                if body["destination"]:
                    body["status_url"] = f"/cases/{body['case_id']}"
                    self._send(202, body)
                else:
                    self._send(200, body)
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
        except KeyError:
            self._send(404, {"error": "case not found"})
            return
        except ValueError as exc:
            self._send(400, {"error": str(exc)})
            return
        except json.JSONDecodeError:
            self._send(400, {"error": "invalid JSON"})
            return
        except Exception as exc:  # noqa: BLE001
            self._send(500, {"error": str(exc)})
            return

        self._send(404, {"error": "not found"})

    def do_DELETE(self) -> None:  # noqa: N802
        path = urlparse(self.path).path.rstrip("/") or "/"
        state = get_state()

        try:
            if path.startswith("/api/admin/cases/"):
                if not self._authorized():
                    self._send(403, {"error": "unauthorized"})
                    return
                parts = [part for part in path.split("/") if part]
                # api admin cases {id}
                if len(parts) != 4:
                    self._send(404, {"error": "not found"})
                    return
                case_id = parts[3]
                with state.lock:
                    result = delete_case(state.conn, case_id)
                self._send(200, result)
                return

            if path.startswith("/api/admin/faqs/"):
                if not self._authorized():
                    self._send(403, {"error": "unauthorized"})
                    return
                parts = [part for part in path.split("/") if part]
                # api admin faqs {id}
                if len(parts) != 4:
                    self._send(404, {"error": "not found"})
                    return
                faq_id = parts[3]
                with state.lock:
                    result = delete_faq(state.conn, faq_id)
                    state.refresh_faqs()
                self._send(200, result)
                return
        except KeyError:
            self._send(404, {"error": "not found"})
            return
        except Exception as exc:  # noqa: BLE001
            self._send(500, {"error": str(exc)})
            return

        self._send(404, {"error": "not found"})


def main() -> None:
    get_state()
    server = ThreadingHTTPServer((HOST, PORT), SmartRouteHandler)
    print(
        f"SmartRoute AI listening on {HOST}:{PORT} "
        f"(db={DB_PATH}, provider={active_provider_mode()})"
    )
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
