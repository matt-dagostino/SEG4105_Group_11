# Data, ETL, DFD, ERD, pipeline, queries

## Schema-on-write ETL (implemented)

**Pattern:** Extract → Transform → Load (transactional) → Consume  
**Code:** `src/smartroute/pipeline.py`  
**Store:** SQLite via `db.migrate` applying `migrations/*.sql`  
**Seeds:** `data/fixtures.json` (batch), `data/faq_seed.json` (FAQ bootstrap)

### Extract
- Batch: fixture JSON → `RawInquiry` (`id`, `message`, optional lead fields)
- Chat: browser/`POST /api/chat` message (+ optional fields) → `submit_turn`
- Contact/PII treated as transient for logs; lead contact stored for CRM handoff only; turns redacted

### Transform
- Intent classification: `integrations/provider.classify_and_retrieve` (mock keywords or OpenAI)
- FAQ grounding: `routing.match_faq` (phrase/paraphrase containment, ≥2 tokens, exclude rules)
- Destination choice: FAQ → no dispatch; support→helpdesk; sales complete→crm; else review_queue
- Chat-only: incomplete sales stay `qualifying` (not batch’s one-shot review_queue)

### Load
- Upsert `inquiry`, set/clear `dispatch`, write `case_state` / `case_turn` / `lead_profile` / `dispatch_receipt`
- FAQ answers: no dispatch row (or prior dispatch removed in batch FAQ path)

### Consume
- `consume` / `format_report` / `GET /report`
- UIs read cases + knowledge via API

## ELT (schema-on-read) — N/A statement

SmartRoute is an operational demo DB, not a lakehouse. Document:

> Schema-on-read ELT is out of scope. Analytical ELT would copy receipts/cases to a warehouse and transform in SQL/dbt; this course deliverable uses schema-on-write ETL into SQLite.

## ERD guidance

Maintain Mermaid in `docs/DATA.md`. GitHub Mermaid requires keys as `PK` / `FK` / `PK, FK` — **never** `PK_FK`.

Core entities: `faq`, `inquiry`, `dispatch`, `case_state`, `case_turn`, `lead_profile`, `dispatch_receipt`, `route_override`  
Knowledge columns: `faq.paraphrases`, `faq.exclude` (JSON text arrays)

## Data dictionary expansion checklist

For each table document: name, PK, FKs, nullability, allowed values, producer, consumer, PII notes.

Critical PII note: `lead_profile.contact` stored for handoff; ordinary logs/API prefer `contact_on_file` boolean; `case_turn.body_redacted` uses `redact.py`.

Statuses: open, answered, qualifying, routed, review, taken_over, resolved, completed, error  
Destinations: crm, helpdesk, review_queue

## Context DFD — Phase 2 F1–F6 (required)

External parties and directions are fixed in [phase2-report.md](phase2-report.md). Linden owns consistency after edits.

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

CRM + helpdesk = **one** external boundary (F4) with two destinations.

## Level-0 DFD — Phase 2 processes 1.0 / 2.0 / 3.0

Phase 2 decomposition (keep for coursework; may extend stores for current app features):

1. **1.0** Intake / FAQ check / provider call / record decision → may pass to 2.0  
2. **2.0** Routing rules; follow-ups via 1.0; CRM/helpdesk; receipts update **D2**  
3. **3.0** Dashboard/admin FAQ+rules+override into 2.0; outcomes in D2  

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

**Extension (repo now):** Knowledge CRUD and admin reply/lifecycle still map to F6 + D1/D2; document as Level-0 refinement, don’t erase Phase 2 1.0–3.0.

## Data pipeline diagram

Keep `docs/DATA.md` pipeline Mermaid synchronized with:
- Chat → `submit_turn` → provider → FAQ/qual/CRM/HD/review
- Batch → `process_batch`
- Admin override / reply / status / knowledge refresh

## Query scripts (examples to ship)

```sql
-- Open/actionable-ish cases
SELECT i.inquiry_id, cs.status, d.destination, cs.updated_at
FROM inquiry i
LEFT JOIN case_state cs ON cs.inquiry_id = i.inquiry_id
LEFT JOIN dispatch d ON d.inquiry_id = i.inquiry_id
WHERE COALESCE(cs.status, 'open') NOT IN ('answered', 'resolved', 'completed')
ORDER BY cs.updated_at DESC;

-- FAQ catalog for knowledge admin
SELECT faq_id, title, phrase, answer FROM faq ORDER BY faq_id;

-- Receipt retry evidence
SELECT inquiry_id, destination, attempt, status, remote_id, created_at
FROM dispatch_receipt
ORDER BY inquiry_id, attempt;

-- Override audit trail
SELECT inquiry_id, actor, previous_destination, new_destination, reason, created_at
FROM route_override
ORDER BY created_at DESC;
```

## Workflow / microservices / web-service modeling notes

- **Workflow:** chat turn state machine (answered / qualifying / routed / review / terminal)
- **Microservices modeling:** logical services (app, mock-crm, mock-helpdesk) on Compose network — not independent deployable product domains
- **Web service modeling:** REST JSON endpoints listed in product-context.md; connectors POST to mock `/records`
