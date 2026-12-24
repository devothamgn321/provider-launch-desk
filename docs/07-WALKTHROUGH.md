# 07 · Provider Launch Desk walkthrough

**Decision to demonstrate** — Would you move structured support-ticket classification from the incumbent to a second provider? Keep the incumbent. The synthetic candidate dropped an urgent escalation even though the response had exactly the expected shape.

## Five-minute knowledge transfer

1. **Start locally.** Follow [README](../README.md). Keep the API key unset. In Simulation, attach a fictional scope, provider owner alias, pricing or quota reference, docs state and rollback plan. Leave one blank to see missing evidence called out. Run checks. If starting from the exported files, open the [release note](../examples/simulated-release.md) and match its run ID to the [JSON](../examples/simulated-review.json).
2. **Explain the comparison.** Each provider gets the same 12 labeled tickets. Order alternates to reduce simple timing bias. Compare 12/12 exact on baseline against 10/12 exact on candidate. Both responded to all cases. Only 11 candidate responses matched the schema. An HTTP success cannot tell you whether a customer was helped.
3. **Diagnose the hold.** Expand T03. The ticket reports unauthorized purchases. Both outputs say billing and urgent, but the candidate sets `needs_human` to false. T09 adds an unexpected field. T12 is semantically correct but takes 3,100 ms. Candidate p95 exceeds the 2,500 ms cap and is 1,960 ms slower than baseline. Costs and timings in this demo are invented.
4. **Close the loop.** Choose HOLD, enter your role alias and explain the fix. Save once, reload, reopen the same run ID and export Markdown and JSON. The example was recorded by the browser script as `scripted-demo`. It demonstrates what a reviewer can do. It is not approval from a person. Correct mistakes with a fresh run and reference the earlier ID in the scope.
5. **Separate discovery from evaluation.** In a fresh intake, type `qwen/qwen3-32b` and fetch public model metadata. Read both price columns and check the listed parameters. The snapshot includes `deepinfra/fp8` and `siliconflow/fp8`. Reconfirm provider readiness, pricing units, capacity, retention, quota and deprecation terms before any live comparison. Stop here for a no-spend demo.

## Follow one request in the code

| Location | What to inspect |
|---|---|
| [index.html](../index.html) | The form sends intake, polls the run ID, shows checks and mismatches and records one review. Text is inserted with DOM text nodes. Downloads derive from the returned record. |
| [desk.py](../desk.py) | The handler validates auth and input. `enqueue` validates current live metadata and serializes the daily admission check and insert. A background thread evaluates the job. `review` uses a transaction and a unique run ID. |
| [launch_gate.py](../launch_gate.py) | `live` constructs the request. `evaluate` separates schema failures from wrong fields. `summarize` includes failures in rates and uses completed responses for latency. `decide` applies the versioned thresholds stored in the result. |
| [cases.json](../cases.json) | One labeled synthetic fixture per ID. A hash of normalized JSON protects against accidental edits before evaluation. Change the suite ID, reviewed hash, labels and regression expectations together when intentionally revising it. |
| SQLite | Default `state/desk.sqlite3` uses WAL. `runs` stores UTC creation, payload, state, results and safe error. `reviews` stores alias, time, decision and rationale. Schema addition is compatible with earlier run records. A restart marks abandoned running jobs interrupted and never resends them. |

## Operate and recover

- Work on one trusted local machine with one server process per database. Basic auth may stay cached in the browser. Close the private session when done. Protect database files, WAL, backups, screenshots and downloads as plaintext. Data is retained until removed by the operator. Use synthetic text and role aliases. Do not paste tickets, credentials, personal details or private URLs into evidence.
- For a 400, fix the input. On a 409 check the active run and UTC usage before retrying. For 502 retry metadata later. After provider 401/402/403 resolve access or funding before requesting a new approval. Investigate 429 with the provider. For ambiguous outcomes inspect saved run and provider billing before another attempt. Never retry automatically.
- The public health route tests the runs and reviews tables. Protected counters measure HTTP latency separately from model latency. If health fails, stop admission and inspect the database path, disk space and service logs by run ID. No external alerts are installed.
- **Recovery drill.** Save a run ID and export the JSON. Create an integrity-checked snapshot with the server's backup command below. Use a new path each time. Stop the original before switching traffic. Test a working copy on another port with no live key. Compare ID, case outcomes, review and record count before switching. Keep the immutable snapshot separate. A stale backup can lose quota records. Reconcile with provider usage first.

```sh
python3 desk.py --db state/desk.sqlite3 --backup backups/before-change.sqlite3
cp -n backups/before-change.sqlite3 backups/recovery-test.sqlite3
env -u OPENROUTER_API_KEY python3 desk.py --db backups/recovery-test.sqlite3 --port 8766
```

The automated drill starts the restored copy, reads the saved decision and deliberately renames its runs table to test a 503. Only use disposable copies for a failure drill.

## Staging and launch checklist

1. Pin the build and suite ID. Capture a backup, rollback SHA, scope, incident owner, provider escalation channel and proposed ship window. Prepare migration notes, previous and replacement model IDs, deadline, SDK example, quota changes, rollback instructions and a draft announcement. Do not send anything automatically.
2. Before any network deployment replace the loopback development server and Basic auth with a hardened service boundary, TLS, managed identity, secrets management, rate limits and private access. Isolate the staging database and key. Exercise auth failure, health alerts, restart, slower networks, keyboard access, Safari, Firefox and physical phone layout. Run CI and verify a rollback in staging.
3. Obtain explicit approval for one named pair and a dedicated provider-capped key. Confirm the upstream spend cap and approved parameters. Recheck public data. Run once, inspect reported identities, costs, errors and latency, and confirm all 24 scheduled cases actually ran. Missing evidence or unexplained aliases require investigation. Expand the labeled sample for production decisions.
4. A release owner can approve a **separate** canary after verification. Agree on cohort, observation window and stop criteria in advance. Monitor exact quality on labeled replays, escalation misses, p95, errors and cost versus baseline. Any critical miss or agreed threshold breach stops expansion. Restore 100% incumbent routing in the downstream system, verify recovery, preserve evidence and open a new review after remediation.
5. For a bad application build, stop the process and run a previously verified checkout against a copy of its matching snapshot. Use the original build only for offline recovery if it lacks current live safeguards. Compare health, run IDs and exports. Preserve newer evidence separately. Never reset shared Git history.

## Build a source archive

Use a clean checkout. Run the tests in the [verification matrix](05-STACK.md). Record the revision alongside the release archive and compare its checksum after transfer.

```sh
git status --short
git rev-parse HEAD
git archive --format=zip --prefix=provider-launch-desk/ -o ../provider-launch-desk.zip HEAD
shasum -a 256 ../provider-launch-desk.zip
```
