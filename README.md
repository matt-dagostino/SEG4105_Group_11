# SmartRoute AI

SmartRoute AI is a cloud-based customer-support and lead-routing platform for B2B service teams (SEG4105 Group 11, Fall 2026).

The Docker Compose demo is **keyless by default** (`PROVIDER_MODE=mock`): customers chat in the UI, FAQs are grounded from an admin-managed knowledge base, sales leads are qualified across turns, and CRM/helpdesk handoffs hit local mock HTTP connectors with persisted receipts. Agents review cases, admins reply and close tickets, and approved FAQ answers can be added from the Knowledge UI. Set `PROVIDER_MODE=gemini` with `GEMINI_API_KEY` (and optional `GEMINI_API_URL` or `GEMENI_API_URL`) to classify intents and write chat replies with Gemini. Approved FAQ answers stay verbatim. Optional OpenAI classification uses `PROVIDER_MODE=openai` plus `OPENAI_API_KEY`.

## One-command demo

```powershell
docker compose up -d --build
```

Then open:

* Chat UI: http://localhost:8080/ui
* Cases (password-free demo reads + filters): http://localhost:8080/cases
* Knowledge base (add/edit FAQ answers): http://localhost:8080/knowledge
* Admin UI (replies, status, delete, override, filters): http://localhost:8080/admin
* Health: http://localhost:8080/health (`provider_mode`, `demo_open_case_read`)

Default admin write token: `smartroute-admin-demo` (override with `ADMIN_TOKEN` in `.env`).

### Live demo messages

1. `How do I reset my password?` → approved steps + `Source: Reset your password` (no case).
2. `I forgot my password` → same FAQ via paraphrase.
3. `Can an admin reset passwords for everyone in bulk?` → opens real `SR-####` case; click **Open case** for a focused case view, or browse the inbox under **Cases**.
4. On **Knowledge**, add a custom FAQ (phrase + answer) → ask that phrase in Chat → grounded answer with your source title.

First-time only: install/start Docker Desktop. Optional: copy `.env.example` → `.env`.

### Useful Compose commands

```powershell
# Seed Phase 2 fixtures through the public API (idempotent upsert)
docker compose --profile demo run --rm seed

# Static analysis + unit/integration tests inside a container
docker compose --profile check run --rm check

# Monte Carlo schedule simulation (Phase 2 entry point preserved)
docker compose --profile simulate run --rm simulate

# Isolated clean-start project (does not reuse default volume name binding across -p)
docker compose -p smartroute-clean up -d --build

# Stop demo stack (omit -v to preserve the demo DB volume across restarts)
docker compose down

# Stop and delete demo volume only when you intend a wipe
docker compose down -v
```

## Feature map (aligned to Phase 2 report)

| Feature | Path | Status |
| --- | --- | --- |
| Batch ETL + fixtures (Q01–Q06) | `src/smartroute/pipeline.py` | working |
| Phase 2 web contract | `POST /inquiries` (202 pending + `status_url`), `GET /cases/{id}` | working |
| Multi-turn intake / qualification | `src/smartroute/cases.py`, `POST /api/chat` | working |
| FAQ answer + source citation | `routing.py` + `cases.py` + knowledge base | working |
| Knowledge base (admin FAQ CRUD) | `knowledge.py`, `static/knowledge.*`, `/api/admin/faqs` | working |
| Provider adapter (mock/openai/gemini) | `integrations/provider.py` | working (mock default) |
| Mock CRM `/records` + helpdesk `/tickets` + retry | `connectors.py`, `mock_connectors_server.py` | working |
| Cases UI (filters, focused Open case) | `static/cases.*` | working |
| Admin replies / resolve / complete / delete | `cases.py`, `static/admin.*`, `api.py` | working |
| Admin override + previous/new **owner** | `static/admin.*`, `api.py` | working |
| Admin performance report (F6) | `GET /api/admin/report` | working |
| Reliability replay (100×) | `scripts/reliability_replay.py` | working |
| Availability probe helper | `scripts/availability_probe.py` | working |
| Graphviz models (F1–F6 / ETL / ERD) | `docs/models/*.dot` | working |
| Schedule simulation | `scripts/simulate.py` | working |
| Live holdout accuracy / hosted uptime SLOs | — | not measured here (as Phase 2 states) |

