# Deliverables catalog → SmartRoute production guide

For each required item: purpose, suggested filename under `docs/` or `evidence/`, primary sources, and quality bar.

**Primary narrative source:** Phase 2 PDF extract in [phase2-report.md](phase2-report.md) (team RACI, $8,500 budget split, R-01–R-08, F1–F6, 8/8 tests, Monte Carlo).  
**Runtime source:** [product-context.md](product-context.md).

## Common design deliverables

### Defining Project Scope Statement
- **Produce:** `docs/SCOPE.md` (or section in charter)
- **Include:** in/out of scope, stakeholders, success criteria, constraints (12 weeks, ~$8,500 CAD), assumptions, demo boundaries (mock CRM, keyless mock LLM)
- **Sources:** README feature map; ADR-01 in `docs/ARCHITECTURE.md`

### Identifying Development Methodology
- **Produce / update:** `docs/METHODOLOGY.md`
- **Include:** phased iterative SDLC (P1–P4), GitHub Flow, DoD, testing strategy
- **Sources:** existing METHODOLOGY.md; align DoD claims with tests that actually run

### Drafting a Project Charter
- **Produce:** `docs/CHARTER.md`
- **Include:** business need, objectives, high-level requirements, milestones, budget authority, risks summary, approval block
- **Sources:** README; ARCHITECTURE ADRs; risk pack

### Project RACI Matrix
- **Produce:** `docs/RACI.md`
- **Roles (default if unnamed):** Project Manager, Tech Lead, Backend Dev, Frontend/UI Dev, QA, Client Sponsor
- **Activities:** requirements, architecture, ETL, chat/cases, connectors, admin/knowledge UI, Docker, testing, docs, demo, risk sim
- **Rule:** exactly one **A** per activity row

### Project Network Diagram
- **Produce:** Mermaid in `docs/NETWORK.md` + tie to Monte Carlo activities A–I
- **Sources:** `scripts/simulate.py` activity graph `A→B→(C|D|E)→F→G→H→I`
- **Show:** parallel C/D/E, join at F

### Data Flow Diagrams — Context Diagram
- **Produce:** Mermaid context DFD in `docs/DFD.md`
- **External entities:** Customer, Support Agent, Sales Rep, Admin, LLM Provider, CRM, Helpdesk
- **System bubble:** SmartRoute AI
- **Sources:** ARCHITECTURE component diagram; refine to true externals

### Data Flow Diagrams — Level-0
- **Produce:** Level-0 processes in same `docs/DFD.md`
- **Suggested processes:** 1.0 Intake & Classify, 2.0 Ground FAQ / Qualify Lead, 3.0 Dispatch & Receipt, 4.0 Case Manage & Admin, 5.0 Knowledge Manage, 6.0 Persist & Report
- **Data stores:** FAQ KB, Case/Ticket store, Receipts, Routing rules (logical)

### Lesson Learned Report
- **Produce:** `docs/LESSONS_LEARNED.md`
- **Include:** what went well, what didn’t, process vs technical, recommendations for next cohort
- **Repo hooks:** chat vs batch sales behavior; seed vs admin FAQ persistence; Docker volume; mock-first demos; UI redesign lessons

### Project Communication Plan
- **Produce:** `docs/COMMUNICATION_PLAN.md`
- **Channels:** GitHub Issues/PRs, meetings, demo reviews, Slack/email placeholders
- **Cadence:** weekly status, phase gates, demo rehearsals
- **Artifacts:** agenda, decision log, risk update

### Budget Estimate Report / Baseline / Contingency / Management Reserve
- See [risk-budget-simulation.md](risk-budget-simulation.md) — **exact Phase 2 figures** ($7,650 + $550 contingency baseline $8,200 + $300 MR = $8,500)
- Owner for draws: Lauren Hong

### Risk Analysis Portfolio / RBS / Register+Response / Severity Matrix
- See [risk-budget-simulation.md](risk-budget-simulation.md) and [phase2-report.md](phase2-report.md)
- Use Phase 2 IDs **R-01…R-08** with named owners (not invented IDs)

### Testing Reports — Static Code Analysis
- **Evidence:** `scripts/static_check.py`, `docker compose --profile check`, `evidence/checks.txt`
- **Report:** tools used, findings, severity, disposition

### Testing Reports — Dynamic Code Analysis
- **Evidence:** `tests/`, e2e scripts, Compose healthchecks, `evidence/e2e_*.txt`
- **Report:** scenarios, pass/fail, coverage gaps (holdout accuracy not measured)

## Project-specific deliverables (SmartRoute)

### Schema-on-write ETL Documentation
- **Primary:** `docs/DATA.md` + [data-etl-modeling.md](data-etl-modeling.md)
- Document Extract (fixtures/chat) → Transform (intent/FAQ/destination) → Load (SQLite) → Consume (report)

### ERD
- Mermaid `erDiagram` in DATA.md (keep `PK, FK` syntax valid for GitHub Mermaid)

### Data Dictionary
- Table in DATA.md; expand field-by-field for all migrations 001–005

### Schema-on-Read ELT (AND/OR)
- **Status:** Not implemented. State explicitly N/A with rationale (operational OLTP SQLite, schema-on-write). Optional appendix comparing ELT warehouse pattern.

### Query Scripts
- Provide SQL examples: list open cases, FAQ grounding joins, receipt retries, override audit
- Place under `docs/queries/` or appendix in DATA.md

### Data Pipeline Diagram
- Mermaid already in DATA.md; keep in sync with chat+batch+admin+knowledge

### Risk Analysis Simulation (PERT/Monte Carlo)
- Open-source: `scripts/simulate.py`
- Evidence: `evidence/simulation.txt` (P(finish≤12)=3.25%, P50 13.52w, …)
- Mention Crystal Ball / Primavera as commercial alternatives **not used**

## Tools and Resources utilization section

See [tools-resources.md](tools-resources.md). Every tool listed should say: purpose, where used in SmartRoute, evidence/link.

## Completeness audit template

```markdown
| Deliverable | Status (done/draft/missing) | Path | Evidence |
| --- | --- | --- | --- |
| Scope Statement | | | |
| Methodology | | docs/METHODOLOGY.md | |
| Charter | | | |
| RACI | | | |
| Network Diagram | | | |
| DFD Context | | | |
| DFD Level-0 | | | |
| Lessons Learned | | | |
| Communication Plan | | | |
| Budget Estimate | | | |
| Budget Baseline | | | |
| Contingency Reserve | | | |
| Management Reserve | | | |
| Risk Portfolio | | | |
| RBS | | | |
| Risk Register + Response | | | |
| Severity Matrix | | | |
| Static Analysis Report | | evidence/checks.txt | |
| Dynamic Analysis Report | | tests/ + evidence/e2e_* | |
| ETL Docs | | docs/DATA.md | |
| ERD | | docs/DATA.md | |
| Data Dictionary | | docs/DATA.md | |
| Pipeline Diagram | | docs/DATA.md | |
| Monte Carlo | | evidence/simulation.txt | |
| Tools Utilization | | | |
```
