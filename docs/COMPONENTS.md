# Software Components

## 1. Component Inventory
| Component/Module | Directory / File Path | Primary Responsibility | Key Dependencies | Status |
| --- | --- | --- | --- | --- |
| HTTP API + static UI | `src/smartroute/api.py`, `src/smartroute/static/` | Customer chat, admin dashboard, Phase 2 batch routes | SQLite, provider, connectors | working |
| Multi-turn intake | `src/smartroute/cases.py` | Case IDs, qualification turns, overrides, receipts | routing, provider, connectors | working |
| Intent + FAQ retrieval | `src/smartroute/integrations/provider.py`, `routing.py`, `mock_llm.py` | Classify and ground against approved FAQ seed | `PROVIDER_MODE`, optional `OPENAI_API_KEY` or `GEMINI_API_KEY` | working (mock default) |
| Batch ETL slice | `src/smartroute/pipeline.py` | Fixture extract/transform/load/consume | SQLite migrations | working |
| CRM/helpdesk connectors | `src/smartroute/integrations/connectors.py` | Outbound HTTP handoff + retry | `CRM_URL`, `HELPDESK_URL` | working |
| Mock CRM/helpdesk | `integrations/mock_connectors_server.py` | Idempotent local destination receipts | Compose services | working |
| Schedule simulation | `scripts/simulate.py` | Monte Carlo coursework model | stdlib | working |
| Admin auth | `api.py` `X-Admin-Token` / `ADMIN_TOKEN` | Authorize override and case listing | env config | working |

## 2. External Interfaces & APIs
- **Customer:** `GET /ui`, `POST /api/chat`, `GET /api/cases/{id}`, `GET /cases/{id}` (state + receipt)
- **Admin:** `GET /admin`, `GET /api/admin/cases`, `POST /api/admin/cases/{id}/override` (token; returns new owner), `GET /api/admin/report`
- **Phase 2 contract / ETL:** `POST /inquiries` (202 pending + `status_url` for handoffs; 200 FAQ answer), `POST /batch`, `GET /inquiries/{id}`, `GET /report`
- **Mocks:** `mock-crm:8091/records`, `mock-helpdesk:8092/tickets` (Idempotency-Key)
- **Health:** `GET /health` exposes `provider_mode`
- **Models:** `docs/models/*.dot`, `docs/models/web_sequence.py`
