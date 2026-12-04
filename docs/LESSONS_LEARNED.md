# Lessons learned

Phase 2 observations stay as recorded. Product-era notes are addenda; they do not replace the Phase 2 rows.

## Phase 2

| Observation | Consequence | Action / owner |
| --- | --- | --- |
| Phase 1 “Context” figure included 3 processes and stores | Could fail a requirement for a separate context diagram | Linden keeps context and Level-0 as separate views and checks F1–F6 after edits |
| Phase 1 labour and the category total disagreed by $200 | Reserve headroom is hard to see | Lauren reconciles rate × hours at each cost review |
| A reroute can leave an obsolete queue row unless the old dispatch is cleared | A case can look both resolved and waiting | Devon keeps the update-and-replay test on the checklist |

## Addenda (current repo)

| Observation | Consequence | Action |
| --- | --- | --- |
| Batch ETL sends incomplete sales (Q03) to `review_queue` in one shot; chat keeps the same case in `qualifying` | A demo that only replays fixtures will not show multi-turn qualification | Say which path the evidence used |
| FAQ rows edited in Knowledge are in SQLite; seed JSON is the bootstrap | A volume wipe reloads the seed and drops admin FAQs | Document `docker compose down` versus `down -v` |
| Mock provider is the keyless default | Live-model outages do not block the graded demo | Keep `PROVIDER_MODE=mock` as the default; treat OpenAI and Gemini as optional |
| Gemini mode answers greetings and general questions in chat; mock mode opens `review_queue` | The Phase 2 “hello” case and the Gemini demo disagree on purpose | Tests force mock. State the mode on the health badge |
| Mermaid ERD keys must be `PK` / `FK`, not `PK_FK` | GitHub will not render the diagram | Keep the DATA.md erDiagram on that syntax |