## Inquiry flows

1. **Approved FAQ** — customer asks a seeded or Knowledge-base question → verbatim approved answer with source title, no dispatch.
2. **Unsupported support** — SSO/password failure with no FAQ match → helpdesk mock receipt + `SR-####` case.
3. **Sales qualification** — “Book a demo” without fields → same `case_id` stays `qualifying` while budget, company size, urgency, and contact are collected → CRM mock receipt when complete.
4. **Ambiguous** — no sales/support tokens → `review_queue`.
5. **Admin reply** — authorized admin posts a reply onto the case thread (`POST /api/admin/cases/{id}/reply`).
6. **Admin lifecycle** — mark `resolved` / `completed`, or fully delete a case (token-gated).
7. **Admin override** — authorized `X-Admin-Token` changes destination; unauthorized requests return 403. Actor, timestamp, previous/new destination **and owner** (Sales / Support / Review), and reason persist.
8. **Performance report** — Admin panel + `GET /api/admin/report` shows intent/destination/status and receipt counts (F6).
9. **Knowledge edit** — admins add/update/delete FAQ rows (phrase, paraphrases, excludes, answer); chat reloads the in-memory knowledge set immediately.
10. **Phase 2 handoff contract** — `POST /inquiries` with `client_message_id` returns `202` + `status_url`; `GET /cases/{id}` returns case state and receipt after acknowledgement.

**Batch vs chat:** Phase 2 fixture ETL still maps incomplete sales (Q03) to `review_queue` in one shot. Chat deliberately keeps the case open for multi-turn qualification instead.

## 3-minute demo (qualified lead + unsupported FAQ + knowledge)

1. `docker compose up -d --build` and wait until `docker compose ps` shows `app` healthy.
2. Open http://localhost:8080/ui. The badge shows the active provider (`mock` unless `.env` sets `gemini` or `openai`).
3. **Unsupported FAQ:** send `My SSO login keeps failing after the last password reset`. Expect helpdesk status + **Open case**. The focused case view shows question, routing reason, and thread.
4. **Qualified lead:** new browser load of `/ui` (clears case). Send `Book a demo for our team`, then in following turns enter budget `25000`, company size `120`, urgency `this quarter`, contact `lead@example.com` (fields or message text). Expect CRM route + remote id.
5. In **Admin**, open a case → send a reply → mark resolved or completed → filter by status. Optionally override destination with the demo token (wrong token → 403).
6. In **Knowledge**, add an FAQ with phrase `how do i turn on my computer` and an approved answer → ask that in Chat → expect grounded answer + source.
7. `docker compose restart app` then open the same case id / FAQ — data still exists on volume `smartroute-demo-data`.

## Verification vs full-product metrics

| Evidence in this repo | Not claimed / still pending |
| --- | --- |
| Offline fixtures + chat scenarios in `tests/` | >92% labelled holdout accuracy |
| Deterministic FAQ grounding on seed + Knowledge CRUD | Broad hallucination audit set |
| Mock handoff receipts + retry idempotency | Live CRM/helpdesk vendor latency |
| Compose healthchecks | 99.5% evaluation-window uptime |
| Keyless mock provider (default) | Optional OpenAI or Gemini path (needs a key in `.env`) |

## Documentation

* [Deliverables index](docs/DELIVERABLES.md)
* [Data model / ERD / pipeline](docs/DATA.md)
* [Software Components](docs/COMPONENTS.md)
* [System Architecture](docs/ARCHITECTURE.md)
* [Development Methodology](docs/METHODOLOGY.md)
