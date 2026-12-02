# Phase 2 report canon (Group 11)

**Source document:** `SEG4105 - Phase 2 Project (1).pdf` (submission **December 3rd, 2026**)  
**Course:** SEG4105[A00] Software Project Management · Fall 2026 · University of Ottawa  
**Coordinator:** Khalil Abuosba  

When PM wording conflicts with this file, prefer **this Phase 2 canon** for coursework narrative. When **runtime product** conflicts with Phase 2 prototype wording, prefer [product-context.md](product-context.md) and label the difference (e.g. “Phase 2 ETL slice” vs “current chat multi-turn”).

## Team

| Member | Student ID | Phase 2 roles (high level) |
| --- | --- | --- |
| Matteo Dagostino | 300287930 | Knowledge/ETL A; classification R; cloud R; lessons R; R-01/R-06 owner |
| Lauren Hong | 300295688 | **Proposed project lead**; A on scope/charter/risk/budget/schedule/testing/lessons |
| Devon Knight | 300325369 | Classification/routing A; lead qual R; CRM R; R-02/R-03 owner |
| Linden Sheehy | 300287097 | DFDs A; helpdesk R; CRM A; dashboard R; testing R; R-07 owner |
| Valeriy Popov | 300287987 | Helpdesk A; dashboard A; cloud C; R-05/R-08 owner; docs R |

## Problem framing (verbatim intent)

A password-reset request and a purchase question need different responses. SmartRoute classifies inquiries, answers routine support from approved documentation, opens a case when evidence is insufficient, and gathers budget/urgency/company size (and contact) for sales handoffs.

Central evaluation question: **can we trace a customer’s message from arrival to an approved answer or an appropriate handoff?**

## Functional requirements (FR) — evidence status

| ID | Requirement | Evidence status (report) | Repo status |
| --- | --- | --- | --- |
| FR-01 | FAQ answer + source; resolved inquiry has no dispatch | Q01→F01 local; customer citation needs UI check | Chat/UI citation + contract 200 answer |
| FR-02 | Unsupported support → helpdesk; confirm after receipt | Q04 local destination; external receipt TBD | Mock `POST /tickets` + retry + receipt tests |
| FR-03 | Sales → CRM after budget/urgency/size/contact; incomplete → review_queue | Q02 CRM; Q03 review; interactive follow-up planned | Chat multi-turn qualification |
| FR-04 | Admin override destination + review previous assignment | Replay replacement; auth/history need tests | Token auth + owner history + override tests |

## Proposed web-service contract (Figure 6)

- `POST /inquiries` `{client_message_id, message}` → commit case + pending dispatch; **202** with `case_id`, `status=pending`, `status_url`; invalid → **400**
- Helpdesk `POST /tickets` with stable **Idempotency-Key**; retain pending and retry on lost ack
- `GET /cases/{id}` → case state + receipt once acknowledged; **404** unknown

## Scope and acceptance (full-project targets)

| Area | Acceptance evidence |
| --- | --- |
| Intent classification | Independent labelled holdout; correct/total + confusion matrix; abstentions = misses; **>92%** overall |
| Grounded FAQ answers | Approved / unsupported / conflicting policy set; every factual claim checked vs cited text; **zero unsupported policy claims**; escalate when evidence insufficient |
| Lead qualification & handoff | Collect budget, urgency, company size, contact; log final-input → CRM ack or escalation → helpdesk ack; **each automated handoff <30 s**; report user wait separately |
| Web dashboard & human control | Admin inspects classification/history, overrides destination, sees new owner; verify support + sales via **mock REST** |
| Response & availability | Receipt → complete answer/status mean & max; **<3.0 s** per evaluated interaction; probe each endpoint every minute in declared window; **≥99.5%** successful probes |

### Boundaries
**Out:** voice, native mobile, on-premise, in-chat payments, production CRM procurement, real customer data for local demo.  
**Dependencies:** approved FAQ content, labelled inquiries, test credentials, provider availability. Local demo uses **synthetic** inputs.

### Change control
Requester records change + affected requirements; owner estimates time/cost/risk; **Lauren records group decision** before baseline change. If an API slips: **retain mock contract**, defer vendor-specific work.

## Methodology (hybrid)

Fix deadline, budget ceiling, system boundary up front. Deliver short end-to-end increments with review gates.

