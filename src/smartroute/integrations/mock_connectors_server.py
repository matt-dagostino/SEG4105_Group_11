"""
Local mock CRM / helpdesk HTTP boundary for Docker demo mode.

Idempotent on inquiry_id: retries return the same remote_id.
Set CONNECTOR_ROLE=crm|helpdesk and PORT.
Header X-Simulate-Lost-Ack: 1 forces a one-time 503 for that inquiry_id.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse

ROLE = (os.environ.get("CONNECTOR_ROLE") or "crm").strip().lower()
HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8091" if ROLE == "crm" else "8092"))
DB_PATH = Path(os.environ.get("CONNECTOR_DB", f"data/mock-{ROLE}.db"))

_lock = threading.RLock()
_fail_once: set[str] = set()
CONN: Optional[sqlite3.Connection] = None


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS records (
            inquiry_id TEXT PRIMARY KEY NOT NULL,
            remote_id TEXT NOT NULL,
            destination TEXT NOT NULL,
            payload_json TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    return conn


def get_conn() -> sqlite3.Connection:
    global CONN
    if CONN is None:
        CONN = _connect()
    return CONN


class Handler(BaseHTTPRequestHandler):
    server_version = f"SmartRouteMock{ROLE.title()}/1.0"

    def log_message(self, fmt: str, *args: Any) -> None:
        print(f"[{ROLE}] {self.address_string()} {fmt % args}")

    def _send(self, code: int, payload: dict[str, Any]) -> None:
        data = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _read_json(self) -> dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length else b"{}"
        return json.loads(raw.decode("utf-8") or "{}")

    def _get_record(self, inquiry_id: str) -> None:
        conn = get_conn()
        with _lock:
            row = conn.execute(
                "SELECT * FROM records WHERE inquiry_id = ?",
                (inquiry_id,),
            ).fetchone()
        if row is None:
            self._send(404, {"error": "not found"})
            return
        self._send(
            200,
            {
                "inquiry_id": row["inquiry_id"],
                "remote_id": row["remote_id"],
                "destination": row["destination"],
                "payload": json.loads(row["payload_json"]),
                "created_at": row["created_at"],
            },
        )

    def _list_records(self) -> None:
        conn = get_conn()
        with _lock:
            rows = conn.execute(
                "SELECT inquiry_id, remote_id, destination, created_at FROM records "
                "ORDER BY created_at"
            ).fetchall()
        self._send(
            200,
            {
                "count": len(rows),
                "records": [dict(row) for row in rows],
            },
        )

    def _upsert_record(self, payload: dict[str, Any]) -> None:
        inquiry_id = str(
            payload.get("inquiry_id")
            or payload.get("case_id")
            or self.headers.get("Idempotency-Key")
            or ""
        ).strip()
        if not inquiry_id:
            self._send(400, {"error": "inquiry_id required"})
            return

        if self.headers.get("X-Simulate-Lost-Ack") == "1":
            with _lock:
                if inquiry_id not in _fail_once:
                    _fail_once.add(inquiry_id)
                    self._send(
                        503,
                        {
                            "error": "simulated_lost_acknowledgement",
                            "inquiry_id": inquiry_id,
                        },
                    )
                    return

        destination = str(payload.get("destination") or ROLE)
        body = payload.get("payload") or {
            "question": payload.get("question"),
            "escalation_reason": payload.get("escalation_reason"),
        }
        remote_id = f"{ROLE}-{inquiry_id}"
        conn = get_conn()

        with _lock:
            existing = conn.execute(
                "SELECT remote_id FROM records WHERE inquiry_id = ?",
                (inquiry_id,),
            ).fetchone()
            if existing:
                remote_id = existing["remote_id"]
            else:
                conn.execute(
                    "INSERT INTO records(inquiry_id, remote_id, destination, payload_json) "
                    "VALUES (?, ?, ?, ?)",
                    (inquiry_id, remote_id, destination, json.dumps(body)),
                )
                conn.commit()

        self._send(
            200,
            {
                "inquiry_id": inquiry_id,
                "remote_id": remote_id,
                "status": "acknowledged",
                "acknowledged": True,
                "detail": "upsert_ok",
                "role": ROLE,
            },
        )

    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path.rstrip("/") or "/"
        if path == "/health":
            self._send(200, {"service": f"mock-{ROLE}", "status": "ok"})
            return
        if path.startswith("/records/"):
            self._get_record(path.split("/", 2)[2])
            return
        if path.startswith("/tickets/"):
            self._get_record(path.split("/", 2)[2])
            return
        if path in ("/records", "/tickets"):
            self._list_records()
            return
        self._send(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path.rstrip("/") or "/"
        # Phase 2: helpdesk POST /tickets; CRM POST /records (both accepted).
        if path not in ("/records", "/tickets"):
            self._send(404, {"error": "not found"})
            return
        self._upsert_record(self._read_json())


def main() -> None:
    get_conn()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"mock-{ROLE} listening on {HOST}:{PORT} db={DB_PATH}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("shutting down")
    finally:
        server.server_close()
        if CONN is not None:
            CONN.close()


if __name__ == "__main__":
    main()
