"""
LLM / retrieval provider boundary.

Default PROVIDER_MODE=mock is deterministic and keyless.
PROVIDER_MODE=openai uses OPENAI_API_KEY when configured.
PROVIDER_MODE=gemini uses GEMINI_API_KEY (and GEMINI_API_URL or GEMENI_API_URL).
Missing keys fall back to mock.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Sequence

from smartroute.integrations.mock_llm import (
    SALES_PATTERNS,
    SUPPORT_PATTERNS,
    _has_match,
    classify_intent,
)
from smartroute.models import FaqEntry, Intent
from smartroute.routing import match_faq

_CLASSIFY_SYSTEM = (
    "Classify the customer message as exactly one of: support, sales, review. "
    "sales: buying, pricing, a demo, a quote, or product interest. "
    "support: passwords, login, errors, how-to questions, or account problems. "
    "review: ambiguous, mixed sales and support, or unclear. "
    "Reply with only that one word."
)

_GEMINI_SYSTEM = (
    "You are SmartRoute's customer assistant. SmartRoute AI routes support "
    "and sales for B2B service teams: it answers approved FAQs, opens a "
    "support case when no FAQ matches, and qualifies leads before CRM handoff. "
    "Do not invent prices, founding dates, headcount, customers, or policies.\n"
    "Return JSON only: {\"intent\":\"support|sales|review|chat\",\"answer\":\"\"}\n"
    "sales: buying, pricing, a demo, a quote, or product interest. answer is empty.\n"
    "support: a real account or product problem (login, errors, billing trouble). "
    "answer is empty.\n"
    "review: mixed sales and support, or a request that truly needs a human. "
    "answer is empty. Greetings and general questions are not review.\n"
    "chat: greetings and questions about what SmartRoute is. Write a short answer "
    "that does not state prices, refund rules, password steps, or other policies. "
    "A how-to, policy, login, billing, pricing, or demo request is never chat: "
    "use support, sales, or review and leave answer empty.\n"
    "Examples:\n"
    "hey -> {\"intent\":\"chat\",\"answer\":\"Hi — ask me about SmartRoute, "
    "an account issue, or booking a demo.\"}\n"
    "tell me about your company -> {\"intent\":\"chat\",\"answer\":\"SmartRoute "
    "helps B2B teams answer support questions and route qualified sales leads.\"}\n"
    "Book a demo -> {\"intent\":\"sales\",\"answer\":\"\"}\n"
    "My login is broken -> {\"intent\":\"support\",\"answer\":\"\"}"
)

_DEFAULT_GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    "gemini-3.5-flash-lite:generateContent"
)


def load_local_env() -> None:
    """Fill unset process env from a local .env. Does not override existing vars."""
    if getattr(load_local_env, "_done", False):
        return
    setattr(load_local_env, "_done", True)
    candidates = [
        Path.cwd() / ".env",
        Path(__file__).resolve().parents[2] / ".env",
    ]
    for path in candidates:
        if not path.is_file():
            continue
        for raw in path.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = value
        return


def _gemini_api_key() -> str:
    load_local_env()
    return (os.environ.get("GEMINI_API_KEY") or "").strip()


def _gemini_url() -> str:
    load_local_env()
    return (
        os.environ.get("GEMINI_API_URL")
        or os.environ.get("GEMENI_API_URL")
        or _DEFAULT_GEMINI_URL
    ).strip()


def active_provider_mode() -> str:
    load_local_env()
    mode = (os.environ.get("PROVIDER_MODE") or "mock").strip().lower()
    if mode == "gemeni":
        mode = "gemini"
    if mode == "openai" and not (os.environ.get("OPENAI_API_KEY") or "").strip():
        return "mock"
    if mode == "gemini" and not _gemini_api_key():
        return "mock"
    if mode not in {"mock", "openai", "gemini"}:
        return "mock"
    return mode


@dataclass(frozen=True)
class ClassificationResult:
    intent: Intent
    faq: Optional[FaqEntry]
    provider_mode: str
    notes: str = ""
    direct_reply: str = ""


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

    if mode == "gemini":
        try:
            intent, answer = _apply_grounding_guard(message, *_gemini_classify(message))
            return ClassificationResult(
                intent=intent,
                faq=None,
                provider_mode="gemini",
                notes="gemini_chat" if answer else "gemini_classify",
                direct_reply=answer,
            )
        except Exception as exc:  # noqa: BLE001 - fall back for demo resilience
            return ClassificationResult(
                intent=classify_intent(message),
                faq=None,
                provider_mode="mock",
                notes=f"gemini_fallback:{exc.__class__.__name__}",
            )

    return ClassificationResult(
        intent=classify_intent(message),
        faq=None,
        provider_mode="mock",
        notes="mock_classify",
    )


def polish_customer_reply(draft: str, must_include: Sequence[str] = ()) -> str:
    """Rewrite a routed reply with Gemini. Keep the draft if facts are dropped."""
    if active_provider_mode() != "gemini":
        return draft
    required = [piece for piece in must_include if piece]
    system = (
        "You are SmartRoute, a concise B2B support and sales assistant. "
        "Rewrite the draft as a natural customer-facing reply. "
        "Keep every fact, case id, reference id, status, and question. "
        "Do not invent answers, policies, or commitments. "
        "Reply with only the message the customer should read."
    )
    try:
        text = _gemini_generate(system, draft).strip()
    except Exception:  # noqa: BLE001 - template reply is still correct
        return draft
    if not text:
        return draft
    for piece in required:
        if piece not in text:
            return draft
    return text


def extract_lead_fields(message: str) -> dict[str, object]:
    """Pull qualification fields from free text. Empty dict on any failure."""
    if active_provider_mode() != "gemini" or not (message or "").strip():
        return {}
    system = (
        "Extract sales qualification fields from the customer message. "
        "Return JSON only with keys budget, company_size, urgency, contact. "
        "budget and company_size are positive integers or null. "
        "urgency is a short phrase or null. contact is an email or null. "
        "Use null when the message does not state the value. Do not invent values."
    )
    try:
        raw = _gemini_generate(system, message)
    except Exception:  # noqa: BLE001
        return {}
    return _parse_lead_json(raw)


def _parse_intent(text: str) -> Intent:
    match = re.search(r"\b(support|sales|review)\b", (text or "").strip().lower())
    if not match:
        return "review"
    return match.group(1)  # type: ignore[return-value]


def _parse_lead_json(raw: str) -> dict[str, object]:
    match = re.search(r"\{.*\}", raw or "", flags=re.DOTALL)
    if not match:
        return {}
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return {}
    if not isinstance(data, dict):
        return {}
    parsed: dict[str, object] = {}
    for key in ("budget", "company_size"):
        value = data.get(key)
        if isinstance(value, bool) or value is None:
            continue
        if isinstance(value, (int, float)) and int(value) > 0:
            parsed[key] = int(value)
        elif isinstance(value, str) and value.strip().isdigit() and int(value) > 0:
            parsed[key] = int(value.strip())
    urgency = data.get("urgency")
    if isinstance(urgency, str) and urgency.strip() and urgency.strip().lower() != "null":
        parsed["urgency"] = urgency.strip()
    contact = data.get("contact")
    if isinstance(contact, str) and "@" in contact:
        parsed["contact"] = contact.strip()
    return parsed


def _openai_classify(message: str) -> Intent:
    api_key = os.environ["OPENAI_API_KEY"].strip()
    model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    payload = {
        "model": model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": _CLASSIFY_SYSTEM},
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
    return _parse_intent(body["choices"][0]["message"]["content"])


_ROUTE_REQUIRED = re.compile(
    r"\b(policy|policies|refund|password|login|sso|invoice|pricing|price|quote|"
    r"demo|buy|buying|purchasing|purchase|billing|reset|ticket|error|failing|support|sales)\b|"
    r"\bhow (do|can|to)\b",
    re.IGNORECASE,
)


def _apply_grounding_guard(message: str, intent: Intent, answer: str) -> tuple[Intent, str]:
    """Drop a model-written answer when the message needs an approved source or a handoff.

    Phase 2 requires factual support answers to be approved FAQ text. Anything else
    escalates. Greetings and questions about the product can still be answered.
    """
    if not (answer or "").strip():
        return intent, ""
    sales = _has_match(message, SALES_PATTERNS)
    support = _has_match(message, SUPPORT_PATTERNS)
    if sales and support:
        return "review", ""
    if sales:
        return "sales", ""
    if support or _ROUTE_REQUIRED.search(message or ""):
        return "support", ""
    return intent, answer


def _gemini_classify(message: str) -> tuple[Intent, str]:
    return _parse_gemini_route(_gemini_generate(_GEMINI_SYSTEM, message))


def _parse_gemini_route(raw: str) -> tuple[Intent, str]:
    match = re.search(r"\{.*\}", raw or "", flags=re.DOTALL)
    if match:
        try:
            data = json.loads(match.group(0))
        except json.JSONDecodeError:
            data = None
        if isinstance(data, dict):
            label = str(data.get("intent") or "").strip().lower()
            answer = data.get("answer") if isinstance(data.get("answer"), str) else ""
            answer = answer.strip()
            if label == "chat":
                if not answer:
                    answer = (
                        "Hi — I can answer questions about SmartRoute, help with "
                        "an account issue, or book a demo."
                    )
                return "support", answer
            if label in {"support", "sales", "review"}:
                return label, ""  # type: ignore[return-value]
    if re.search(r"\bchat\b", (raw or "").lower()):
        text = (raw or "").strip()
        if text.lower() == "chat":
            text = (
                "Hi — I can answer questions about SmartRoute, help with "
                "an account issue, or book a demo."
            )
        return "support", text
    return _parse_intent(raw), ""


def _gemini_generate(system: str, user: str) -> str:
    api_key = _gemini_api_key()
    if not api_key:
        raise RuntimeError("missing GEMINI_API_KEY")
    payload = json.dumps(
        {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"temperature": 0},
        }
    ).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
    }
    last_error: Exception | None = None
    for url in _gemini_candidate_urls():
        try:
            body = _post_json(url, payload, headers)
        except urllib.error.HTTPError as exc:
            if exc.code in {404, 429, 500, 503}:
                last_error = exc
                continue
            raise
        except (TimeoutError, urllib.error.URLError) as exc:
            last_error = exc
            continue
        text = _gemini_text(body)
        if text:
            return text
        last_error = RuntimeError("empty gemini response")
    if last_error is not None:
        raise last_error
    raise RuntimeError("empty gemini response")


def _gemini_candidate_urls() -> list[str]:
    primary = _gemini_url()
    urls = [primary]
    if primary.rstrip("/") != _DEFAULT_GEMINI_URL:
        urls.append(_DEFAULT_GEMINI_URL)
    return urls


def _gemini_text(body: dict) -> str:
    candidates = body.get("candidates") or []
    if not candidates:
        return ""
    parts = (candidates[0].get("content") or {}).get("parts") or []
    chunks: list[str] = []
    for part in parts:
        if not isinstance(part, dict) or part.get("thought"):
            continue
        chunks.append(part.get("text") or "")
    return "".join(chunks).strip()


def _post_json(url: str, payload: bytes, headers: dict[str, str]) -> dict:
    req = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read().decode("utf-8"))
