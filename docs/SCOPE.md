# Project scope statement

**Project:** SmartRoute AI
**Course:** SEG4105[A00] Group 11, Fall 2026, University of Ottawa
**Coordinator:** Khalil Abuosba
**Proposed lead:** Lauren Hong
**Constraint:** 12 weeks, CAD **$8,500** ceiling (see [BUDGET.md](BUDGET.md))

## Purpose

A password-reset request and a purchase question need different responses. SmartRoute classifies inquiries, answers routine support from approved documentation, opens a case when evidence is insufficient, and gathers budget, urgency, company size, and contact for sales handoffs.

Central question: can we trace a customer’s message from arrival to an approved answer or an appropriate handoff?

## Start and end

- **Start:** a customer submits a text inquiry.
- **End:** a grounded answer is returned, or an accountable human queue receives the case.

## In scope

- Intent classification and approved-FAQ grounding with a source title.
- Lead qualification (budget, company size, urgency, contact).
- Mock CRM and helpdesk handoffs with receipts and retry.
- Dashboard: case review, admin reply, resolve/complete/delete, destination override.
- Knowledge-base edits that the chat reloads.
- Course design package (charter, RACI, DFDs, budget, risk, Monte Carlo, testing reports).
- Schema-on-write ETL for the six-fixture batch slice and for chat turns.

## Out of scope

Voice, native mobile, on-premise deployment, in-chat payments, production CRM procurement, and real customer data in the local demo. Schema-on-read ELT is not implemented (see [DATA.md](DATA.md)).

## Stakeholders

Customers, support agents, sales representatives, and administrators. Course staff evaluate. No external client is assumed.

## Success criteria (targets vs evidence)

| Target (full product) | What this repo measures |
| --- | --- |
| Holdout accuracy **>92%** | Not measured. Phase 2: six fixtures, dynamic tests **8/8**. |
| Zero unsupported policy claims on grounded answers | FAQ hits return approved text plus `Source:`. |
| Automated handoff **<30 s** | Mock HTTP ack; not a timed vendor SLO. |
| Latency **<3.0 s** per evaluated interaction | Not measured as an SLO. |
| Probe success **≥99.5%** | Compose healthchecks; `evidence/availability_probe.txt` is a stub at 9/10 (one injected 503). |

## Assumptions and demo boundaries

Approved FAQ content is seeded from `data/faq_seed.json` and may be edited in the Knowledge UI. Local inputs are synthetic. Default `PROVIDER_MODE` is **mock** (keyless). `openai` and `gemini` are optional. CRM and helpdesk are Compose mocks. With `PROVIDER_MODE=gemini`, greetings and general questions are answered in chat; mock mode still sends those messages to `review_queue`, which is what the Phase 2 tests assert.

## Change control

The requester records the change and the requirements it touches. The owner estimates time, cost, and risk. Lauren records the group decision before the baseline changes. If a vendor API slips, the mock contract stays and vendor-specific work is deferred.
