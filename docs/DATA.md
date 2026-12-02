# SmartRoute data design (Phase 2 ETL + application features)

## Difference from the Phase 2 report slice

Phase 2 §§12–14 define `faq`, `inquiry`, and `dispatch` for offline fixture ETL. That contract remains the batch path (`POST /batch`, `scripts/run_pipeline.py`).

The interactive product adds multi-turn qualification, HTTP mock receipts, and admin overrides. Those live in additive tables from `002_app_features.sql`. Batch fixtures that lack lead fields still route incomplete sales to `review_queue` in one shot; the chat API instead keeps the same case ID in `qualifying` until budget, urgency, company size, and contact are collected.

## ERD (logical)

```mermaid
erDiagram
    faq ||--o{ inquiry : grounds
    inquiry ||--o| dispatch : routes
    inquiry ||--o| case_state : tracks
    inquiry ||--o{ case_turn : history
    inquiry ||--o| lead_profile : qualifies
    inquiry ||--o{ dispatch_receipt : acks
    inquiry ||--o{ route_override : audits

    faq {
      TEXT faq_id PK
      TEXT answer
      TEXT phrase
    }
    inquiry {
      TEXT inquiry_id PK
      TEXT intent
      TEXT faq_id FK
    }
    dispatch {
      TEXT inquiry_id PK, FK
      TEXT destination
    }
    case_state {
      TEXT inquiry_id PK, FK
      TEXT status
      TEXT provider_mode
      TEXT updated_at
    }
    case_turn {
      INT turn_id PK
      TEXT inquiry_id FK
      TEXT role
      TEXT body_redacted
    }
    lead_profile {
      TEXT inquiry_id PK, FK
      INT budget
      INT company_size
      TEXT urgency
      TEXT contact
    }
    dispatch_receipt {
      INT receipt_id PK
      TEXT inquiry_id FK
      TEXT destination
      TEXT remote_id
      TEXT status
      INT attempt
    }
    route_override {
      INT override_id PK
      TEXT inquiry_id FK
      TEXT actor
      TEXT previous_destination
      TEXT new_destination
      TEXT reason
    }
```

## Data dictionary (application tables)

| Table.field | Meaning |
| --- | --- |
| `faq.title` | Readable source label shown as `Source: …` on grounded answers |
| `case_state.status` | `open` / `answered` / `qualifying` / `routed` / `review` / `taken_over` / `resolved` / `completed` / `error` |
| `case_state.routing_reason` | Why the case was opened (e.g. `unsupported_faq_no_approved_answer`) |
| `case_state.question_fingerprint` | Normalized question used to reuse one open support case on retry |
| `case_turn.body_redacted` | Conversation text with emails/phones scrubbed for ordinary views/logs |
| `lead_profile.contact` | Stored for CRM handoff only; admin JSON exposes `contact_on_file`, not the raw value |
| `dispatch_receipt.*` | Local persistence of outbound ack/failure, including retry attempts |
| `route_override.*` | Actor, timestamp, previous/new assignment, reason |

## Pipeline diagram

```mermaid
flowchart TD
    UI[Customer UI / POST /api/chat] --> Intake[cases.submit_turn]
    Batch[POST /batch fixtures] --> ETL[pipeline.process_batch]
    Intake --> Provider[provider.classify_and_retrieve]
    Provider -->|mock, openai, or gemini| Intent[intent + optional FAQ]
    Intent -->|FAQ hit| Answer[Persist answered + source]
    Intent -->|sales incomplete| Qual[Ask next field same case_id]
    Intent -->|sales complete| CRM[connectors → mock-crm]
    Intent -->|support no FAQ| HD[connectors → mock-helpdesk]
    Intent -->|review| RQ[review_queue receipt]
    CRM --> Receipts[dispatch_receipt]
    HD --> Receipts
    Admin[Admin UI override] --> Override[route_override + re-dispatch]
```
