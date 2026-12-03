# Deliverables index

SEG4105 Group 11 · SmartRoute AI · Fall 2026. Course numbers and names follow the Phase 2 canon. Runtime behavior follows the repository.

| Deliverable | Status | Path | Evidence |
| --- | --- | --- | --- |
| Scope statement | done | `docs/SCOPE.md` | Targets labeled separately from the six-fixture run |
| Methodology | done | `docs/METHODOLOGY.md` | Gates W3/W7/W10/W12; DoD matches tests that exist |
| Charter | done | `docs/CHARTER.md` | Proposed; approval block left for the team |
| RACI | done | `docs/RACI.md` | Phase 2 matrix, one A per row |
| Network diagram | done | `docs/NETWORK.md` | Mermaid A–I; float on E |
| DFD context | done | `docs/DFD.md` | F1–F6 |
| DFD Level-0 | done | `docs/DFD.md` | Processes 1.0–3.0 |
| Lessons learned | done | `docs/LESSONS_LEARNED.md` | Three Phase 2 rows plus addenda |
| Communication plan | done | `docs/COMMUNICATION_PLAN.md` | Five Phase 2 rows |
| Budget estimate | done | `docs/BUDGET.md` §1 | Base work $7,650 |
| Budget baseline | done | `docs/BUDGET.md` §2 | $8,200 |
| Contingency reserve | done | `docs/BUDGET.md` §3 | $550, Lauren logs draws |
| Management reserve | done | `docs/BUDGET.md` §4 | $300 outside the baseline |
| Risk portfolio | done | `docs/RISK.md` | R-01–R-08 plus Monte Carlo |
| Risk breakdown structure | done | `docs/RISK.md` | Five branches |
| Risk register and response | done | `docs/RISK.md` | Owners unchanged |
| Severity matrix | done | `docs/RISK.md` | P×I bands |
| Static analysis report | done | `docs/TESTING.md` | Phase 2: 2 modules, 0 findings. Extension: `evidence/checks.txt` |
| Dynamic analysis report | done | `docs/TESTING.md` | Phase 2: 8/8. Extensions in `tests/` and `evidence/e2e_*.txt` |
| ETL documentation | done | `docs/DATA.md` | Schema-on-write; ELT stated N/A |
| ERD | done | `docs/DATA.md` | Mermaid `PK` / `FK`; `docs/models/erd.dot` |
| Data dictionary | done | `docs/DATA.md` | Migrations 001–005 |
| Query scripts | done | `docs/queries/cases.sql` | Open cases, FAQ join, receipts, overrides |
| Pipeline diagram | done | `docs/DATA.md` | Chat and batch |
| Monte Carlo | done | `evidence/simulation.txt` | Seed 4105; 3.25% / 13.52 / 14.26 / 14.65 |
| Tools utilization | done | `docs/TOOLS.md` | Graphviz, Mermaid, Git, Docker, unittest |

## Product surfaces (repo)

| Surface | Path |
| --- | --- |
| Chat | `/ui` |
| Cases | `/cases` |
| Knowledge | `/knowledge` |
| Admin | `/admin` |
| Health | `/health` |

Default provider is mock. Optional providers are OpenAI and Gemini via `.env`. Admin writes use `X-Admin-Token`.
