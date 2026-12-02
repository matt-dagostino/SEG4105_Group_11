# Budget, reserves, risk, Monte Carlo — Phase 2 aligned

**Canon:** [phase2-report.md](phase2-report.md). Do not replace these figures with older skill drafts.

## Budget Estimate / Baseline / Reserves (CAD)

| Category | W1–3 | W4–7 | W8–10 | W11–12 | Total |
| --- | --- | --- | --- | --- | --- |
| Labour equivalent | 1,200 | 1,600 | 1,200 | 800 | **4,800** |
| LLM inference | 100 | 550 | 350 | 200 | **1,200** |
| Hosting and storage | 150 | 250 | 250 | 200 | **850** |
| Integration tooling | 50 | 100 | 500 | 150 | **800** |
| Base work estimate | 1,500 | 2,500 | 2,300 | 1,350 | **7,650** |
| Contingency reserve | 50 | 200 | 200 | 100 | **550** |
| **Cost baseline** | 1,550 | 2,700 | 2,500 | 1,450 | **8,200** |

### How the ceiling is preserved
- Labour: **4 equiv × 5 h/week × 12 weeks × $20/h = $4,800** (20 pooled hours/week across five named members)
- Phase 1 category totals reduced ($200+$300+$150+$200) to fund reserves
- **Contingency $550** (inside baseline): $250 R-01/R-03 · $175 R-02/R-06 · $125 R-07  
  Lauren logs each draw (risk, amount, remaining)
- **Management reserve $300** outside baseline; **group approval** for unforeseen events; transfer into revised baseline when approved
- **Total = 7,650 + 550 + 300 = 8,500**
- Assumes mock integrations + capped inference; gate reviews compare committed + forecast vs baseline

### Report sections to produce
1. Budget Estimate Report — categories, basis, Phase 1 reconciliation  
2. Budget Baseline — time-phased $8,200 table  
3. Contingency Reserve — $550 purpose + draw log template  
4. Management Reserve — $300 authority + approval record  

## Risk Breakdown Structure (Phase 2)

```
1 Product and engineering
   1.1 Grounding R-01
   1.2 Response latency R-06
   1.3 Adapter compatibility R-07
2 Operations and adoption
   2.1 Provider availability R-02
   2.2 Human override friction R-08
3 Business outcomes
   3.1 Lost or misrouted high-value leads R-03
4 Project delivery
   4.1 Schedule and scope growth R-04
5 Data handling
   5.1 Exposure of sensitive inputs R-05
```

## Severity matrix (Phase 2 scoring)

Probability/Impact: Low=1, Medium=2, High=3. Score = P×I.  
Monitor **1–2** · Actively manage **3–4** · Prioritize **6–9**.

| Prob \\ Impact | Low (1) | Medium (2) | High (3) |
| --- | --- | --- | --- |
| Medium (2) | R-08 (2) | R-02, R-04, R-06 (4) | R-01, R-05 (6) |
| Low (1) | — | R-07 (2) | R-03 (3) |

**Review rule:** Lauren reviews weekly. On trigger, owner records evidence, activates contingency, proposes residual rating. **R-03** gets immediate manual review when triggered.

## Risk register + response (exact Phase 2)

| Risk | P/I | Owner | Preventive | Trigger → contingency |
| --- | --- | --- | --- | --- |
| R-01 Unsupported policy answer | M/H | Matteo | Approved text + evidence; abstain if missing | Unsupported claim in eval → suppress, escalate, retest FAQ family |
| R-02 Provider throttling | M/M | Devon | Bound retries; cache; queue | Repeated throttle → alternate provider or human queue |
| R-03 Missed high-value buyer | L/H | Devon | Ambiguous-label review; buying vs support tests | High-budget in support → notify sales within 5 minutes |
| R-04 Scope growth | M/M | Lauren | No unapproved adds; weekly deps/float | Forecast > W12 → defer optional; group recovery options |
| R-05 Sensitive input exposure | M/H | Valeriy | Minimize payloads; redact; restrict logs | Sensitive field in outbound sample → suspend path, restrict, investigate |
| R-06 Slow agent response | M/M | Matteo | Profile; cache; cap reasoning passes | Inference >2.5 s → single pass or escalate + record timing |
| R-07 Adapter failure | L/M | Linden | Version contracts; validate; receipt tests | Rejected webhook → pending manual dispatch; verify before replay |
| R-08 Override friction | M/L | Valeriy | Show reasoning, owner, override UI | Override script fails → assisted handoff + usability retest |

All eight are **open planning risks** unless the user updates status.

## Monte Carlo (open source)

- Tool: `scripts/simulate.py` (not Crystal Ball / Primavera)
- Evidence: `evidence/simulation.txt`
- Network matches Phase 2 A–I with parallel C/D/E join at F
- Seed **4105**, **10,000** triangular samples

| By W12 | P50 | P80 | P90 |
| --- | --- | --- | --- |
| **3.25%** (325/10000) | **13.52 w** | **14.26 w** | **14.65 w** |

**Phase 2 action:** Keep W12 as constraint; at W3 exercise one FAQ lookup + one mock handoff to revise C/D/F; defer optional polish; rerun. Model excludes contention/correlation; does not estimate historical velocity.

## Risk Analysis Portfolio package

Ship together: RBS + severity matrix + register/response + residual notes + Monte Carlo section + contingency mapping ($550 lines).
