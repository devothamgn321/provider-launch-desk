# 06 · Maintainer handoff

Start with [requirements](01-REQUIREMENTS.md) and the [decision walkthrough](07-WALKTHROUGH.md). Confirm the same demo run produces HOLD before changing a threshold.

| Change | Start here | Regression to check |
|---|---|---|
| Add cases | `cases.json` and the suite fingerprint in `desk.py` | Review all labels, adjust the approved call ceiling deliberately, update the suite ID and regenerate synthetic examples. |
| Support another route | `Desk.preflight` and `launch_gate.live` | Exercise missing prices, response identity, timeouts, refusals, quota and billing stops with mocks first. |
| Change policy | `launch_gate.decide` | Compare stored and new policy on the same fixture. Preserve the original evidence. |
| Change storage | `desk.init`, `Desk.review`, `desk.backup` | Migrate a disposable copy and compare old and new run IDs, decisions and review history. |
| Change the UI | `index.html` and `browser_smoke.py` | Run the three-width keyboard and download workflow in the [test matrix](05-STACK.md). |

The automated replay compares the checked-in simulated review to the current evaluator. If that comparison changes, investigate before accepting new outputs. Keep live checks outside CI. The [release standard](../PROJECT_STANDARD.md) describes what to capture at handoff.
