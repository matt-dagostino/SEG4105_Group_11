# Project network diagram

Durations below are **most-likely elapsed weeks**, not person-weeks. Activity E has **1 week** of float. Critical paths are A–B–C–F–G–H–I and A–B–D–F–G–H–I (12 weeks most-likely). F starts at max(7, 7, 6) = 7. A slip on C or D moves the finish unless the group recovers it.

```mermaid
flowchart LR
  A[A Scope 1w] --> B[B Architecture 2w]
  B --> C[C Classifier 4w]
  B --> D[D FAQ 4w]
  B --> E[E Qualification 3w float1]
  C --> F[F Integration 2w]
  D --> F
  E --> F
  F --> G[G Dashboard 1w]
  G --> H[H Evaluation 1w]
  H --> I[I Fixes 1w]
```

| ID | Work | Pred | Early window | Float |
| --- | --- | --- | --- | --- |
| A | Scope and acceptance | — | 0–1 | 0 |
| B | Architecture and contracts | A | 1–3 | 0 |
| C | Classifier and routing | B | 3–7 | 0 |
| D | FAQ ingestion and retrieval | B | 3–7 | 0 |
| E | Lead qualification | B | 3–6 | 1 |
| F | CRM and helpdesk integration | C, D, E | 7–9 | 0 |
| G | Dashboard integration and override | F | 9–10 | 0 |
| H | System evaluation | G | 10–11 | 0 |
| I | Fixes and handoff | H | 11–12 | 0 |

Monte Carlo uses the same A→B→(C|D|E)→F→G→H→I graph with triangular optimistic / most-likely / pessimistic durations in `scripts/simulate.py`. Evidence: `evidence/simulation.txt` (seed 4105, 10,000 trials; P(finish ≤ 12) **3.25%**, P50 **13.52**, P80 **14.26**, P90 **14.65**). Phase 2 action: keep week 12 as the constraint, exercise one FAQ lookup and one mock handoff at W3, defer optional polish, and rerun. The model excludes resource contention and correlation.
