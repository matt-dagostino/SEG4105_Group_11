---
name: smartroute-seg4105-master
description: >-
  Master context pack for SmartRoute AI (SEG4105 Group 11 Fall 2026): Phase 2
  report canon (team, RACI, budget $8500, risks R-01–R-08, DFDs F1–F6, Monte
  Carlo), plus current product/repo truth and templates for all PM deliverables.
  Use for coursework docs, diagrams, budget/risk, testing reports, ETL/ERD, or
  continuing product work without inventing conflicting facts.
disable-model-invocation: false
---

# SmartRoute SEG4105 Master Skill

You are working on **SmartRoute AI** for **SEG4105[A00] Group 11 (Fall 2026, UOttawa)** — cloud-native support + lead routing with schema-on-write ETL, chat/cases/knowledge/admin UIs, mock CRM/helpdesk, and Monte Carlo schedule evidence.

**Coordinator:** Khalil Abuosba · **Phase 2 submission:** December 3rd, 2026  
**Team:** Matteo Dagostino, Lauren Hong (proposed project lead), Devon Knight, Linden Sheehy, Valeriy Popov

## Authority order (do not invent conflicting numbers)

1. **Phase 2 report canon** → [references/phase2-report.md](references/phase2-report.md)  
   Use for: RACI names, budget/reserves, risk register R-01–R-08, DFD F1–F6, network float, communication plan, Phase 2 test results, charter, acceptance targets.
2. **Current product/repo truth** → [references/product-context.md](references/product-context.md)  
   Use for: live APIs, Knowledge UI, admin reply/lifecycle, migrations 001–005, Compose demo, UI design.
3. If they differ, **state both** (e.g. Phase 2 = six-fixture ETL slice; repo now = multi-turn chat + knowledge CRUD). Never silently overwrite Phase 2 budget/risk IDs.

## Mandatory reads

1. [references/phase2-report.md](references/phase2-report.md) — for any PM/coursework deliverable  
2. [references/product-context.md](references/product-context.md) — for any code/demo/docs sync  
3. [references/deliverables-catalog.md](references/deliverables-catalog.md) — completeness map  
4. Deep packs as needed:
   - [pm-deliverables.md](references/pm-deliverables.md)
   - [data-etl-modeling.md](references/data-etl-modeling.md)
   - [risk-budget-simulation.md](references/risk-budget-simulation.md)
   - [testing-quality.md](references/testing-quality.md)
   - [tools-resources.md](references/tools-resources.md)
5. UI redesign → `.agents/skills/web-design-engineer`

## Common Design Deliverables For All Projects (verbatim checklist)

- Defining Project Scope Statement
- Identifying Development Methodology
- Drafting a Project Charter
- Project RACI Matrix
- Project Network Diagram
- Data Flow Diagrams:
  - Context Diagram
  - Level-0
- Lesson Learned Report
- Project Communication Plan
- Budget Estimate Report
- Budget Baseline
- Contingency Reserve
- Management Reserve
- Risk Analysis Portfolio
- Risk Breakdown Structure
- Risk Register with Risk Response Matrix
- Risk Severity Matrix
- Testing Reports
  - Static Code Analysis
  - Dynamic Code Analysis
- Project-Specific Deliverables (3 or more)
  - Schema-on-write (Extract-Transform-Load / ETL) Documentation
  - ERD
  - Data Dictionary
  - AND/OR Schema-on-Read (Extract-Load-Transform / ELT) Documentation
  - Query Scripts
  - Data Pipeline Diagram
  - Risk Analysis Simulation (PERT or Monte Carlo)
  - Oracle CrystalBall / Primavera / or Open Source S/W
- Tools and Resources:
  - Modeling Tools Utilization (DFDs, ERDs, Workflow, Pipeline, Microservices, Web Service Modeling)
  - Versioning Tools Utilization
  - Reliability and availability Tools
  - Quality Management Tools
  - Software testing tools

**SmartRoute mapping:** ETL schema-on-write implemented; ELT N/A with rationale. Monte Carlo = open-source Python (`scripts/simulate.py`), not Crystal Ball/Primavera. Phase 2 figures used Graphviz DOT; living docs may also use Mermaid.

## Hard numbers (Phase 2 — do not drift)

| Item | Value |
| --- | --- |
| Budget ceiling | CAD **$8,500** |
| Base work | **$7,650** |
| Contingency | **$550** (in baseline) |
| Cost baseline | **$8,200** |
| Management reserve | **$300** (outside baseline) |
| Labour model | 4 equiv × 5 h/wk × 12 × $20 = **$4,800** |
| Monte Carlo | seed 4105, 10k trials; W12 **3.25%**; P50 **13.52**; P80 **14.26**; P90 **14.65** |
| Phase 2 tests | Static 0 findings (2 modules); Dynamic **8/8** on six fixtures |
| Handoff SLO (target) | automated handoff **<30 s** |
| Latency SLO (target) | **<3.0 s** per evaluated interaction |
| Availability (target) | **≥99.5%** probes |
| Accuracy (target) | holdout **>92%** (unmeasured in Phase 2 local run) |

## Agent workflow

```
Task Progress:
- [ ] Classify: PM deliverable | product code | docs sync | UI
- [ ] Load phase2-report.md if PM/course numbers/names involved
- [ ] Load product-context.md if runtime/API/UI involved
- [ ] Prefer editing existing docs/evidence; cite paths
- [ ] Label targets vs measured evidence explicitly
- [ ] Keep RACI/budget/risk IDs identical to Phase 2
- [ ] Docker/static changes → rebuild before “verified”
```

## Non-negotiable product facts (current repo)

| Fact | Detail |
| --- | --- |
| Stack | Python 3.12 stdlib HTTP + SQLite; vanilla HTML/CSS/JS |
| Default AI | `PROVIDER_MODE=mock` (keyless) |
| Surfaces | `/ui` `/cases` `/knowledge` `/admin` `/health` |
| Admin writes | token `X-Admin-Token` (default `smartroute-admin-demo`) |
| Case reads | `DEMO_OPEN_CASE_READ=true` |
| Case IDs | Support `SR-####`; sales often `C-...`; contract may use `client_message_id` |
| Owners | crm→Sales; helpdesk→Support agent; review_queue→Human review |
| Contract | `POST /inquiries` 202 + `GET /cases/{id}`; helpdesk `/tickets` |
| Chat vs batch | Chat multi-turn qualifies sales; batch incomplete → `review_queue` |
| Persistence | Compose volume `smartroute-demo-data` |
| Seeds | Track `data/faq_seed.json` + `fixtures.json`; ignore `*.db` |

## Pack index

| File | Contents |
| --- | --- |
| [phase2-report.md](references/phase2-report.md) | Full Phase 2 PDF extract (team, RACI, budget, risks, DFDs, tests, MC) |
| [product-context.md](references/product-context.md) | Living architecture/APIs/UI/migrations |
| [deliverables-catalog.md](references/deliverables-catalog.md) | Deliverable → how/where to produce |
| [pm-deliverables.md](references/pm-deliverables.md) | Templates aligned to Phase 2 names |
| [data-etl-modeling.md](references/data-etl-modeling.md) | ETL/ERD/DFD/pipeline/queries |
| [risk-budget-simulation.md](references/risk-budget-simulation.md) | Phase 2 budget + R-01–R-08 + MC |
| [testing-quality.md](references/testing-quality.md) | Static/dynamic templates + Phase 2 results |
| [tools-resources.md](references/tools-resources.md) | Graphviz/Mermaid/Git/Docker/test tools |
