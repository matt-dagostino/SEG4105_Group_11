#!/usr/bin/env python3
"""Verify FAQ answer-or-case demo flows against a running Compose app."""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080"


def call(method: str, path: str, body=None, headers=None):
    data = None if body is None else json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        f"{BASE}{path}",
        data=data,
        method=method,
        headers=headers or {},
    )
    if body is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read().decode("utf-8")
            payload = json.loads(raw) if raw[:1] in "{[" else raw
            return resp.status, payload
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            payload = raw
        return exc.code, payload


def main() -> int:
    lines: list[str] = []
    code, health = call("GET", "/health")
    lines.append(
        f"health {code} provider={health.get('provider_mode')} "
        f"open_read={health.get('demo_open_case_read')}"
    )

    code, exact = call("POST", "/api/chat", {"message": "How do I reset my password?"})
    lines.append(
        f"exact {code} status={exact.get('status')} case={exact.get('case_id')} "
        f"source={exact.get('source')}"
    )

    code, paraphrase = call("POST", "/api/chat", {"message": "I forgot my password"})
    lines.append(
        f"paraphrase {code} status={paraphrase.get('status')} "
        f"source={paraphrase.get('source')} case={paraphrase.get('case_id')}"
    )

    bulk_msg = "Can an admin reset passwords for everyone in bulk?"
    code, bulk = call("POST", "/api/chat", {"message": bulk_msg})
    lines.append(
        f"bulk {code} status={bulk.get('status')} case={bulk.get('case_id')} "
        f"dest={bulk.get('destination')}"
    )
    case_id = bulk.get("case_id")

    code, retry = call("POST", "/api/chat", {"message": bulk_msg})
    lines.append(f"retry {code} case={retry.get('case_id')} same={retry.get('case_id') == case_id}")

    code, cases = call("GET", "/api/cases")
    lines.append(f"cases_list {code} count={len(cases.get('cases', []))}")

    code, detail = call("GET", f"/api/cases/{case_id}")
    lines.append(
        f"case_detail {code} status={detail.get('status')} "
        f"reason={detail.get('routing_reason')}"
    )

    code, ui = call("GET", "/cases")
    lines.append(f"cases_ui {code} html={isinstance(ui, str) and 'Cases' in ui}")

    # Preserve sales path smoke
    code, sales = call("POST", "/api/chat", {"message": "Book a demo for our team"})
    lead = sales.get("case_id")
    for msg in (
        "budget 25000",
        "company size 40",
        "urgency this week",
        "contact sales.demo@example.com",
    ):
        code, sales = call("POST", "/api/chat", {"case_id": lead, "message": msg})
    lines.append(
        f"sales {code} case={sales.get('case_id')} dest={sales.get('destination')} "
        f"status={sales.get('status')}"
    )

    out = Path("evidence/e2e_faq_demo.txt")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print(f"Wrote {out}")

    checks = [
        exact.get("status") == "answered" and exact.get("case_id") is None,
        paraphrase.get("source") == "Reset your password",
        isinstance(case_id, str) and case_id.startswith("SR-"),
        retry.get("case_id") == case_id,
        code == 200 and sales.get("destination") == "crm",
    ]
    return 0 if all(checks) else 1


if __name__ == "__main__":
    raise SystemExit(main())
