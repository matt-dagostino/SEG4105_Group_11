# Data flow diagrams

Phase 2 flows **F1–F6** are the context diagram. CRM and helpdesk are one external integration boundary (F4) with two destinations. The support agent is not the sales representative. Linden owns consistency of these views.

Phase 2 Level-0 is processes **1.0 / 2.0 / 3.0**. The current app adds knowledge CRUD and admin reply/lifecycle; those still enter through the administrator (F6) and the FAQ and case stores. They do not replace 1.0–3.0.

Graphviz sources from the Phase 2 package: `docs/models/context.dot`, `docs/models/level0.dot`.

## Context diagram

| ID | External | Into SmartRoute | Out of SmartRoute |
| --- | --- | --- | --- |
| F1 | Customer | Inquiry, qualification replies | Grounded answer, follow-up, or routing status |
| F2 | Support agent | Resolution and feedback | Escalated ticket and context |
| F3 | Sales representative | Lead outcome | Qualified lead and handoff context |
| F4 | CRM / helpdesk | Customer history; receipt or failure | Lead or ticket record |
| F5 | LLM provider | Predicted intent or candidate reply | Minimized prompt and approved context |
| F6 | Administrator | FAQ edits, rules, override requests | Case view and performance reports |

```mermaid
flowchart LR
  Customer((F1 Customer))
  Support((F2 Support agent))
  Sales((F3 Sales rep))
  Integ((F4 CRM / helpdesk))
  LLM((F5 LLM provider))
  Admin((F6 Administrator))
  SR[SmartRoute AI]

  Customer -->|inquiry / qual replies| SR
  SR -->|answer / follow-up / status| Customer
  Support -->|resolution / feedback| SR
  SR -->|escalated ticket + context| Support
  Sales -->|lead outcome| SR
  SR -->|qualified lead + context| Sales
  Integ -->|history / receipt or failure| SR
  SR -->|lead or ticket record| Integ
  LLM -->|intent or candidate reply| SR
  SR -->|minimized prompt + approved context| LLM
  Admin -->|FAQ edits / rules / override| SR
  SR -->|case view / reports| Admin
```

## Level-0

1. **1.0** receives the question, checks the FAQ, may call the provider, and records the decision. If evidence is insufficient or a buyer still needs qualification, the turn passes to **2.0**.
2. **2.0** applies routing rules. Missing sales fields return a follow-up through 1.0. A complete lead goes to CRM. Unresolved support goes to helpdesk. Receipts and outcomes update **D2**.
3. **3.0** reads D2 for the dashboard. Admin FAQ and rule edits, plus manual override, go back into 2.0. The outcome is stored in D2.

```mermaid
flowchart TB
  Customer --> P1[1.0 Receive and ground]
  P1 <--> LLM
  P1 --> D1[(D1 FAQ)]
  P1 --> D2[(D2 Case and routing records)]
  P1 -->|insufficient or sales| P2[2.0 Route and hand off]
  P2 --> D2
  P2 --> CRM
  P2 --> HD
  Admin --> P3[3.0 Manage and report]
  P3 --> D1
  P3 --> D2
  P3 -->|override| P2
```

Logical stores: **D1** FAQ knowledge (`faq`), **D2** cases and routing (`inquiry`, `dispatch`, `case_state`, `case_turn`, `lead_profile`, `dispatch_receipt`, `route_override`). Routing rules live in code (`routing.py`, `provider.py`), not in a separate table.
