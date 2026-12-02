# System Architecture

## 1. Architectural Style
Pattern: Cloud-Native Modular Agentic Pipeline with Event/API Integrations
- **Rationale:** Separates triage, RAG grounding, lead qualification, routing, and admin oversight so latency-sensitive support replies stay fast (< 3.0s) while keeping CRM/helpdesk integrations and human-in-the-loop escalations decoupled and maintainable.

## 2. Component Interaction Diagram (Mermaid)
```mermaid
flowchart LR
    Customer[Customer] -->|Inquiry, ticket| Triage[1.0 Triage and Answer]
    Triage -->|Answer, status| Customer
    CRM[CRM / Helpdesk] <-->|Ticket, lead records & Customer history| Triage
    FAQ[(FAQ Knowledge Base)] -->|FAQ entries| Triage
    LLM[LLM Provider API] <-->|Prompt, context & Reply, intent class| Triage
    Triage -->|Ticket Record| TicketLog[(Ticket Log)]
    TicketLog -->|Ticket Details & Outcome Update| Route[2.0 Route and Track]
    Support[Support Agent] <-->|Escalated Ticket & Resolution, feedback| Route
    Sales[Sales Representative] <-->|Qualified Lead & Lead Outcome| Route
    Routing[(Routing Rules)] -->|Routing Rules| Route
    Manage[3.0 Manage and Report] -->|Rules Updates| Routing
    Manage -->|FAQ Updates| FAQ
    TicketLog -->|Ticket Stats| Manage
    Admin[Admin] <-->|Rules, FAQ & Performance Reports| Manage
```

## 3. Data Flow & Execution Lifecycle
1. **Ingestion:** Customers submit inquiries through `/ui` → `POST /api/chat` (or Phase 2 `POST /batch` fixtures).
2. **Processing:** `cases.submit_turn` classifies via `integrations/provider.py` (mock by default, optional OpenAI), grounds approved FAQ text, collects missing lead fields across turns, and dispatches through HTTP connectors to mock CRM/helpdesk services.
3. **Persistence & Response:** SQLite stores inquiry/dispatch plus case history, receipts and overrides. Admin UI can override destinations with `X-Admin-Token`. See [DATA.md](DATA.md).

## 4. Architecture Decision Records (ADRs)
- **ADR-01 (Cloud-Native Web Architecture over Native Mobile / On-Premise):** SmartRoute AI is scoped as a cloud-native web platform and admin dashboard rather than on-premise deployments or native iOS/Android apps, reducing deployment overhead within the 12-week schedule and $8,500 CAD budget.
- **ADR-02 (RAG Grounding & Confidence Escalation):** Routine support responses are grounded in approved FAQ/documentation sources with confidence thresholds and human escalation fallbacks to mitigate hallucination risks (R-01).
- **ADR-03 (Multi-Provider LLM Fallback & PII Sanitization):** Request caching, async handling, fallback to a secondary LLM provider (OpenAI / Anthropic), and input PII sanitization protect reliability, latency (< 3.0s), and data privacy (R-02, R-05, R-06).