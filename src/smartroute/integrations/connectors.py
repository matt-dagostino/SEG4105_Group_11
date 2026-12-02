"""
Outbound CRM / helpdesk HTTP connectors.

Demo mode posts to local mock services. When URLs are unset, falls back to the
in-process acknowledgement helper (Phase 2 batch path stays offline-capable).
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Optional

from smartroute.integrations.mock_dispatch import acknowledge
from smartroute.models import Destination


@dataclass(frozen=True)
class RemoteReceipt:
    inquiry_id: str
    destination: Destination
    status: str
    acknowledged: bool
    remote_id: Optional[str] = None
    detail: str = ""
    attempt: int = 1


def crm_base_url() -> str:
    return (os.environ.get("CRM_URL") or "").rstrip("/")


def helpdesk_base_url() -> str:
    return (os.environ.get("HELPDESK_URL") or "").rstrip("/")


def _post_json(
    url: str,
    payload: dict[str, Any],
    *,
    fail_once: bool = False,
) -> dict[str, Any]:
    headers = {"Content-Type": "application/json"}
    if fail_once:
        headers["X-Simulate-Lost-Ack"] = "1"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def dispatch_remote(
    inquiry_id: str,
    destination: Destination,
    payload: dict[str, Any],
    *,
    attempt: int = 1,
    simulate_lost_ack: bool = False,
) -> RemoteReceipt:
    """
    Send a handoff. Idempotent on inquiry_id at the mock boundary so a retry
    after a lost acknowledgement yields a single remote record.
    """
    if destination == "review_queue":
        local = acknowledge(inquiry_id, destination)
        return RemoteReceipt(
            inquiry_id=inquiry_id,
            destination=destination,
            status=local.status,
            acknowledged=local.acknowledged,
            remote_id=f"review-{inquiry_id}",
            detail="internal_review_queue",
            attempt=attempt,
        )

    base = crm_base_url() if destination == "crm" else helpdesk_base_url()
    if not base:
        local = acknowledge(inquiry_id, destination)
        return RemoteReceipt(
            inquiry_id=inquiry_id,
            destination=destination,
            status=local.status,
            acknowledged=local.acknowledged,
            remote_id=f"local-{destination}-{inquiry_id}",
            detail="local_fallback",
            attempt=attempt,
        )

    url = f"{base}/records"
    body = {
        "inquiry_id": inquiry_id,
        "destination": destination,
        "payload": payload,
    }
    try:
        response = _post_json(url, body, fail_once=simulate_lost_ack and attempt == 1)
        return RemoteReceipt(
            inquiry_id=inquiry_id,
            destination=destination,
            status=str(response.get("status", "acknowledged")),
            acknowledged=bool(response.get("acknowledged", True)),
            remote_id=str(response.get("remote_id")),
            detail=str(response.get("detail", "ok")),
            attempt=attempt,
        )
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        return RemoteReceipt(
            inquiry_id=inquiry_id,
            destination=destination,
            status="failed",
            acknowledged=False,
            remote_id=None,
            detail=f"http_{exc.code}:{detail[:200]}",
            attempt=attempt,
        )
    except Exception as exc:  # noqa: BLE001
        return RemoteReceipt(
            inquiry_id=inquiry_id,
            destination=destination,
            status="failed",
            acknowledged=False,
            remote_id=None,
            detail=f"{exc.__class__.__name__}:{exc}",
            attempt=attempt,
        )


def fetch_remote_record(destination: Destination, inquiry_id: str) -> Optional[dict[str, Any]]:
    base = crm_base_url() if destination == "crm" else helpdesk_base_url()
    if not base or destination == "review_queue":
        return None
    req = urllib.request.Request(f"{base}/records/{inquiry_id}", method="GET")
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:  # noqa: BLE001
        return None