| Window | Increment | Exit evidence |
| --- | --- | --- |
| W1–3 | Labels, FAQ ownership, contracts, evaluation criteria, mocks | Versioned scope, DFDs, risk register, schema, sample messages |
| W4–7 | Classifier, FAQ, qualification in parallel; weekly FAQ / ambiguous / high-value lead | E2E traces: evidence lookup, lead fields, abstention, destination |
| W8–10 | Mock endpoints, dashboard, override, retries/fallback | Saved acks, failure traces, one override shown |
| W11–12 | Freeze eval set; integration/policy/latency/availability; critical fixes | Eval report separates passes/failures/**unmeasured targets**; demo/report/video |

**Iteration QC:** one GitHub issue per acceptance scenario; second-member review of change + evidence; done = expected + observed + reproducible command/recording.

## Charter (proposed)

- **Mandate:** Design/evaluate cloud-native support + lead-routing over **12 weeks**, **CAD $8,500** ceiling (incl. simulated labour)
- **Stakeholders:** customers; support agents; sales reps; administrators
- **Governance:** Project lead **Lauren Hong**; RACI workstream owners; Group 11 internal gates; course staff evaluate; no external client assumed
- **Milestones:** W3 architecture · W7 core agents · W10 integrated demo · W12 evaluation/docs/video
- **Authority:** Approve boundaries/schedule/cost baseline; Lauren records decisions; changes to cap/acceptance/final milestone need group decision
- **Approval record:** proposed (fill after team review)

## RACI (Phase 2)

| Work item | Matteo | Lauren | Devon | Linden | Valeriy |
| --- | --- | --- | --- | --- | --- |
| Scope and charter | C | A | C | R | R |
| Context and Level-0 DFDs | C | I | C | A | R |
| Risk portfolio and simulation | C | A | C | R | R |
| Budget and communications | C | A/R | I | R | C |
| Schedule and network | C | A | C | R | C |
| Knowledge retrieval and ETL schema | A | I | R | C | C |
| Classification and routing | R | C | A | C | I |
| Lead qualification | A | I | R | C | C |
| Helpdesk webhooks | C | I | R | R | A |
| CRM integration | R | I | C | A | R |
| Dashboard and override | C | C | C | R | A |
| Cloud infrastructure | R | I | A | C | C |
| Testing and performance evaluation | C | A | C | R | R |
| Lessons, report, demo and video | R | A/R | R | R | R |

### Handoffs
- Devon → Linden/Valeriy: versioned intent payload before integration
- Matteo + Devon: evidence identifier FAQ → response
- Linden/Valeriy → Lauren: receipt/failure examples for test report

## Network / float (most-likely weeks)

| ID | Work | Pred | Early window | Float |
| --- | --- | --- | --- | --- |
| A | Scope and acceptance | — | 0–1 | 0 |
| B | Architecture and contracts | A | 1–3 | 0 |
| C | Classifier and routing | B | 3–7 | 0 |
| D | FAQ ingestion and retrieval | B | 3–7 | 0 |
| E | Lead qualification | B | 3–6 | **1** |
| F | CRM and helpdesk integration | C,D,E | 7–9 | 0 |
| G | Dashboard integration and override | F | 9–10 | 0 |
| H | System evaluation | G | 10–11 | 0 |
| I | Fixes and handoff | H | 11–12 | 0 |

**Critical paths (12 weeks most-likely):** A–B–**C**–F–G–H–I and A–B–**D**–F–G–H–I.  
F starts at max(7,7,6)=7. E can slip 1 week before delaying F. Slip on C or D moves finish unless recovered.  
Durations are **elapsed**, not person-weeks; assumes RACI capacity. Recheck at W3.

## Context diagram flows (F1–F6)

| ID | External | Into SmartRoute | Out of SmartRoute |
| --- | --- | --- | --- |
| F1 | Customer | Inquiry, qualification replies | Grounded answer, follow-up, or routing status |
| F2 | Support agent | Resolution and feedback | Escalated ticket + context |
| F3 | Sales representative | Lead outcome | Qualified lead + handoff context |
| F4 | CRM / helpdesk | Customer history; receipt or failure | Lead or ticket record |
| F5 | LLM provider | Predicted intent or candidate reply | Minimized prompt + approved context |
| F6 | Administrator | FAQ edits, rules, override requests | Case view + performance reports |

CRM and helpdesk = **one external integration boundary, two destinations**. Support agent ≠ sales rep.

## Level-0 narrative (Phase 2)

1. **1.0** receives question, checks FAQ, may call provider, records decision; if insufficient evidence or buyer needs qualification → **2.0**
2. **2.0** routing rules; missing fields → follow-up via 1.0; complete lead → sales/CRM; unresolved → support/helpdesk; receipts/outcomes update **D2**
3. **3.0** dashboard reads D2; admin FAQ/rules edits + manual override into 2.0; outcome recorded in D2

Phase 1 “Context” figure mixed processes/stores — Linden maintains **separate** context vs Level-0 and verifies each F1–F6 direction after changes.

## Communication plan

| Message / timing | Owner → audience | Channel / action |
| --- | --- | --- |
| Weekly status EOW | Lauren → group | Issue board + written update: forecast, reserve use, blockers, next owner/due |
| Core integration sync 2×/week W4–10 | Devon, Linden, Valeriy → integration owners | 15-min call + contract diff; confirm fields before merge |
| Critical risk / failed gate same day | Discoverer → risk owner + Lauren | Chat + issue; owner triages same day; Lauren convenes if baseline/acceptance affected |
| Milestone W3/7/10/12 | Workstream owners → group | Demo scenarios; approve / conditional / rework + new date |
| Handoff W12 | Lauren → group + course evaluators | Package report, source, evidence, presentation via course channel |

## Lessons learned (Phase 2 artifacts)

| Observation | Consequence | Action / owner |
| --- | --- | --- |
| Phase 1 “Context” included 3 processes + stores | Could fail separate context requirement | Linden keeps both views; check F1–F6 |
| Phase 1 labour vs category total disagreed $200 | Obscures reserve headroom | Lauren reconciles rate×hours each cost review |
| Reroute can leave obsolete queue unless old dispatch cleared | Case looks both resolved and waiting | Devon keeps update-and-replay test in checklist |

## Budget (Phase 2 revised) — CAD

| Category | W1–3 | W4–7 | W8–10 | W11–12 | Total |
| --- | --- | --- | --- | --- | --- |
| Labour equivalent | 1,200 | 1,600 | 1,200 | 800 | **4,800** |
| LLM inference | 100 | 550 | 350 | 200 | **1,200** |
| Hosting and storage | 150 | 250 | 250 | 200 | **850** |
| Integration tooling | 50 | 100 | 500 | 150 | **800** |
| **Base work estimate** | 1,500 | 2,500 | 2,300 | 1,350 | **7,650** |
| Contingency reserve | 50 | 200 | 200 | 100 | **550** |
| **Cost baseline** | 1,550 | 2,700 | 2,500 | 1,450 | **8,200** |

- Labour model: **4 equivalent contributors × 5 h/week × 12 weeks × $20/h = $4,800** (20 pooled hours/week across five members)
- Phase 1 categories reduced to free reserve room ($200+$300+$150+$200)
- **Contingency $550:** $250 grounding/classification eval (R-01/R-03); $175 API/latency retests (R-02/R-06); $125 adapter rework (R-07). Lauren logs draws
- **Management reserve $300** outside baseline; group approval for unforeseen events
- **Total funding = 7,650 + 550 + 300 = 8,500**
- Assumes mock integrations + capped inference; gate reviews compare forecast vs baseline

## Risk (Phase 2)

### RBS
1 Product/engineering: 1.1 Grounding R-01, 1.2 Latency R-06, 1.3 Adapter R-07  
2 Operations/adoption: 2.1 Provider availability R-02, 2.2 Override friction R-08  
3 Business: 3.1 Lost/misrouted high-value leads R-03  
4 Delivery: 4.1 Schedule/scope R-04  
5 Data: 5.1 Sensitive input exposure R-05  

### Severity (L/M/H = 1/2/3; score = P×I)
Bands: monitor 1–2 · manage 3–4 · prioritize 6–9  

| | Low impact | Med impact | High impact |
| --- | --- | --- | --- |
| Med prob | R-08 (2) | R-02, R-04, R-06 (4) | R-01, R-05 (6) |
| Low prob | — | R-07 (2) | R-03 (3) |

Lauren reviews weekly. R-03 → immediate manual review when triggered.

### Register (owners + responses)

| Risk | P/I | Owner | Preventive | Trigger → contingency |
| --- | --- | --- | --- | --- |
| R-01 Unsupported policy answer | M/H | Matteo | Retrieve approved text; require evidence; abstain | Unsupported claim in eval → suppress, escalate, retest FAQ family |
| R-02 Provider throttling | M/M | Devon | Bound retries; cache; queue | Repeated throttle → alternate provider or human queue |
| R-03 Missed high-value buyer | L/H | Devon | Review ambiguous labels; buying vs support wording tests | High-budget enters support → notify sales ≤5 min |
| R-04 Scope growth | M/M | Lauren | Avoid unapproved adds; check deps/float weekly | Forecast > W12 → defer optional; group recovery choices |
| R-05 Sensitive input exposure | M/H | Valeriy | Minimize payloads; redact; restrict logs | Sensitive field outbound → suspend path, restrict, investigate |
| R-06 Slow agent response | M/M | Matteo | Profile; cache; cap reasoning passes | Inference >2.5 s → single pass or escalate + record timing |
| R-07 Adapter failure | L/M | Linden | Version contracts; validate; test receipts | Rejected webhook → pending manual dispatch; verify before replay |
| R-08 Override friction | M/L | Valeriy | Show reasoning, owner, override controls | Cannot complete override script → assisted handoff + usability retest |

## Testing (Phase 2 executed)

Environment: **Python 3.12.16**, SQLite, **six synthetic fixtures**.

### Static
`python static_check.py` on `pipeline.py` + `simulate.py`: AST rules for bare `except`, `eval`/`exec`, inline concatenated SQL → **2 modules, 0 findings**. Focused only—not full data-flow analysis.

### Dynamic (`python -m unittest -v` → **8/8 passed**)
| Area | Expectation | Result |
| --- | --- | --- |
| Grounding/intent | Q01→F01 answer; six fixture labels match | 2 passed |
| Dispatch | Q02 CRM; Q03 review; Q04 helpdesk; Q05/Q06 review; Q01 none | 1 passed |
| Replay/revised | Replay keeps 5 dispatches; corrected Q02 FAQ drops old CRM | 2 passed |
| Tx/integrity | Duplicate ID rolls back; orphan dispatch FK fail | 2 passed |
| Data minimization | Buyer email absent from persisted tables | 1 passed |

Also: `python pipeline.py` → `evidence/routes.txt` six joined rows.

### Explicitly unmeasured (must state in reports)
LLM accuracy, hallucination rate, hosted uptime, live API latency, dashboard usability, holdout >92%.

## ETL slice (Phase 2)

- **Selected:** schema-on-write **ETL** (not ELT)
- Unit of work: one inquiry; grounded answer ↔ FAQ; actionable case ↔ one current dispatch
- Tables: `faq`, `inquiry`, `dispatch` (routing slice of D1/D2)
- Cardinality: FAQ 1—N inquiry; inquiry 0–1 FAQ; inquiry 0–1 dispatch; FAQ resolution → **no** dispatch row
- Raw text/contact transient in demonstration
- Worked example: Q02 complete sales → CRM; Q03 incomplete → review_queue (full product would prompt; slice shows routing)
- Operational vision includes vector index + model retrieval + REST ack; **executable slice = deterministic rules + local destinations**

## Monte Carlo (same as evidence)

10,000 trials, seed **4105**, triangular O/M/P as in report / `evidence/simulation.txt`:  
**By W12 3.25% · P50 13.52 · P80 14.26 · P90 14.65** weeks.  
325/10000 met W12. Keep W12 constraint; at W3 test FAQ+mock handoff to revise C/D/F; defer optional polish; rerun. Model excludes resource contention/correlation. Reproduce `python simulate.py`.

## Modelling tools (Phase 2 wording)

**Graphviz** renders dependency/flow/schema figures; editable **DOT** accompany report. SQLite schema; Python tests + schedule model; Git + PRs + issue board; tag reviewed hand-in revision and retain evidence from that revision.

*(Current repo also uses Mermaid in Markdown — document both: Phase 2 Graphviz/DOT + living Mermaid in `docs/`.)*

## Conclusion priorities (Phase 2)

1. Prototype proved FAQ answer / CRM lead / helpdesk support on six fixtures; 8/8 tests; replay hygiene
2. Schedule risk: integration waits on C **and** D; Monte Carlo rarely hits W12
3. Next: early joint test of classifier+FAQ; revise estimates; protect integration/eval time within $8,500
