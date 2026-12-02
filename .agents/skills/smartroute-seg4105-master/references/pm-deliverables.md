# PM templates — aligned to Phase 2 names & roles

Fill from [phase2-report.md](phase2-report.md). Do not invent alternate project leads or budget totals.

## Scope Statement (keys)

- Start: customer submits text inquiry  
- End: grounded answer **or** accountable human queue receives case  
- In scope: classification, FAQ grounding, lead fields, mock handoffs, dashboard/override, course design package  
- Out: voice, native mobile, on-prem, in-chat payments, production CRM, real customer PII for local demo  
- Acceptance targets: >92% holdout, zero unsupported policy claims, handoff <30 s, latency <3.0 s, ≥99.5% probes (see Phase 2 table)  
- Ceiling: CAD $8,500 · 12 weeks  

## Charter (proposed — Lauren lead)

Use Phase 2 charter table: mandate, stakeholders, governance (Lauren Hong), milestones W3/W7/W10/W12, authority, approval record status **proposed**.

## RACI

Copy the exact Phase 2 matrix (Matteo / Lauren / Devon / Linden / Valeriy). Preserve A/R/C/I cells; do not “simplify” by merging people.

Include **Handoffs** paragraph (Devon payloads; Matteo–Devon evidence id; Linden/Valeriy receipts → Lauren).

## Network diagram

```mermaid
flowchart LR
  A[A Scope 1w] --> B[B Architecture 2w]
  B --> C[C Classifier 4w]
  B --> D[D FAQ 4w]
  B --> E[E Qualification 3w float1]
  C --> F[F Integration 2w]
  D --> F
  E --> F
  F --> G[G Dashboard 1w]
  G --> H[H Evaluation 1w]
  H --> I[I Fixes 1w]
```

State critical paths A–B–C–F–G–H–I and A–B–D–F–G–H–I (12 weeks most-likely). E float = 1 week.

O/M/P weeks for Monte Carlo: see phase2-report / evidence/simulation.txt.

## Communication plan

Use Phase 2 five-row table (weekly Lauren; integration sync Devon/Linden/Valeriy; critical risk same-day; milestone demos; W12 handoff).

## Lessons learned

Start from Phase 2 three observations (context vs Level-0; $200 labour reconciliation; obsolete dispatch on replay).  
Add product-era lessons only as **addenda** (e.g. Knowledge UI, admin lifecycle, Mermaid `PK, FK`, seed preserve-on-conflict) without deleting Phase 2 lessons.

## Methodology

Hybrid fixed-constraint + incremental gates W1–3 / W4–7 / W8–10 / W11–12 from Phase 2.  
Repo practice: GitHub Flow, issue-per-scenario, second reviewer, evidence attached (METHODOLOGY.md + Phase 2 iteration QC).
