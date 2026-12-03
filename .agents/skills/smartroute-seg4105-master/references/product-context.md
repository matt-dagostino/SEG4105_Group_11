# SmartRoute product context (repo truth)

Coursework names, budget, RACI, risks, DFDs, and Phase 2 test numbers live in [phase2-report.md](phase2-report.md). This file is **runtime/repo truth** after Phase 2 growth.

## Elevator pitch

SmartRoute AI routes B2B customer inquiries: answer from approved FAQ knowledge, open support cases when unsupported, qualify sales leads across turns, hand off to CRM/helpdesk mocks with receipts, and let admins reply/close/override/manage knowledge.

Course: **SEG4105[A00] · Group 11 · Fall 2026 · UOttawa**
Team: Matteo Dagostino, Lauren Hong (proposed lead), Devon Knight, Linden Sheehy, Valeriy Popov
Runtime: **Docker Compose**, host port **8080**, keyless **`PROVIDER_MODE=mock`**

### Phase 2 vs now
- Phase 2 executable slice: six fixtures, `faq`/`inquiry`/`dispatch`, 8 unittest cases, Graphviz figures, web contract `POST /inquiries` → 202 + `GET /cases/{id}`
- Current repo also has: multi-turn chat UI, cases/knowledge/admin (owner + performance report), helpdesk `/tickets` receipts, migrations 002–005, reliability replay + availability probe, Monte Carlo still same seed/results

## Architecture (as built)

```
Browser UIs  →  smartroute.api (ThreadingHTTPServer)
                    ├─ cases.submit_turn / override / reply / status / delete
                    ├─ knowledge FAQ CRUD
                    ├─ pipeline batch ETL
                    ├─ SQLite (migrations 001–005)
                    └─ integrations.provider → mock_llm | openai | gemini
                         └─ connectors → mock-crm:8091 / mock-helpdesk:8092
```

Style: modular agentic pipeline with HTTP integrations (not a microservice mesh). Single `app` process + two mock connector services.

## Critical source map

| Area | Paths |
| --- | --- |
| HTTP entry | `src/smartroute/api.py` |
| Multi-turn cases | `src/smartroute/cases.py` |
| FAQ match / routing | `src/smartroute/routing.py` |
| Knowledge CRUD | `src/smartroute/knowledge.py` |
| Batch ETL | `src/smartroute/pipeline.py` |
| Models | `src/smartroute/models.py` |
| DB / migrate | `src/smartroute/db.py`, `migrations/001`…`005` |
| Provider | `integrations/provider.py`, `mock_llm.py` |
| Connectors | `integrations/connectors.py`, `mock_connectors_server.py` |
| PII redact | `src/smartroute/redact.py` |
| UI | `static/{customer,cases,knowledge,admin}.{html,js}`, `styles.css`, `app.js` |
| Seeds | `data/faq_seed.json`, `data/fixtures.json` |
| Simulation | `scripts/simulate.py` → `evidence/simulation.txt` |
| Checks | `scripts/run_checks.py`, `static_check.py`, `tests/` |
| Docs | `README.md`, `docs/{DATA,ARCHITECTURE,COMPONENTS,METHODOLOGY}.md` |

## UI surfaces

| Route | Purpose | Auth |
| --- | --- | --- |
| `/` `/ui` | Customer chat + starters + optional sales fields | public |
| `/cases` | Agent inbox, filters, detail; `?case=&focus=1` focused view | reads open if `DEMO_OPEN_CASE_READ` |
| `/knowledge` | FAQ knowledge base list/create/edit/delete | writes need token |
| `/admin` | Case reply, resolve/complete/delete, override, filters | writes need token |
| `/health` | version, provider_mode, demo_open_case_read | public |
| `/static/*` | CSS/JS/assets | public |

### UX notes (current design system)

- Ops-tool visual language: cool paper `#F4F6F5`, teal accent `#0B7A66`
- Fonts: Source Serif 4 (brand), IBM Plex Sans/Mono (UI)
- Sticky blurred top chrome; focused case centered ~42rem card
- Chat bubbles without left-border accent cliché
- Avoid Inter / purple gradients / cream+terracotta editorial look

## Inquiry flows (product)

