# Risk analysis portfolio

Risk IDs **R-01 through R-08** are the Phase 2 register. They stay **open planning risks** until the group updates status. Lauren reviews the register weekly. When a trigger fires, the owner records evidence, activates the contingency, and proposes a residual rating. **R-03** gets immediate manual review when it triggers.

Contingency dollars that back these responses are in [BUDGET.md](BUDGET.md) ($550). Schedule quantitative analysis is the Monte Carlo section below.

## Risk breakdown structure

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

## Severity matrix

Probability and impact: Low = 1, Medium = 2, High = 3. Score = P × I.

- Monitor: 1–2
- Actively manage: 3–4
- Prioritize: 6–9

| Prob \ Impact | Low (1) | Medium (2) | High (3) |
| --- | --- | --- | --- |
| Medium (2) | R-08 (2) | R-02, R-04, R-06 (4) | R-01, R-05 (6) |
| Low (1) | — | R-07 (2) | R-03 (3) |

## Register and response matrix

| Risk | P/I | Owner | Preventive | Trigger → contingency |
| --- | --- | --- | --- | --- |
| R-01 Unsupported policy answer | M/H | Matteo | Retrieve approved text; require evidence; abstain | Unsupported claim in eval → suppress, escalate, retest that FAQ family |
| R-02 Provider throttling | M/M | Devon | Bound retries; cache; queue | Repeated throttle → alternate provider or human queue |
| R-03 Missed high-value buyer | L/H | Devon | Review ambiguous labels; buying-versus-support tests | High-budget inquiry lands in support → notify sales within 5 minutes |
| R-04 Scope growth | M/M | Lauren | No unapproved adds; weekly check of dependencies and float | Forecast past week 12 → defer optional work; group chooses a recovery |
| R-05 Sensitive input exposure | M/H | Valeriy | Minimize payloads; redact; restrict logs | Sensitive field in an outbound sample → suspend that path, restrict access, investigate |
| R-06 Slow agent response | M/M | Matteo | Profile; cache; cap reasoning passes | Inference over 2.5 s → single pass or escalate, and record the timing |
| R-07 Adapter failure | L/M | Linden | Version the contracts; validate; test receipts | Rejected webhook → leave pending for manual dispatch; verify before replay |
| R-08 Override friction | M/L | Valeriy | Show reasoning, owner, and override controls | Operator cannot finish the override script → assisted handoff and a usability retest |

## Residual notes

No residual scores are claimed. The local demo mitigates R-02 by defaulting to the keyless mock provider, R-05 by redacting turns and hiding raw contact behind `contact_on_file`, and R-07 by persisting mock receipts and retrying a lost ack. Those are design controls, not a closed risk status.

## Monte Carlo

Tool: `scripts/simulate.py` (open-source Python). Crystal Ball and Primavera were **not** used.

Network: A→B→(C|D|E)→F→G→H→I, same as [NETWORK.md](NETWORK.md). Seed **4105**, **10,000** triangular trials.

| By week 12 | P50 | P80 | P90 |
| --- | --- | --- | --- |
| **3.25%** (325/10000) | **13.52 weeks** | **14.26 weeks** | **14.65 weeks** |

Evidence file: `evidence/simulation.txt`. Reproduce with `python scripts/simulate.py` or `docker compose --profile simulate run --rm simulate`.

Phase 2 action: keep week 12 as the constraint; at week 3 run one FAQ lookup and one mock handoff and revise C, D, and F if needed; defer optional polish; rerun. The model excludes contention and correlation and does not estimate historical velocity.
