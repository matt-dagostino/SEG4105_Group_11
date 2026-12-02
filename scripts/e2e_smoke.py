#!/usr/bin/env python3
"""Smoke the chat/admin flows against a running Compose stack."""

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
    lines.append(f"health {code} provider={health.get('provider_mode')} status={health.get('status')}")
    if code != 200:
        print("\n".join(lines))
        return 1

    code, unsupported = call(
        "POST",
        "/api/chat",
        {"message": "My SSO login keeps failing after the last password reset"},
    )
    lines.append(
        f"unsupported {code} dest={unsupported.get('destination')} "
        f"status={unsupported.get('status')} receipt={unsupported.get('receipt', {}).get('remote_id')}"
    )
    support_case = unsupported["case_id"]

    code, faq = call(
        "POST",
        "/api/chat",
        {"message": "Hi, what is your refund policy for unused seats?"},
    )
    lines.append(f"faq {code} source={faq.get('source')} status={faq.get('status')}")

    code, first = call("POST", "/api/chat", {"message": "Book a demo for our team"})
    lead = first["case_id"]
    turn = first
    for msg in (
        "budget 25000",
        "company size 120",
        "urgency this quarter",
        "contact lead@example.com",
    ):
        code, turn = call("POST", "/api/chat", {"case_id": lead, "message": msg})
    lines.append(
        f"lead_final {code} case={lead} dest={turn.get('destination')} "
        f"status={turn.get('status')} remote={turn.get('receipt', {}).get('remote_id')}"
    )

    code, unauth = call(
        "POST",
        f"/api/admin/cases/{support_case}/override",
        {
            "new_destination": "review_queue",
            "reason": "nope",
            "actor": "intruder",
        },
        {"X-Admin-Token": "wrong"},
    )
    lines.append(f"unauth {code} body={unauth}")

    code, auth = call(
        "POST",
        f"/api/admin/cases/{support_case}/override",
        {
            "new_destination": "review_queue",
            "reason": "VIP takeover",
            "actor": "admin@smartroute.local",
        },
        {"X-Admin-Token": "smartroute-admin-demo"},
    )
    lines.append(
        f"auth {code} prev={auth.get('previous_destination')} new={auth.get('new_destination')}"
    )

    code, detail = call("GET", f"/api/cases/{lead}")
    lines.append(
        f"persisted destination={detail.get('destination')} status={detail.get('status')} "
        f"contact_on_file={detail.get('qualification', {}).get('contact_on_file')}"
    )

    out = Path("evidence/e2e_run.txt")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        "\n".join(lines) + f"\nLEAD={lead}\nSUPPORT={support_case}\n",
        encoding="utf-8",
    )
    print("\n".join(lines))
    print(f"LEAD={lead}")
    print(f"SUPPORT={support_case}")
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
