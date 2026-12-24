# Changelog

## 0.2.1 · Release review

- Use accurate summation for reported costs so the stored example replays consistently across supported Python versions.
- Documented the offline report, a comparison of the nine other matching cases in the UI and clearer critical handoff labels.
- Excluded skipped calls from coverage. Reject duplicate request fields and non-finite numbers. Check both database tables during health probes. Release the active slot if the worker cannot start.
- Added regression tests for the saved demo, worker failure, malformed input and review storage. Verified 31 tests on Python 3.12 and 3.13 and the local browser workflow. Expanded the CI configuration to cover Python 3.10–3.13.

## 0.2.0 · Operator review and verification

- Added a protected one-time operator review, saved rationale, review-aware exports and case-level drilldown. Old runs remain readable, with no retroactive canary approvals.
- Added a fresh live catalog check, exact model/provider-name checks, both-route cost coverage, approved fixture fingerprint, strict JSON parsing, shared billing stop and explicit skipped counts. Paid CLI mode is retired. The remaining live path requires an operator attestation and server key.
- Improved responsive layout, keyboard focus, live acknowledgment reset, stale metadata clearing and error recovery. Added optional browser QA, synthetic exports and refreshed public catalog.
- 27 offline tests passed on each of Python 3.12 and 3.13. Local Chromium, axe, restore and failure drills passed. [Verification](docs/05-STACK.md) and [outstanding gates](docs/02-CHECKPOINTS.md). No paid calls or deployment.

## 0.1.0 · Initial local baseline
- Added protected provider onboarding intake, public metadata discovery, versioned run history, paired evals and release notes.
- Verified 18 offline/unit/HTTP tests and backup/readback. Confirmed real public catalog response separately; no live inference, external CI, staging, or production deployment.
- Added ordered requirements, checkpoints, endpoint contracts, tradeoffs and compatibility documents, reusable launch standard and Codex knowledge-transfer brief.
