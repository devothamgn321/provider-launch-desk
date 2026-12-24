# 02 · Acceptance checkpoints

The Python release is **0.2.1**. The [public simulation](08-PUBLIC-DEMO.md) runs separately. Keep the incumbent for any real traffic. The launch operator owns C0–C3, the service owner owns C4, the repository owner owns C5 and the release owner owns C6. These are roles in the playbook, with no external assignments.

| Checkpoint | Evidence | Closeout and next action |
|---|---|---|
| C0 · Scope | [R1–R7](01-REQUIREMENTS.md) and the role brief | **Complete** for structured text. Define separate contracts before adding other modalities. |
| C1 · Local baseline | 31 offline tests on each of two Python versions. Auth, failure states, quota, sign-off, restart and restore covered. | **Passed locally.** Keep simulation as the default. |
| C2 · Discovery | [Public snapshot](../examples/public-provider-catalog.json) with source and UTC timestamp. Five routes, four listing structured outputs. Browser displayed both price fields. | **Passed at capture.** Re-fetch before each live run. Catalog capability is a claim to verify. |
| C3 · Live pair | Request adapter and clean, failed and mismatched results tested with mocks only. | **Blocked.** Obtain explicit run approval and a dedicated provider-capped key locally. Confirm model, two distinct standard providers and budget. Collect 12 attempts per route with actual costs and identity. |
| C4 · Staging | Chromium tests at three widths, keyboard, HTTP delay, errors, accessibility scan, CLI backup, restored browser and 503 drill passed locally. | **Partial.** [Inspect CI](https://github.com/devothamgn321/provider-launch-desk/actions/workflows/verify.yml) for the selected commit. Verify separate private staging, auth, monitoring, cross-browser/device behavior, throttled network and deployment rollback. |
| C5 · Handoff | [Walkthrough](07-WALKTHROUGH.md), [test matrix](05-STACK.md), [review](../examples/simulated-review.json), [note](../examples/simulated-release.md), replay test and packaging instructions. | **Ready for review.** Verify the exact source revision and inspect CI before using a build. |
| C6 · Release | Scripted HOLD saved and exported. No person approved a canary. | **HOLD.** No live provider rollout or routing change. Require C3, C4, signed review and an accountable rollback owner. |

The policy is illustrative. In 12 completed requests nearest-rank p95 is the maximum. This suite cannot support an SLA or an estimate of production incident rates.
