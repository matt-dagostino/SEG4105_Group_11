# Project communication plan

**Lead for budget and communications:** Lauren Hong (A/R).
Channels below match the Phase 2 plan. Slack and email are placeholders if the group is not already using them; GitHub remains the record.

| Message / timing | Owner → audience | Channel / action |
| --- | --- | --- |
| Weekly status, end of week | Lauren → group | Issue board plus a written update: forecast, reserve use, blockers, next owner and due date |
| Core integration sync, twice a week in W4–W10 | Devon, Linden, Valeriy → integration owners | 15-minute call and a contract diff; confirm fields before merge |
| Critical risk or failed gate, same day | Discoverer → risk owner and Lauren | Chat plus a GitHub issue; owner triages the same day; Lauren convenes the group if the baseline or acceptance targets are affected |
| Milestones W3, W7, W10, W12 | Workstream owners → group | Demo the scenarios; decision is approve, conditional, or rework with a new date |
| Handoff, week 12 | Lauren → group and course evaluators | Package the report, source, evidence, and presentation through the course channel |

## Artifacts

- **Agenda:** milestone demos list the scenario, the owner, and the evidence path (`evidence/` or a test name).
- **Decision log:** Lauren records scope, baseline, and acceptance changes before they take effect (see change control in [SCOPE.md](SCOPE.md)).
- **Risk update:** weekly review of R-01–R-08. On a trigger, the owner records evidence, activates the contingency, and proposes a residual rating. R-03 gets immediate manual review when it triggers.

## Working agreements

One GitHub issue per acceptance scenario. A second member reviews the change and the evidence. Done means expected result, observed result, and a reproducible command or recording.
