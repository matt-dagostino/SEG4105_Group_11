# Tools and resources

Each tool lists what it is for, where SmartRoute uses it, and the evidence. Commercial diagram and schedule tools are alternatives the team did not use for the submitted figures.

## Modeling

| Tool | Purpose | Where | Evidence |
| --- | --- | --- | --- |
| Graphviz + DOT | Phase 2 DFDs, workflow, services, ERD, web sequence | `docs/models/*.dot`, `docs/models/web_sequence.py` | DOT sources kept with the report |
| Mermaid | Living diagrams on GitHub | `docs/DFD.md`, `docs/NETWORK.md`, `docs/DATA.md` | Rendered in the Markdown |
| Lucidchart, Draw.io, Visio, Visual Paradigm | Optional diagram editors | Not used for the canon figures | — |

ERD keys in Mermaid are written `PK` and `FK`. GitHub does not render `PK_FK`.

## Versioning

| Tool | Purpose | Where | Evidence |
| --- | --- | --- | --- |
| Git + GitHub | Source of truth | repository remote | commit history |
| Pull requests and issues | Review; one issue per acceptance scenario | GitHub | methodology in `docs/METHODOLOGY.md` |
| Tagged hand-in | Keep the reviewed revision and its evidence together | release tag when the group cuts it | Phase 2 instruction |
| `.gitignore` | Keep secrets and `*.db` out of git; seed JSON stays tracked | repo root | `data/faq_seed.json`, `data/fixtures.json` |

## Reliability and availability

| Tool | Purpose | Where | Evidence |
| --- | --- | --- | --- |
| Docker Compose healthchecks | Process liveness for app, mock CRM, mock helpdesk | `docker-compose.yml` | `docker compose ps` |
| `GET /health` | Provider mode and demo flags | `src/smartroute/api.py` | HTTP 200 |
| Mock REST receipts and retry | Adapter-failure mitigation (R-07); helpdesk `/tickets` | `integrations/connectors.py` | unittest lost-ack retry |
| `scripts/reliability_replay.py` | Repeat the fixture load | 100 cycles | `evidence/reliability_replay.txt` (6 inquiries, 5 dispatches) |
| `scripts/availability_probe.py` | Record UTC, status, elapsed, success | stub injects one 503 | `evidence/availability_probe.txt` (9/10) |
| Volume `smartroute-demo-data` | Keep the demo database across restart | Compose | restart step in the README |
| Mock LLM default | Avoid a live-provider single point of failure in the demo (R-02) | `PROVIDER_MODE=mock` | `/health` |

Targets of ≥99.5% probes and <3.0 s latency are evaluation goals. They are not Phase 2 measured results. The 9/10 probe file is a deliberate fault injection.

## Quality management

| Tool | Purpose | Where |
| --- | --- | --- |
| Hybrid gates W3 / W7 / W10 / W12 | Phase reviews | `docs/METHODOLOGY.md`, `docs/CHARTER.md` |
| Definition of Done | Expected, observed, and a reproducible command | `docs/METHODOLOGY.md` |
| ADR notes | Record architecture choices | `docs/ARCHITECTURE.md` |
| Risk register | Weekly review by Lauren | `docs/RISK.md` |
| Contingency draw log | Lauren records reserve use | `docs/BUDGET.md` |

## Software testing

| Tool | Purpose | Where | Evidence |
| --- | --- | --- | --- |
| `unittest` | Phase 2 dynamic gate and later chat/admin tests | `tests/` | Phase 2 **8/8**; `evidence/checks.txt` |
| `scripts/static_check.py` | AST rules | pipeline, cases, simulate | 0 findings |
| `scripts/run_pipeline.py` | Fixture ETL report | batch path | `evidence/routes.txt` |
| `scripts/simulate.py` | Monte Carlo (not Crystal Ball or Primavera) | schedule risk | `evidence/simulation.txt` |
| Compose profiles `check` and `simulate` | Reproduce evidence in Docker | `docker-compose.yml` | evidence files |
| Manual UI pass | Chat, Cases, Knowledge, Admin | README demo script | operator run |

## Environment

Docker Desktop on Windows, Python 3.12 (Phase 2 recorded 3.12.16), PowerShell Compose commands, and optional `.env` copied from `.env.example`.
