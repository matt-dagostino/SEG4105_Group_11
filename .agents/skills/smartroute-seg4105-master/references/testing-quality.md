# Testing reports — Phase 2 results + living suite

## Phase 2 executed evidence (must cite in coursework)

**Env:** Python 3.12.16 · SQLite · six synthetic fixtures  

### Static code analysis
- Command: `python static_check.py` (Phase 2 naming; repo: `scripts/static_check.py`)
- Scope: `pipeline.py`, `simulate.py` ASTs
- Rules: bare `except`; `eval`/`exec`; inline formatted/concatenated SQL to SQLite
- **Observed: 2 modules scanned, zero findings**
- Limitation: focused rules only — not full defect/data-flow coverage

### Dynamic code analysis
`python -m unittest -v` → **8 tests, all passed**

| Area | Expected | Observed |
| --- | --- | --- |
| Grounding / intent | Q01 → approved F01; six fixture labels match | 2 passed |
| Dispatch | Q02 CRM; Q03 review; Q04 helpdesk; Q05/Q06 review; Q01 no dispatch | 1 passed |
| Replay / revised input | Replay leaves five dispatches; corrected Q02 FAQ drops old CRM | 2 passed |
| Transaction / integrity | Duplicate ID rolls back; orphan dispatch FK violation | 2 passed |
| Data minimization | Synthetic buyer email absent from persisted tables | 1 passed |

Also: `python pipeline.py` → six joined rows in `evidence/routes.txt`.

### Full-system evaluation still required (Phase 2 explicit)
Independently labelled holdout for >92%; claim-vs-source review; time full requests + acked routes; endpoint probes over evaluation window.  
**Local Phase 2 run provides no measured:** LLM accuracy, hallucination rate, hosted uptime, live API latency, dashboard usability.

## Living repo suite (post–Phase 2)

| Layer | How | Evidence |
| --- | --- | --- |
| Compose check profile | `docker compose --profile check run --rm check` | `evidence/checks.txt` |
| Unit/integration | `tests/test_pipeline.py`, `test_app.py`, `test_faq_cases.py` (FR contract/owner/tickets) | unittest (31+) |
| Reliability replay | `scripts/reliability_replay.py` (100× → 6/5) | `evidence/reliability_replay.txt` |
| Availability probe | `scripts/availability_probe.py` (stub 9/10) | `evidence/availability_probe.txt` |
| E2E | `scripts/e2e_smoke.py`, `e2e_faq_demo.py` | `evidence/e2e_*.txt` |
| Simulation | `scripts/simulate.py` | `evidence/simulation.txt` |
| Health | Compose healthchecks + `/health` | `docker compose ps` |

Static in repo may also scan `cases.py` (3 modules, 0 findings) — Phase 2 report cited **2** modules; label the extension.  
When writing the Testing Report: lead with Phase 2 8/8 + static 0 findings, then add newer knowledge/admin/UI/contract tests as **extensions**.

## Report templates

### Static
Include tool, modules, rules, finding table (empty if zero), limitations, conclusion.

### Dynamic
Include objectives, environment, inventory table (Phase 2 rows + extension rows), defects, **Gaps** section copying Phase 2 “still required” paragraph, conclusion within mock boundaries.
