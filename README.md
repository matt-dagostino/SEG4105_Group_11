# SmartRoute AI

SmartRoute AI is a cloud-based customer-support and lead-routing platform for B2B service teams (SEG4105 Group 11, Fall 2026).

This repository’s **Phase 2 demonstration** is a reproducible Docker Compose ETL/routing slice: synthetic inquiries are classified with a **mock LLM adapter** (no provider keys), grounded against an approved FAQ seed, persisted in SQLite, and routed to mock CRM / helpdesk / review destinations.

## Phase 2 quick start (Docker Compose)

Host requirement: Docker Desktop with Compose. No API keys.

```powershell
# 1) Build and start the app (migrations + FAQ seed on startup)
docker compose up -d --build app

# 2) Seed the six synthetic fixtures through the public API
docker compose --profile demo run --rm seed

# 3) Static analysis + dynamic tests (isolated temp DBs inside the check container)
docker compose --profile check run --rm check

# 4) Monte Carlo schedule simulation (seed 4105, 10_000 trials)
docker compose --profile simulate run --rm simulate

# 5) View one persisted case (qualified CRM lead Q02)
curl http://localhost:8080/inquiries/Q02

# 6) Full joined report
curl http://localhost:8080/report

# 7) Shutdown (removes the isolated demo DB volume)
docker compose --profile demo --profile check --profile simulate down -v
```

Validate Compose config without starting containers:

```powershell
docker compose config
```

### Local (without Docker)

```powershell
$env:PYTHONPATH="src"
python scripts/run_pipeline.py --db data/smartroute.db --out evidence/routes.txt
python scripts/run_checks.py
python scripts/simulate.py --out evidence/simulation.txt
python -m smartroute.api
```

## Inquiry flow (team code)

One customer inquiry enters at `POST /inquiries` (`src/smartroute/api.py`) or via the fixture batch (`POST /batch` / `scripts/run_pipeline.py`).

| Stage | Module | What happens |
| --- | --- | --- |
| Extract | `src/smartroute/pipeline.py` | Read stable `id` + `message` (and optional lead fields). Reject blank/duplicate batch keys. |
| Classify | `src/smartroute/integrations/mock_llm.py` | Deterministic token adapter at the LLM boundary (mocked; no keys). |
| Ground | `src/smartroute/routing.py` | Match approved FAQ phrase → verbatim F01 answer, no dispatch. |
| Qualify / route | `src/smartroute/routing.py` | Complete sales profile → `crm`; incomplete sales → `review_queue`; other support → `helpdesk`; mixed/absent → `review_queue`. |
| Load | `src/smartroute/pipeline.py` + `migrations/001_initial.sql` | Upsert `inquiry`, replace `dispatch` in one SQLite transaction. Contact/PII is not persisted. |
| Consume | `GET /inquiries/{id}`, `GET /report` | Join inquiry + FAQ + dispatch. |

**Where the full product still stops:** live LLM classification, vector FAQ retrieval, acknowledged external CRM/helpdesk webhooks, and the admin dashboard are out of this local slice (see evaluation gaps below).

## Synthetic fixtures (`data/fixtures.json`)

| ID | Scenario | Expected persisted state |
| --- | --- | --- |
| Q01 | Approved FAQ answer | `intent=support`, `faq_id=F01`, no dispatch, approved answer text |
| Q02 | Qualified CRM lead | `intent=sales`, `destination=crm` |
| Q03 | Incomplete lead (pricing, no fields) | `intent=sales`, `destination=review_queue` |
| Q04 | Unsupported support question | `intent=support`, `destination=helpdesk` |
| Q05 | Mixed-intent inquiry | `intent=review`, `destination=review_queue` |
| Q06 | Ambiguous / no tokens | `intent=review`, `destination=review_queue` |

Assumptions (companion coursework files were not in the repo or Downloads): FAQ phrase/answer for F01, exact fixture wording, and token lists were synthesized from Phase 2 §§12–14 so that the documented Q01–Q06 outcomes hold.

## Schedule simulation

```powershell
docker compose --profile simulate run --rm simulate
```

- Parallel activities **C** (classifier), **D** (FAQ ingestion) and **E** (lead qualification) all follow **B**; integration **F** starts at `max(finish_C, finish_D, finish_E)`.
- Project finish date is the finish of **I** (fixes and handoff).
- Observed percentiles (seed `4105`, 10_000 triangular trials) match the Phase 2 reference: **By W12 3.25%**, **P50 13.52**, **P80 14.26**, **P90 14.65** weeks. Compare `evidence/simulation.txt` to `evidence/simulation_baseline.txt`. Duration ranges are planning assumptions.

## What ran through team code vs mocked

| Path | Team code | Mocked / out of slice |
| --- | --- | --- |
| HTTP entry, ETL, SQLite schema, routing rules, tests, Compose demo | Yes | — |
| Intent classification | Adapter interface in-repo | Deterministic mock (no provider keys) |
| CRM / helpdesk handoff | Destination row + local receipt helper | No live vendor REST calls |
| Monte Carlo `scripts/simulate.py` | Coursework schedule tool (separate from runtime routing) | — |
| >92% holdout accuracy, live latency/uptime, dashboard UX | — | Still required for full-product evaluation |

## Requirement → evidence

| Requirement | Evidence |
| --- | --- |
| FAQ grounded answer (Q01) | `tests/test_pipeline.py::test_grounded_faq_answer`; `GET /inquiries/Q01` |
| Qualified CRM lead (Q02) | `test_dispatch_destinations`; `GET /inquiries/Q02` |
| Incomplete lead (Q03) | same → `review_queue` |
| Unsupported support (Q04) | same → `helpdesk` |
| Mixed / ambiguous (Q05/Q06) | same → `review_queue` |
| Replay creates no duplicate dispatch | `test_replay_is_idempotent` (five dispatch rows) |
| Revised input clears obsolete CRM dispatch | `test_revised_input_clears_obsolete_dispatch` |
| Invalid batch rolls back | `test_duplicate_id_rolls_back_batch` |
| FK integrity | `test_orphan_dispatch_violates_foreign_key` |
| Contact not persisted | `test_data_minimization_excludes_contact` |
| Static analysis | `scripts/static_check.py` → `evidence/checks.txt` |
| Schedule model | `scripts/simulate.py` → `evidence/simulation.txt` |

## 90-second class demo script

1. `docker compose up -d --build app` — show `/health` (`mock_llm: true`).
2. `docker compose --profile demo run --rm seed` — six fixtures loaded via `POST /batch`.
3. `curl http://localhost:8080/inquiries/Q01` — approved refund answer, no destination.
4. `curl http://localhost:8080/inquiries/Q02` — sales → `crm`.
5. `docker compose --profile check run --rm check` — 8 tests + static scan green.
6. Optional: `docker compose --profile simulate run --rm simulate` — W12 hit rate ~3.25%.
7. `docker compose down -v` — tear down; no customer data or secrets in the tree.

## Target performance benchmarks (full product)

* Response latency: < 3.0 s average per interaction
* Intent classification accuracy: > 92% on a labelled holdout
* Routing turnaround: < 30 s
* System uptime: 99.5% across web endpoints during evaluation

## Team

* Matteo Dagostino · Lauren Hong · Devon Knight · Linden Sheehy · Valeriy Popov

## Documentation

* [Software Components](docs/COMPONENTS.md)
* [System Architecture](docs/ARCHITECTURE.md)
* [Development Methodology](docs/METHODOLOGY.md)

Historical Node placeholder: `server.js` (superseded as the container entrypoint by `python -m smartroute.api`).
