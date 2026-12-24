# Provider Launch Desk

**Would you switch providers if both returned an answer every time?** In this demo, one of them flags an unauthorized purchase as urgent and then tells the system that nobody needs to help. The launch decision is **HOLD**.

Provider Launch Desk is a local Python app for teams comparing two providers that serve the same text model. It combines endpoint discovery, a repeatable test suite, a human review and exportable release notes. The app never changes routing.

[🚀 Try the Interactive Demo](https://devothamgn321.github.io/provider-launch-desk/)

<img width="1081" height="1032" alt="image" src="https://github.com/user-attachments/assets/f746007d-8582-4cfc-974a-de95eac60645" />


[Try the walkthrough](docs/07-WALKTHROUGH.md) · [Read the sample decision](examples/simulated-release.md) · [Inspect the evidence](examples/simulated-review.json) · [Check release readiness](docs/02-CHECKPOINTS.md)

## Reproduce the decision

Run the offline demo with Python 3.10+ and SQLite JSON support. The app uses only the standard library.

```sh
git clone https://github.com/devothamgn321/provider-launch-desk.git
cd provider-launch-desk
python3 -m unittest -q
python3 launch_gate.py demo --out output
```

Open `output/report.html` for the comparison. The figures below are **simulated**. The fixed failures make the decision reproducible without a key or paid calls.

| Check | Baseline | Candidate | Why it matters |
|---|---:|---:|---|
| Responses | 12/12 | 12/12 | Both routes answered every request. |
| Valid JSON shape | 12/12 | 11/12 | T09 added an unexpected field. |
| Exactly correct | 12/12 | 10/12 | T03 also missed a required human handoff. |
| Critical misses | 0 | 1 | One critical error blocks the launch. |
| p95 latency | 1,140 ms | 3,100 ms | T12 exceeded the 2,500 ms target. |
| Mean cost per request | $0.00012 | $0.00016 | Both fixture values pass the illustrative budget. |

Twelve examples are enough to demonstrate the checks. At this sample size the nearest-rank p95 equals the slowest completed response. Use a larger representative sample for production decisions.

## Run the review desk

From the project folder in Bash or Zsh, set a local operator password at the hidden prompt. The command below disables live inference even when your shell already has an API key.

```sh
export DESK_PASSWORD="$(python3 -c 'import getpass; print(getpass.getpass("Local password (12+ characters): "))')"
env -u OPENROUTER_API_KEY python3 desk.py
```

1. Open [the local desk](http://127.0.0.1:8765) and sign in as `operator`. Keep **Simulation** selected.
2. Add fictional launch evidence and click **Run checks**. Expand **T03**. Look for `needs_human` changing from `true` to `false`.
3. Save **Hold** with a reviewer alias and a reason. Reload the page, reopen the run and download both the Markdown note and JSON evidence.
4. Stop the server with Ctrl+C. Run `unset DESK_PASSWORD` when finished.

## How the comparison works

```mermaid
flowchart LR
  A[Launch request] --> B{Mode}
  B -->|Simulation| C[Deterministic fixtures]
  B -->|Live| D[Catalog and quota checks]
  D --> E[Two pinned routes]
  E --> F[Compare 12 paired cases]
  C --> F
  F --> G[(SQLite run history)]
  G --> H[Operator review]
  H --> I[Markdown and JSON]
```

The evaluator alternates route order and disables fallback. A substitute provider could otherwise hide a failure. It scores schema, exact fields, critical cases, latency and cost separately. Missing costs, unresolved provider identity or an unusable baseline block live approval. Missing launch documentation prevents readiness even if the evaluation passes. Only a human can record approval for a separate limited rollout.

## What uses the network

- **Simulation** uses bundled [fictional tickets](cases.json) with known answers. The optional browser test runs without a model key.
- **Public discovery** sends the model ID to OpenRouter. Try `qwen/qwen3-32b` with **Fetch public model metadata** and compare the [dated snapshot](examples/public-provider-catalog.json). Recheck availability before choosing routes.
- **Live inference** requires a dedicated server-side `OPENROUTER_API_KEY`, an upstream spend cap and explicit approval for the selected pair. After approval start with `python3 desk.py`. Verify current prices and quotas, select different standard-tier providers, attach the launch plan and acknowledge the cost. The desk permits up to 24 inference requests per run and two admitted live runs per UTC day per database. An authentication or billing rejection stops both routes.

Live inference and a production rollout remain unverified. This independent project covers structured text only. The illustrative thresholds are project choices. See [OpenRouter provider routing](https://openrouter.ai/docs/guides/routing/provider-selection) for the upstream contract.

## Operations and verification

The server binds to loopback. Keep it private. Basic auth and the development server are unsuitable for internet exposure. Operator notes and review aliases are stored in plaintext. Keep credentials, private tickets, databases and unsanitized exports out of Git.

The [test matrix](docs/05-STACK.md) covers offline Python tests, Chromium, keyboard operation, accessibility scans, failed requests and backup recovery. The [walkthrough](docs/07-WALKTHROUGH.md) includes staging, monitoring and rollback.

**Design notes** · [Requirements](docs/01-REQUIREMENTS.md) · [Checkpoints](docs/02-CHECKPOINTS.md) · [HTTP contracts](docs/03-ENDPOINTS.md) · [Tradeoffs](docs/04-TRADEOFFS.md) · [Maintainer handoff](docs/06-CODEX-HANDOFF.md) · [Release standard](PROJECT_STANDARD.md) · [Changes](CHANGELOG.md)
