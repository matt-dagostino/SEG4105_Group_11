#!/usr/bin/env python3
"""Idempotent seed via the app public API (or local pipeline fallback)."""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def wait_for_app(url: str, timeout_s: float = 90.0) -> None:
    deadline = time.time() + timeout_s
    last_error = ""
    while time.time() < deadline:
        try:
            with urlopen(Request(f"{url}/health", method="GET"), timeout=2) as resp:
                if resp.status == 200:
                    print(f"App ready at {url}")
                    return
        except (URLError, OSError) as exc:
            last_error = str(exc)
            time.sleep(1)
    raise SystemExit(f"Timed out waiting for {url}: {last_error}")


def seed_via_api(app_url: str) -> int:
    wait_for_app(app_url)
    body = json.dumps({"use_fixtures": True}).encode("utf-8")
    req = Request(
        f"{app_url}/batch",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(req, timeout=30) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"Seed failed ({exc.code}): {detail}") from exc

    print(json.dumps(payload, indent=2))
    print(f"Seeded {payload.get('processed', 0)} inquiries via {app_url}/batch", file=sys.stderr)
    return 0


def seed_local() -> int:
    from smartroute.pipeline import format_report, run_fixtures

    db_path = os.environ.get("DATABASE_PATH", "data/smartroute.db")
    fixtures = os.environ.get("FIXTURES_PATH", "data/fixtures.json")
    faq = os.environ.get("FAQ_PATH", "data/faq_seed.json")
    db = Path(db_path)
    if db.exists():
        db.unlink()
    cases = run_fixtures(db_path=db_path, fixtures_path=fixtures, faq_path=faq)
    print(format_report(cases), end="")
    print(f"Seeded {len(cases)} inquiries into {db_path}", file=sys.stderr)
    return 0


def main() -> int:
    app_url = os.environ.get("APP_URL", "").rstrip("/")
    if app_url:
        return seed_via_api(app_url)
    return seed_local()


if __name__ == "__main__":
    raise SystemExit(main())
