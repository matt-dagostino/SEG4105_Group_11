# Development Methodology

## 1. Software Development Lifecycle (SDLC)
- **Framework:** Hybrid delivery with a fixed 12-week deadline and CAD $8,500 ceiling. Short end-to-end increments with review gates (W3 architecture, W7 core agents, W10 integrated demo, W12 evaluation/docs/video).
- **Planning & Tracking:** One GitHub issue per acceptance scenario; second-member review of change + evidence before merge.

## 2. Version Control & Branching Strategy
- **Workflow:** GitHub Flow with feature/documentation branches merged into `main` via Pull Requests.
- `main`: Holds integrated project files, documentation, and demo-ready code.
- `feature/*` | `fix/*` | `docs/*`: Short-lived branches created from `main`.
- **Commit Convention:** Concise descriptive messages prefixed by scope/type.

## 3. Code Review & Definition of Done (DoD)
1. Changes build and run locally without errors or regressions.
2. Expected result, observed result, and a reproducible command or recording are attached for the acceptance scenario.
3. Relevant documentation (`README.md` and `docs/`) is updated and linked.
4. Changes are submitted via a Pull Request, reviewed, and merged into `main`.

**Acceptance targets vs measured evidence:** Full-project targets (>92% holdout accuracy, <3.0 s latency, <30 s handoff, ≥99.5% probes) are charter goals. Phase 2 local evidence covers the six-fixture ETL slice (8/8 tests), mock receipts/retries, reliability replay, and a controlled probe stub — not hosted SLO attainment. Label unmeasured targets explicitly in evaluation reports.

## 4. Testing & Quality Assurance Strategy
- **Static:** `scripts/static_check.py` AST rules on ETL/simulation modules.
- **Dynamic:** `python -m unittest` for grounding, dispatch, replay, integrity, minimization, chat/admin/knowledge, and connector retry.
- **Reliability:** `scripts/reliability_replay.py` — 100 cycles → 6 inquiries / 5 dispatches.
- **Availability helper:** `scripts/availability_probe.py` — UTC/status/elapsed/success; stub demo injects one 503.
- **Schedule risk:** `scripts/simulate.py` Monte Carlo (seed 4105).
