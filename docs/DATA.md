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

### Field dictionary (migrations 001–005)

| Table | Column | Key | Null | Allowed / notes | Producer | Consumer | PII |
| --- | --- | --- | --- | --- | --- | --- | --- |
| faq | faq_id | PK | no | Stable id (seed `F##` or admin `KB-…`) | seed / knowledge CRUD | match, citation | no |
| faq | answer | | no | Approved text returned verbatim | seed / admin | chat citation | no |
| faq | phrase | | no, default `''` | Primary match phrase (002) | seed / admin | `match_faq` | no |
| faq | title | | no, default `''` | Source label (003) | seed / admin | `Source:` line | no |
| faq | paraphrases | | no, default `[]` | JSON string array (005) | admin | `match_faq` | no |
| faq | exclude | | no, default `[]` | JSON string array; hit is rejected (005) | admin | `match_faq` | no |
| inquiry | inquiry_id | PK | no | `SR-####` support, `C-…` sales, or client id | chat / batch | all case reads | no |
| inquiry | intent | | no | `support` / `sales` / `review` | classifier | routing | no |
| inquiry | faq_id | FK → faq | yes | Set only when intent is support and an FAQ grounded the turn | FAQ match | report | no |
| dispatch | inquiry_id | PK, FK → inquiry | no | At most one current destination | routing | inbox, report | no |
| dispatch | destination | | no | `crm` / `helpdesk` / `review_queue` | routing / override | connectors | no |
| case_state | inquiry_id | PK, FK | no | One lifecycle row per inquiry | `submit_turn` | inbox, detail | no |
| case_state | status | | no | `open` `answered` `qualifying` `routed` `review` `taken_over` `error` `resolved` `completed` | chat / admin | filters | no |
| case_state | provider_mode | | no | `mock` default; `openai` or `gemini` when that provider answered | provider | `/health`, case detail | no |
| case_state | created_at, updated_at | | no | UTC ISO-8601 | app | sort | no |
| case_state | routing_reason | | yes | Why the case opened or was answered | chat | case detail | no |
| case_state | question_fingerprint | | yes | Normalized text used to reuse an open helpdesk case | chat | reuse lookup | message text, redacted upstream |
| case_turn | turn_id | PK | no | Autoincrement | chat / admin reply | thread | no |
| case_turn | inquiry_id | FK | no | | app | thread | no |
| case_turn | role | | no | `customer` / `assistant` / `system` / `admin` | app | thread | no |
| case_turn | body_redacted | | no | Emails and phones scrubbed by `redact.py` | app | thread, logs | minimized |
| case_turn | created_at | | no | UTC ISO-8601 | app | order | no |
| lead_profile | inquiry_id | PK, FK | no | | qualification | CRM payload | no |
| lead_profile | budget, company_size | | yes | Positive integers when present | UI or text parse | CRM | no |
| lead_profile | urgency | | yes | Free-text window | UI or text parse | CRM | no |
| lead_profile | contact | | yes | Email for CRM handoff only | UI or text parse | outbound CRM mock | **yes** — API shows `contact_on_file`, not the raw value |
| dispatch_receipt | receipt_id | PK | no | One row per attempt | connector | audit | no |
| dispatch_receipt | inquiry_id | FK | no | | connector | retry evidence | no |
| dispatch_receipt | destination | | no | `crm` / `helpdesk` / `review_queue` | connector | audit | no |
| dispatch_receipt | remote_id | | yes | Mock record id when acknowledged | connector | chat reference | no |
| dispatch_receipt | status | | no | `acknowledged` / `failed` / `pending` | connector | retry | no |
| dispatch_receipt | attempt | | no | 1 then 2 on lost ack | connector | idempotency tests | no |
| dispatch_receipt | detail, created_at | | detail yes | Failure text; timestamp required | connector | audit | no |
| route_override | override_id | PK | no | | admin override | audit | no |
| route_override | inquiry_id | FK | no | | admin | audit | no |
| route_override | actor | | no | Named admin actor | admin | audit | operator id |
| route_override | previous_destination | | yes | Destination before the change | admin | audit | no |
| route_override | new_destination | | no | `crm` / `helpdesk` / `review_queue` | admin | re-dispatch | no |
| route_override | reason, created_at | | no | Required reason and timestamp | admin | audit | no |
| case_counter | name | PK | no | `support` | migration | id allocator | no |
| case_counter | next_value | | no | Next `SR-####` integer; seed starts at 1042 | chat | id allocator | no |

Owners: `crm` → Sales, `helpdesk` → Support agent, `review_queue` → Human review.

## Schema-on-read ELT

Schema-on-read ELT is **not implemented**. SmartRoute is an operational SQLite demo, not a lakehouse. Analytical ELT would copy receipts and cases into a warehouse and transform them later (for example with dbt). This deliverable uses schema-on-write ETL: extract fixtures or a chat turn, transform intent/FAQ/destination, load inside a SQLite transaction, then consume via `/report` and the UIs.

## Query scripts

Runnable examples: [docs/queries/cases.sql](queries/cases.sql) (open cases, FAQ catalog, receipt retries, override audit).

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
    Intent -->|gemini general chat| ChatAns[Answer in chat, no case]
    CRM --> Receipts[dispatch_receipt]
    HD --> Receipts
    Admin[Admin UI override] --> Override[route_override + re-dispatch]
```
