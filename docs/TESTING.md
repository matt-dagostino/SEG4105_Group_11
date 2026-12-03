# Testing reports

Two layers are reported on purpose. Phase 2 is the graded local slice (**8/8**, static **2 modules / 0 findings**). Later tests extend that slice. They do not replace the Phase 2 counts.

## Static code analysis

### Phase 2 (cite this in coursework)

- **Tool:** `python static_check.py` (repository path: `scripts/static_check.py`)
- **Environment:** Python 3.12.16, SQLite, six synthetic fixtures
- **Scope:** `pipeline.py`, `simulate.py` (AST)
- **Rules:** bare `except`; `eval` / `exec`; SQL built by formatting or concatenation and sent to SQLite
- **Result:** 2 modules scanned, **zero findings**
- **Limitation:** focused rules only. This is not full data-flow or defect coverage.

### Extension (current repo)

`evidence/checks.txt` (2026-12-02) scans three modules: `pipeline.py`, `cases.py`, and `simulate.py`. Result: **3 modules, zero findings**. The third module is an extension of the Phase 2 two-module run.

| Finding | Severity | Disposition |
| --- | --- | --- |
| None | — | — |

## Dynamic code analysis

### Phase 2 (`python -m unittest -v` → **8 tests, all passed**)

| Area | Expected | Observed |
| --- | --- | --- |
| Grounding / intent | Q01 → approved F01; six fixture labels match | 2 passed |
| Dispatch | Q02 CRM; Q03 review; Q04 helpdesk; Q05/Q06 review; Q01 no dispatch | 1 passed |
| Replay / revised input | Replay leaves five dispatches; corrected Q02 FAQ drops the old CRM row | 2 passed |
| Transaction / integrity | Duplicate id rolls back; orphan dispatch violates the foreign key | 2 passed |
| Data minimization | Synthetic buyer email is absent from persisted tables | 1 passed |

Also: `python pipeline.py` wrote six joined rows to `evidence/routes.txt`.

### Extension (post–Phase 2)

| Layer | How | Evidence |
| --- | --- | --- |
| Compose check profile | `docker compose --profile check run --rm check` | `evidence/checks.txt` (unittest reported there: 23 passed on that run) |
| Chat, admin, knowledge, connectors | `tests/test_app.py`, `tests/test_faq_cases.py` | included in the check profile |
| Fixture ETL | `tests/test_pipeline.py` | the original 8 cases |
| Reliability replay | `scripts/reliability_replay.py` | `evidence/reliability_replay.txt` — 100 cycles, 6 inquiries / 5 dispatches, 0 failures |
| Availability probe | `scripts/availability_probe.py` | `evidence/availability_probe.txt` — stub **9/10** because request 4 is an injected HTTP 503 |
| End-to-end scripts | `scripts/e2e_smoke.py`, `scripts/e2e_faq_demo.py` | `evidence/e2e_run.txt`, `evidence/e2e_faq_demo.txt` |
| Health | Compose healthchecks and `GET /health` | `docker compose ps` |

No product defect from these runs is open in this report. The availability file’s 90% figure is the perturbed stub, not an uptime SLO.

## Gaps (still required for the full-product targets)

Independently labelled holdout for **>92%** accuracy; a claim-versus-source review beyond the seeded FAQ set; timed full requests and acknowledged routes against the **<3.0 s** and **<30 s** targets; endpoint probes every minute across a declared window for **≥99.5%**.

The local Phase 2 run, and this repository, do **not** measure LLM accuracy, hallucination rate, hosted uptime, live API latency, or dashboard usability.

## Conclusion

Inside the mock boundary, the six-fixture ETL slice passes, replay clears an obsolete dispatch, and the later chat/admin/knowledge tests pass in `evidence/checks.txt`. Those results do not close the holdout, latency, or availability targets.
