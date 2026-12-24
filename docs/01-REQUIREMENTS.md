# 01 · Requirements

**User:** model-provider launch operator who must decide whether a candidate endpoint is safe to canary.
**Problem:** provider metadata, benchmark outcomes, price/quotas, rollout plans and release docs need to resolve to one reproducible launch record, rather than separate spreadsheets and chats.
**Source:** [OpenRouter Provider Operations & Support Engineer JD](https://jobs.ashbyhq.com/openrouter/58dd70b9-f387-4ba1-8bee-1033f91e76ee). It explicitly combines internal tooling/evals with model-provider launches and migrations. The app is independent; it does not replicate OpenRouter internals.

## Must have in the first usable release
- R1 Intake: operator captures version, explicit model, incumbent/candidate route, scope, owner, pricing/quotas, docs, migration/rollback.
- R2 Discovery: retrieve current public endpoint metadata; label stale/unavailable information and never infer capability from the model name.
- R3 Evaluation: same synthetic labels for both providers; exact JSON shape and semantic fields, critical cases, response rate, measured latency and reported USD cost; no fallback during a comparison.
- R4 Decision: hold on a critical failure, insufficient sample, degraded quality, slow latency, or missing cost; passing results require documentation and human review, not automatic ship.
- R5 Traceability: save the launch scope, candidate and incumbent, check process, case-level results and timestamp; export evidence and release notes. Never disguise simulations as live provider evidence.
- R6 Safe operation: auth on operator endpoints, private hosting by default, server-side key, at most 24 calls/run and two live runs/day, no unexpected outreach, deploy or spending.
- R7 Recovery and handoff: offline CI and smoke tests, backup and restore test, known fallback route, setup and runbook.

## Deferred
Image/audio/video/embedding/rerank adapters; customer traffic; shared public service; provider SLA claims; external uptime/alerts and managed identity require a deliberate deployment. A text-only acceptance suite cannot certify any other modality.
