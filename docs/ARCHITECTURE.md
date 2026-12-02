# System Architecture

## 1. Architectural Style
Pattern: Cloud-Native Modular Agentic Pipeline with Event/API Integrations
- **Rationale:** Separates triage, FAQ grounding, lead qualification, routing, and admin oversight so support replies stay fast while CRM/helpdesk integrations and human-in-the-loop escalations stay decoupled. The Docker demo is a single `app` process plus mock CRM/helpdesk HTTP services (not independently deployed microservices).

## 2. Component Interaction Diagram (Mermaid)
```mermaid
flowchart LR
    Customer[Customer] -->|Inquiry, qualification| Triage[1.0 Triage and Answer]
    Triage -->|Answer, follow-up, status| Customer
    CRM[CRM / Helpdesk] <-->|Lead or ticket + receipt/failure| Route[2.0 Route and Track]
    FAQ[(FAQ Knowledge Base)] -->|Approved text| Triage
    LLM[LLM Provider API] <-->|Intent / candidate reply| Triage
    Triage -->|Intent + fields| Route
    Support[Support Agent] <-->|Escalated ticket + resolution| Route
    Sales[Sales Representative] <-->|Qualified lead + outcome| Route
    Manage[3.0 Manage and Report] -->|FAQ edits + override| Route
    Manage -->|FAQ updates| FAQ
    Admin[Admin] <-->|Case view, FAQ, override, performance report| Manage
```

Graphviz DOT sources for the Phase 2 figures live in [`docs/models/`](models/).

## 3. Data Flow & Execution Lifecycle
1. **Ingestion:** Customers submit through `/ui` → `POST /api/chat`, or the Phase 2 contract `POST /inquiries` / `POST /batch`.
2. **Processing:** `cases.submit_turn` classifies via `integrations/provider.py` (mock by default, optional OpenAI), grounds approved FAQ text, collects missing lead fields across turns, and dispatches through HTTP connectors (`/records` for CRM, `/tickets` for helpdesk) with idempotent receipts.
3. **Persistence & Response:** SQLite stores inquiry/dispatch plus case history, receipts and overrides. `GET /cases/{id}` returns case state and the latest receipt. Admin UI can override destinations (shows previous/new **owner**) with `X-Admin-Token`. See [DATA.md](DATA.md).

## 4. Architecture Decision Records (ADRs)
- **ADR-01 (Cloud-Native Web Architecture over Native Mobile / On-Premise):** SmartRoute AI is scoped as a cloud-native web platform and admin dashboard rather than on-premise deployments or native iOS/Android apps, reducing deployment overhead within the 12-week schedule and $8,500 CAD budget.
- **ADR-02 (Approved-text grounding & escalate when missing):** Routine support responses are grounded in approved FAQ sources (phrase/paraphrase match). When evidence is insufficient, the system opens a helpdesk case instead of inventing policy text (R-01). Confidence-threshold ML scoring is a future option, not part of the Phase 2 executable slice.
- **ADR-03 (Provider adapter & PII minimization):** Classification uses `PROVIDER_MODE=mock` by default or optional OpenAI. Payloads are minimized and customer turns are redacted in logs/history (R-02, R-05, R-06). A secondary Anthropic fallback is **not** implemented in this repo; retain the mock contract if a vendor slips.
