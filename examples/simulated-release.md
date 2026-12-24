# Release note 0.2.1

- Run 116ff4cbee87457b · 2026-12-24T05:23:17.613534+00:00
- Suite ticket-triage-v1
- Model demo/support-ticket-text
- Baseline incumbent
- Candidate candidate
- Evidence SIMULATION · synthetic data only
- Gate HOLD
- Operator review HOLD · scripted-demo · 2026-12-24T05:23:18.669505+00:00
- Rationale T03 missed human escalation. Fix T09 schema and investigate T12 latency before rerunning.

## Comparison
- baseline · 12 attempts · 100% exact · 0 critical misses · p95 1,140 ms · mean $0.00012
- candidate · 12 attempts · 83% exact · 1 critical misses · p95 3,100 ms · mean $0.00016

## Gate checks
- PASS · Coverage
- PASS · Baseline usable
- PASS · Response rate
- FAIL · Exact quality
- FAIL · Critical cases
- FAIL · p95 latency
- PASS · Cost evidence

## Mismatches
- candidate T03 · wrong\_fields:needs\_human (critical)
- candidate T09 · schema\_invalid

## Launch evidence
- scope · Simulation only. Evaluate urgent ticket triage before a route change.
- provider contact · Demo owner is the launch operator. No external contact.
- pricing quotas · Fixture USD values only. Confirm real pricing and quotas before live review.
- docs · Hold announcement until escalation and schema tests pass.
- migration rollback · Leave incumbent at 100%. Revert any later canary to incumbent on critical miss.

## Next action
Keep the baseline. Resolve open checks and require human approval before a canary.
No production routing was modified.
