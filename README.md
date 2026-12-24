# Provider Launch Desk

**Test a new AI provider before sending it real customer traffic.** An AI can reply successfully and still skip a required action. Provider Launch Desk runs the same test cases on the current and proposed providers, shows what changed, and records the team’s decision.

[**Watch the 83-second walkthrough**](https://devothamgn321.github.io/provider-launch-desk/watch.html) · [**Try the interactive demo**](https://devothamgn321.github.io/provider-launch-desk/)

## Who needs it, and when?

For AI platform, integration, and QA teams **adding a provider for more capacity, testing a backup, or switching providers for lower cost or faster responses**. It fits workflows where a reply alone isn’t enough: a support bot must pass an urgent case to a person, or an intake tool must return data the next system can read.

## What it checks

- **Behavior:** Did both providers take the required action and return data in the expected format?
- **Speed and cost:** Did each stay within the team’s limits?
- **Launch decision:** If a critical check fails, keep the current provider while the team fixes the issue and retests. Save the reason and export the evidence. The tool never reroutes traffic.

**Demo example:** A bank wants to handle more chats by adding a second service that runs the same AI model. Both providers reply to all 12 simulated tickets, but the new one doesn’t flag an unauthorized purchase for the fraud team. **HOLD: don’t send customers to the new provider yet.**

## Try it yourself

1. [Open the demo](https://devothamgn321.github.io/provider-launch-desk/) and select **T03 · Handoff**.
2. Compare **Call a human** with **No handoff**. Expand **Inspect raw evidence** to see `needs_human` change from `true` to `false`.
3. Choose **Record HOLD**, enter a fictional reviewer alias and a reason, then **Save HOLD**.
4. **Download release note** for the decision or **Export JSON** for the evidence.

The demo needs no key. Reviews stay in your browser tab unless you download them. The [OpenRouter catalog snapshot](examples/public-provider-catalog.json) is real. The tickets, scores, timing and costs are simulated. **Live inference is unverified.**

[Download the captioned MP4](media/provider-launch-desk.mp4) · [Sample release note](examples/simulated-release.md) · [Sample evidence](examples/simulated-review.json) · [Local walkthrough](docs/07-WALKTHROUGH.md) · [Readiness](docs/02-CHECKPOINTS.md) · [Verification and capped runbook](docs/08-PUBLIC-DEMO.md)

<details>
<summary>View the original desk screenshot</summary>

<img width="1081" height="1032" alt="Provider Launch Desk simulation and operator controls" src="https://github.com/user-attachments/assets/f746007d-8582-4cfc-974a-de95eac60645" />

</details>

## Technical overview

| Layer | Stack and responsibility |
|---|---|
| Local app | **Python 3.10+ standard library**, with `ThreadingHTTPServer`, a background evaluation thread, and a plain HTML/CSS/JavaScript UI. No application package dependencies. The server binds to loopback for one local operator. |
| Evaluation | [`launch_gate.py`](launch_gate.py) compares the same labeled cases across two routes. It checks JSON shape, exact field values, critical misses, response rate, nearest-rank p95 latency, and reported cost. One critical miss means HOLD. A passing live evaluation is eligible for human review, not automatic rollout. |
| Provider integration | [`desk.py`](desk.py) reads the public OpenRouter model-endpoint catalog. Optional live checks call Chat Completions from the local server with a server-side key, one explicitly selected provider per request, and fallback disabled. |
| State and exports | **SQLite in WAL mode** stores run results and reviewer decisions. The browser exports a Markdown release note and JSON evidence for the same run ID. A restart marks unfinished runs interrupted instead of resending them. |
| Public demo | **GitHub Pages** serves a static JavaScript simulation using bundled fixtures and tab session storage. It does not run the Python server, call a model, or store reviews on a backend. |
| Verification | **`unittest` + GitHub Actions** run the offline suite and CLI demo on Python 3.10–3.13. **Playwright/Chromium and axe-core** are separate browser QA tools, not app dependencies. |

**Request flow:** Submit the model and two providers → create a run via `POST /api/runs` → poll `GET /api/runs/{id}` → review case-by-case results → record one decision via `POST /api/runs/{id}/review` → export the evidence. See the [API contract](docs/03-ENDPOINTS.md) for auth, catalog, metrics, errors, and limits.

**Documentation:** [Requirements](docs/01-REQUIREMENTS.md) · [Checkpoints](docs/02-CHECKPOINTS.md) · [API contracts](docs/03-ENDPOINTS.md) · [Tradeoffs](docs/04-TRADEOFFS.md) · [Stack and test matrix](docs/05-STACK.md) · [Maintainer handoff](docs/06-CODEX-HANDOFF.md) · [Walkthrough and recovery](docs/07-WALKTHROUGH.md) · [Public demo and live-test runbook](docs/08-PUBLIC-DEMO.md)

**Verification boundary:** The offline evaluation, browser simulation, and public catalog discovery have been tested. Authenticated live inference, a production rollout, and a real fraud-team integration have not. The project tests structured text only.

## Run locally

The local Python app adds fresh provider discovery, saved review history and optional live checks.

### Reproduce the decision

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

### Open the local desk

From the project folder in Bash or Zsh, set a local operator password at the hidden prompt. The command below disables live inference even when your shell already has an API key.

```sh
export DESK_PASSWORD="$(python3 -c 'import getpass; print(getpass.getpass("Local password (12+ characters): "))')"
env -u OPENROUTER_API_KEY python3 desk.py
```

1. Open [the local desk](http://127.0.0.1:8765) and sign in as `operator`. Keep **Simulation** selected.
2. Add fictional launch evidence and click **Run checks**. Expand **T03**. Look for `needs_human` changing from `true` to `false`.
3. Save **Hold** with a reviewer alias and a reason. Reload the page, reopen the run and download both the Markdown note and JSON evidence.
4. Stop the server with Ctrl+C. Run `unset DESK_PASSWORD` when finished.

<details>
<summary>How the comparison works, network access and engineering notes</summary>

### How the comparison works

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

### What uses the network

- **Simulation** uses bundled [fictional tickets](cases.json) with known answers. The optional browser test runs without a model key.
- **Public discovery** sends the model ID to OpenRouter. Try `qwen/qwen3-32b` with **Fetch public model metadata** and compare the [dated snapshot](examples/public-provider-catalog.json). Recheck availability before choosing routes.
- **Live inference** requires a dedicated server-side `OPENROUTER_API_KEY`, an upstream spend cap and explicit approval for the selected pair. After approval start with `python3 desk.py`. Verify current prices and quotas, select different standard-tier providers, attach the launch plan and acknowledge the cost. The desk permits up to 24 inference requests per run and two admitted live runs per UTC day per database. An authentication or billing rejection stops both routes.

Live inference and a production rollout remain unverified. This independent project covers structured text only. The illustrative thresholds are project choices. See [OpenRouter provider routing](https://openrouter.ai/docs/guides/routing/provider-selection) for the upstream contract.

### Operations and verification

The server binds to loopback. Keep it private. Basic auth and the development server are unsuitable for internet exposure. Operator notes and review aliases are stored in plaintext. Keep credentials, private tickets, databases and unsanitized exports out of Git.

The [test matrix](docs/05-STACK.md) covers offline Python tests, Chromium, keyboard operation, accessibility scans, failed requests and backup recovery. The [walkthrough](docs/07-WALKTHROUGH.md) includes staging, monitoring and rollback.

**Design notes** · [Requirements](docs/01-REQUIREMENTS.md) · [Checkpoints](docs/02-CHECKPOINTS.md) · [HTTP contracts](docs/03-ENDPOINTS.md) · [Tradeoffs](docs/04-TRADEOFFS.md) · [Maintainer handoff](docs/06-CODEX-HANDOFF.md) · [Release standard](PROJECT_STANDARD.md) · [Changes](CHANGELOG.md)

</details>
