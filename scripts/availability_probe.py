#!/usr/bin/env python3
"""
Phase 2 availability probe helper.

Records UTC time, status code, elapsed milliseconds and success for each request.
A 2xx response counts as success. Includes a controlled loopback stub that returns
HTTP 503 on request four so reviewers can see 9/10 successes (90%) on a perturbed
stub — the production target remains ≥99.5% per SmartRoute endpoint.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from typing import Any


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def probe_once(url: str, timeout: float = 2.0) -> dict[str, Any]:
    started = time.perf_counter()
    record: dict[str, Any] = {
        "utc": utc_now(),
        "url": url,
        "status_code": None,
        "elapsed_ms": None,
        "success": False,
        "error": None,
    }
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            record["status_code"] = int(resp.status)
            record["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 2)
            record["success"] = 200 <= resp.status < 300
    except urllib.error.HTTPError as exc:
        record["status_code"] = int(exc.code)
        record["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 2)
        record["success"] = False
        record["error"] = f"HTTPError:{exc.code}"
    except Exception as exc:  # noqa: BLE001
        record["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 2)
        record["success"] = False
        record["error"] = f"{exc.__class__.__name__}:{exc}"
    return record


class PerturbedStub(BaseHTTPRequestHandler):
    hits = 0

    def log_message(self, fmt: str, *args: Any) -> None:  # noqa: A003
        return

    def do_GET(self) -> None:  # noqa: N802
        PerturbedStub.hits += 1
        if PerturbedStub.hits == 4:
            self.send_response(503)
            self.end_headers()
            self.wfile.write(b'{"error":"injected_failure"}')
            return
        body = b'{"status":"ok"}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def run_stub_demo(count: int = 10) -> list[dict[str, Any]]:
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), PerturbedStub)
    port = httpd.server_address[1]
    thread = Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{port}/health"
        return [probe_once(url) for _ in range(count)]
    finally:
        httpd.shutdown()
        httpd.server_close()


def main() -> int:
    parser = argparse.ArgumentParser(description="SmartRoute availability probe")
    parser.add_argument(
        "--url",
        action="append",
        dest="urls",
        help="Endpoint URL to probe (repeatable). Omit for the Phase 2 stub demo.",
    )
    parser.add_argument("--count", type=int, default=10, help="Probes per URL")
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("evidence/availability_probe.txt"),
        help="Output path",
    )
    args = parser.parse_args()

    lines: list[str] = []
    if not args.urls:
        records = run_stub_demo(args.count)
        successes = sum(1 for row in records if row["success"])
        lines.append("Phase 2 controlled stub (inject HTTP 503 on request 4)")
        lines.append(f"successes={successes}/{len(records)} ({100 * successes / len(records):.1f}%)")
        lines.append("Note: 90% measures the deliberately perturbed stub; target remains >=99.5%.")
        for row in records:
            lines.append(json.dumps(row, sort_keys=True))
    else:
        for url in args.urls:
            records = [probe_once(url) for _ in range(args.count)]
            successes = sum(1 for row in records if row["success"])
            lines.append(f"url={url} successes={successes}/{len(records)}")
            for row in records:
                lines.append(json.dumps(row, sort_keys=True))

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(args.out.read_text(encoding="utf-8"), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