1. **FAQ hit** → `status=answered`, source title, no case/dispatch
2. **Support, no FAQ** → helpdesk destination, `SR-####`, receipt
3. **Sales incomplete (chat)** → same `case_id`, `qualifying`, ask missing fields
4. **Sales complete** → CRM destination + receipt
5. **Ambiguous** → `review_queue`
6. **Admin reply** → `case_turn` role `admin`
7. **Admin lifecycle** → `resolved` / `completed` / hard delete
8. **Admin override** → `route_override` + re-dispatch
9. **Knowledge upsert** → SQLite FAQ + `AppState.refresh_faqs()`

**Batch vs chat:** fixture ETL still sends incomplete sales (e.g. Q03) to `review_queue` in one shot.

## HTTP API cheat sheet

### Public / demo reads
- `POST /api/chat` — `{message, case_id?, budget?, company_size?, urgency?, contact?}`
- `GET /api/cases` — actionable inbox (+ `?status&destination&q`)
- `GET /api/cases/{id}` — detail
- `GET /cases/{id}` — Phase 2 contract: case state + latest receipt
- Phase 2: `POST /batch`, `POST /inquiries` (`client_message_id` → 202 pending + `status_url`; FAQ → 200), `GET /inquiries/{id}`, `GET /report`

### Admin (token `X-Admin-Token`)
- `GET /api/admin/cases` — all cases + filters
- `GET /api/admin/report` — performance counts (intent/destination/status/receipts)
- `POST /api/admin/cases/{id}/override` — `{new_destination, reason, actor}` → includes `previous_owner` / `new_owner`
- `POST /api/admin/cases/{id}/status` — `{status: resolved|completed, actor}`
- `POST /api/admin/cases/{id}/reply` — `{message, actor}`
- `DELETE /api/admin/cases/{id}`
- `GET|POST /api/admin/faqs` — list / upsert
- `DELETE /api/admin/faqs/{id}`

## Env / Compose

| Var | Default | Meaning |
| --- | --- | --- |
| `PROVIDER_MODE` | `mock` | mock \| openai \| gemini (`GEMINI_API_KEY`; `GEMINI_API_URL` or `GEMENI_API_URL`) |
| `OPENAI_API_KEY` | empty | only if openai |
| `ADMIN_TOKEN` | `smartroute-admin-demo` | write auth |
| `DEMO_OPEN_CASE_READ` | `true` | open case GETs |
| `DATABASE_PATH` | `/data/smartroute.db` in Compose | SQLite |
| `FAQ_PATH` | `/app/data/faq_seed.json` | seed file |
| `CRM_URL` / `HELPDESK_URL` | mock services | connectors |

Volume: `smartroute-demo-data` → `/data`
Profiles: `demo` (seed), `check` (tests), `simulate` (Monte Carlo)

## Migrations

| File | Adds |
| --- | --- |
| `001_initial.sql` | faq, inquiry, dispatch |
| `002_app_features.sql` | case_state, case_turn, lead_profile, receipts, overrides |
| `003_faq_cases_demo.sql` | faq.title, routing_reason, fingerprint, case_counter |
| `004_case_lifecycle.sql` | status enum + resolved/completed/error |
| `005_faq_knowledge.sql` | faq.paraphrases, faq.exclude JSON |

## Status vocabulary

`open` `answered` `qualifying` `routed` `review` `taken_over` `resolved` `completed` `error`

Destinations: `crm` `helpdesk` `review_queue`

## Demo script (canonical)

1. Compose up → health `provider: mock`
2. Chat FAQ: `How do I reset my password?` → Source citation
3. Bulk reset question → `SR-####` → Open case focus view
4. New chat → Book a demo → qualify fields → CRM
5. Admin reply + resolve/filter
6. Knowledge add phrase → chat match
7. Restart app → data persists on volume

## Known coursework vs product gaps

| Claimed in older docs | Repo reality |
| --- | --- |
| >92% labelled holdout | Not measured here |
| 99.5% uptime SLO | Not measured |
| Live CRM/helpdesk | Mocks only |
| Anthropic fallback | Not implemented; mock default, optional OpenAI or Gemini |
| Native mobile | Out of scope (ADR-01) |

When writing PM docs, keep aspirational metrics in **targets** section and measured items in **evidence**.
