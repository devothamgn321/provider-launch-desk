# 08 · Public simulation and operator handoff

## Read the decision

[Open the simulation](https://devothamgn321.github.io/provider-launch-desk/) or [watch the recording](../media/provider-launch-desk.mp4). Start with the unauthorized purchases in T03. Both providers answer all 12 tickets. The candidate misses the required handoff on T03 and adds an unexpected field on T09. That leaves 11 valid and 10 exact responses. T12 is correct but takes 3,100 ms. With 12 replies, the maximum sets nearest-rank p95. It exceeds the 2,500 ms ceiling.

Exact quality, critical cases and latency each fail. Record **HOLD**, name the fixes and export the decision. Use the run ID to match the Markdown note to its JSON. Keep the baseline and repeat the paired evaluation after remediation. This is a pre-launch check. Runtime fallback would route an unsuccessful request elsewhere and could conceal the original failure.

## Trace and reproduce the build

- The [Pages revision](https://github.com/devothamgn321/provider-launch-desk/tree/624212b81cdcd9a308d34538732eeb5bcd28e192) extends the existing `gh-pages` adapter. Its `fixtures.js` contains the same [cases](../cases.json), [sample](../examples/simulated-review.json) and [public catalog capture](../examples/public-provider-catalog.json) as the project. The adapter computes results in JavaScript. Quick review and Full desk share the same run.
- Browser requests for a review are limited to HTML, CSS and three local scripts. The adapter handles API-shaped paths in memory. The page blocks outbound connections via CSP. It uses tab session storage when available and keeps at most 20 runs. Use fictional details. Downloads remain on disk after the tab closes. The separate player requests the MP4.
- The Python desk on `main` still uses [authenticated loopback endpoints](03-ENDPOINTS.md) and SQLite. Never publish that server or its state to Pages. See [checkpoints](02-CHECKPOINTS.md) for remaining private staging and rollout work.

Run from a clean checkout with [Playwright and a trusted axe-core script](05-STACK.md). Use Chromium with H.264 and AAC support.

```sh
git rev-parse HEAD
python3 -m unittest -q
python3 launch_gate.py demo --out verification
python3 browser_smoke.py --browser /path/to/chromium --axe /path/to/axe.min.js
python3 pages_smoke.py --browser /path/to/chromium --axe /path/to/axe.min.js
```

For a local Pages rehearsal, serve a separate checkout of the Pages revision using `python3 -m http.server 8226 --bind 127.0.0.1`. Add `--url http://127.0.0.1:8226/` to the last command. Test updates against the checked-in JSON before publishing. Keep the media files on both branches byte-identical.

| Verification | Observed |
|---|---|
| Public URL | HTTP 200 and byte equality for the root HTML, CSS, three scripts, player and MP4 against the Pages revision. |
| Chromium 143 | Hosted and local simulation at widths 1280, 390 and 320. Keyboard interaction, raw evidence, invalid alias recovery, HOLD, both exports, reload, catalog, new review and playback passed. Exported result matched the Python sample. No remote API requests. |
| Accessibility | Four axe scans per width on the simulation found no violations. Mobile widths were emulated. Physical phones, other browsers and screen readers remain unverified. |
| Recording | 83.46 seconds, 1280×892 H.264, AAC narration and open captions. Checked six frames covering the bank example, T03 and the HOLD review. The hosted video matches the approved 2,418,567-byte file. SHA-256 `4eece61a9b70cbb99cfbe49d52259707f8b4c9818a88b5f5b1b86b5133a7ffb0`. |
| Local desk | 31 unit tests, CLI HOLD, three browser widths, export, backup restore and 503 drill passed. Check [CI](https://github.com/devothamgn321/provider-launch-desk/actions/workflows/verify.yml) against the SHA printed above. |

**Rollback** by reverting the offending commit on its branch, reviewing the diff and pushing a normal follow-up commit. For Pages, retest the hosted root and restore matching media links on main. For the local desk, use the [backup and rollback drill](07-WALKTHROUGH.md).

## One capped comparison, only after separate approval

1. Record the source SHA, suite, two approved routes, owner, one-run window and maximum spend. Obtain a dedicated OpenRouter key with a verified upstream spending limit at or below that amount. Stop without both approval and a cap. An application request limit alone cannot bound charges.
2. Use the local desk to re-fetch public metadata. The captured example is `qwen/qwen3-32b`, baseline `deepinfra/fp8`, candidate `siliconflow/fp8`. Stop if either slug, distinct provider identity, standard tier, structured output support, token pricing or quota cannot be confirmed. Reapprove any change.
3. On a trusted workstation use the same isolated database for the whole exercise. After approval start the local server from a subshell with hidden prompts. Never paste secrets into the browser form, a ticket or an export.

```sh
(
  export DESK_PASSWORD="$(python3 -c 'import getpass; print(getpass.getpass("Local password (12+ characters): "))')"
  export OPENROUTER_API_KEY="$(python3 -c 'import getpass; print(getpass.getpass("Dedicated capped key: "))')"
  python3 desk.py
)
```

4. Sign in as `operator` at `http://127.0.0.1:8765`. Select **Live inference**, enter the approved model, routes and version, and complete the five evidence fields. Recheck cost, acknowledge the cap and click **Run live checks** once. The server preflights the catalog, alternates order, pins each provider and disables fallback. Temperature is 0 and output is capped at 128 tokens per request. The desk allows up to 24 requests per run and two admitted runs per UTC day per database. This runbook requires separate authorization for any additional run.
5. Stop on auth, billing, cap or identity problems. Reconcile all 24 scheduled attempts, costs, served model and provider, schema, critical errors and p95. Missing evidence means HOLD. Export and store privately, stop the server, revoke the test key and reconcile upstream usage. Do not retry without approval. A passing sample still requires a larger study, staging and a separate human canary decision.
