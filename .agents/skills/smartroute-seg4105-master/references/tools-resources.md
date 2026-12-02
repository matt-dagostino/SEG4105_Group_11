# Tools and resources — Phase 2 + repo

## Modeling

| Need | Phase 2 stated | Living repo | Notes |
| --- | --- | --- | --- |
| DFDs / network / schema figures | **Graphviz** + editable **DOT** with report | `docs/models/*.dot` + Mermaid in `docs/*.md` | Keep both: DOT for Phase 2 companion; Mermaid for GitHub docs |
| ERD | Graphviz/schema figures | `docs/models/erd.dot` + Mermaid in `docs/DATA.md` | GitHub needs `PK, FK` not `PK_FK` |
| Workflow / pipeline | Report figures + narrative | `workflow.dot` / `etl.dot` + Mermaid in DATA.md | |
| Microservices / web services | Logical Compose services | `services.dot`, `web_sequence.py` + Compose REST | Demo stays monolithic + mocks |
| Alternatives | Lucidchart, Draw.io, Visio, Visual Paradigm | — | Mention as options; team used Graphviz/Mermaid |

## Versioning

| Tool | Utilization |
| --- | --- |
| Git + shared GitHub repo | Source of truth |
| Pull requests + issue board | Review + one issue per acceptance scenario |
| Tagged hand-in revision | Phase 2: tag reviewed revision; retain evidence from that tag |
| `.gitignore` | Secrets/`*.db` ignored; seed JSON tracked |

## Reliability / availability

| Tool | Utilization |
| --- | --- |
| Docker Compose healthchecks | app, mock-crm, mock-helpdesk |
| `/health` | provider_mode, demo flags |
| Mock REST receipts + retry | Adapter failure mitigation (R-07); helpdesk `/tickets` |
| `scripts/reliability_replay.py` | 100 cycles → 6 inquiries / 5 dispatches |
| `scripts/availability_probe.py` | UTC/status/elapsed/success; stub injects one 503 |
| Volume `smartroute-demo-data` | Persist demo DB across restart |
| Mock LLM default | Avoid live provider SPOF in demos (R-02) |

Targets ≥99.5% probes / <3.0 s are **evaluation goals**, not Phase 2 measured results.

## Quality management

| Tool | Utilization |
| --- | --- |
| Hybrid gates W3/7/10/12 | Phase 2 methodology |
| Definition of Done + evidence attachments | Issue/PR practice |
| ADR notes | `docs/ARCHITECTURE.md` |
| Risk register weekly review | Lauren |
| Contingency draw log | Lauren |

## Software testing

| Tool | Utilization |
| --- | --- |
| `unittest` | Phase 2: 8/8; extended tests in `tests/` |
| `static_check.py` | Phase 2 static gate |
| `pipeline.py` / `run_pipeline.py` | Fixture ETL report |
| `simulate.py` | Monte Carlo OSS (Crystal Ball/Primavera alternatives only) |
| Compose profile `check` / `simulate` | Reproducible evidence |
| Manual UI verification | Chat/Cases/Knowledge/Admin |

## Environment

- Docker Desktop (Windows host)
- Python 3.12.x (Phase 2 recorded 3.12.16)
- PowerShell Compose commands
- `.env.example` → optional `.env`

## Agent skills

| Skill | Use |
| --- | --- |
| `smartroute-seg4105-master` | This pack |
| `web-design-engineer` | UI overhaul |
