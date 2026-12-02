"""
LLM / retrieval provider boundary.

Default PROVIDER_MODE=mock is deterministic and keyless.
PROVIDER_MODE=openai uses OPENAI_API_KEY when configured; otherwise falls back to mock.
"""

from __future__ import annotations

import json
import os
import re
import urllib.request
from dataclasses import dataclass
from typing import Optional, Sequence

from smartroute.integrations.mock_llm import classify_intent
from smartroute.models import FaqEntry, Intent
from smartroute.routing import match_faq


def active_provider_mode() -> str:
    mode = (os.environ.get("PROVIDER_MODE") or "mock").strip().lower()
    if mode == "openai" and not (os.environ.get("OPENAI_API_KEY") or "").strip():
        return "mock"
    if mode not in {"mock", "openai"}:
        return "mock"
    return mode


@dataclass(frozen=True)
class ClassificationResult:
    intent: Intent
    faq: Optional[FaqEntry]
    provider_mode: str
    notes: str = ""


def classify_and_retrieve(message: str, faqs: Sequence[FaqEntry]) -> ClassificationResult:
    mode = active_provider_mode()
    faq = match_faq(message, faqs)
    if faq is not None:
        return ClassificationResult(
            intent="support",
            faq=faq,
            provider_mode=mode,
            notes="grounded_faq",
        )

    if mode == "openai":
        try:
            intent = _openai_classify(message)
            return ClassificationResult(
                intent=intent,
                faq=None,
                provider_mode="openai",
                notes="openai_classify",
            )
        except Exception as exc:  # noqa: BLE001 - fall back for demo resilience
            return ClassificationResult(
                intent=classify_intent(message),
                faq=None,
                provider_mode="mock",
                notes=f"openai_fallback:{exc.__class__.__name__}",
            )

    return ClassificationResult(
        intent=classify_intent(message),
        faq=None,
        provider_mode="mock",
        notes="mock_classify",
    )


def _openai_classify(message: str) -> Intent:
    api_key = os.environ["OPENAI_API_KEY"].strip()
    model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    payload = {
        "model": model,
        "temperature": 0,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Classify the customer message as exactly one of: "
                    "support, sales, review. "
                    "review means ambiguous or mixed. Reply with only that word."
                ),
            },
            {"role": "user", "content": message},
        ],
    }
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    text = body["choices"][0]["message"]["content"].strip().lower()
    match = re.search(r"\b(support|sales|review)\b", text)
    if not match:
        return "review"
    return match.group(1)  # type: ignore[return-value]
