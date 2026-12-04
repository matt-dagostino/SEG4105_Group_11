# Project charter (proposed)

**Project:** SmartRoute AI
**Course:** SEG4105[A00] · Group 11 · Fall 2026 · University of Ottawa
**Coordinator:** Khalil Abuosba
**Status:** proposed (fill the approval block after team review)
**Submission target:** December 3rd, 2026

## Business need

Support and sales questions arrive in the same channel. SmartRoute separates them: approved FAQ answers stay grounded, unsupported support opens a helpdesk case, and sales leads are qualified before a CRM handoff.

## Mandate

Design and evaluate a cloud-native support and lead-routing system over **12 weeks**, under a CAD **$8,500** ceiling that includes simulated labour.

## Objectives

1. Trace each message to an approved answer or a named destination (`crm`, `helpdesk`, `review_queue`).
2. Keep a human override path with the previous assignment, the new owner, the actor, and the reason.
3. Deliver the course package: scope, methodology, charter, RACI, network, DFDs, lessons, communications, budget, reserves, risk portfolio, testing reports, ETL/ERD/dictionary, and a Monte Carlo schedule model.

## High-level requirements

| ID | Requirement |
| --- | --- |
| FR-01 | FAQ answer plus source; a resolved FAQ inquiry has no dispatch. |
| FR-02 | Unsupported support goes to helpdesk and is confirmed after a receipt. |
| FR-03 | Sales goes to CRM only after budget, urgency, company size, and contact. Incomplete batch sales go to `review_queue`. Chat keeps the same case while qualifying. |
| FR-04 | An administrator can override the destination and review the previous assignment. |

Phase 2 proved FR-01–FR-04 on six fixtures. The current repo also has the chat, cases, knowledge, and admin UIs. Holdout accuracy, hosted uptime, and live vendor latency remain **targets**, not measured results.

## Stakeholders and governance

- **Stakeholders:** customers, support agents, sales representatives, administrators.
- **Project lead (proposed):** Lauren Hong.
- Workstream owners follow [RACI.md](RACI.md).
- Group 11 holds internal gates. Course staff evaluate. No external client is assumed.

## Milestones

| Gate | Exit |
| --- | --- |
| W3 | Architecture and contracts |
| W7 | Core classification, FAQ, and qualification |
| W10 | Integrated demo (mocks, dashboard, override, retries) |
| W12 | Evaluation, documentation, and video |

## Budget authority

Cost baseline **$8,200** (base work $7,650 + contingency $550). Management reserve **$300** sits outside the baseline. Ceiling **$8,500**. Lauren logs contingency draws. Moving the management reserve into the baseline needs group approval. Figures are in [BUDGET.md](BUDGET.md).

## Risks (summary)

R-01 through R-08 stay open planning risks. Owners and responses are in [RISK.md](RISK.md). Schedule pressure is visible in the Monte Carlo result: about **3.25%** of trials finish by week 12 (`evidence/simulation.txt`).

## Authority

The group approves boundaries, schedule, and the cost baseline. Lauren records decisions. Changes to the cap, the acceptance targets, or the final milestone need a group decision.

## Approval record

| Role | Name | Decision | Date |
| --- | --- | --- | --- |
| Proposed project lead | Lauren Hong | proposed | |
| Member | Matteo Dagostino | | |
| Member | Devon Knight | | |
| Member | Linden Sheehy | | |
| Member | Valeriy Popov | | |
