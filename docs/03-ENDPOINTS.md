# 03 · Endpoint contracts

Bind to 127.0.0.1 only. Use HTTP Basic with username `operator` and the local secret on every route except health. Authentication failure returns 401. Responses are JSON except the page. POST requires `Content-Type: application/json` and `X-Launch-Desk: 1`, or 403. Accept 1–8192 bytes, or 413. Send one JSON object. Malformed input, duplicate keys and non-finite numbers return 400. Unknown paths return 404. No cross-origin API support.

| Method and route | Input | Result |
|---|---|---|
| GET / | — | 200 HTML application |
| GET /healthz | None | 200 status ok or 503 unavailable when the runs or reviews table cannot be queried. No worker or provider probe. |
| GET /api/runs | — | 200 with `live_enabled` (key presence only) and `runs`, latest 20 summaries including review decision |
| POST /api/runs | Intake below | 202 with `id`. 400 validation/preflight, 409 no key, active run or daily limit, 502 catalog unavailable. |
| GET /api/runs/{id} | 16 lowercase hex digits | 200 with UTC creation time, payload, state, result, error and nullable review. 404 absent. |
| POST /api/runs/{id}/review | `decision` HOLD or CANARY, `reviewer` alias up to 64 characters, `reason` up to 1000, all required | 201 updated run. 404 absent. 409 unfinished, already reviewed or ineligible canary. No routing side effects. |
| POST /api/catalog | `model` as author/slug | 200 model, routes (up to 50), retrieved_at, source. 400 invalid, 502 unavailable. |
| GET /api/metrics | — | 200 per-process HTTP response counts and nearest-rank p95 of up to 200 requests, excluding the current response |

### Simulation example

```json
{"mode":"demo","model":"demo/support-ticket-text","baseline":"incumbent","candidate":"candidate","version":"0.2.1","accept_cost":false,"scope":"Synthetic ticket triage"}
```

Use `version` such as 0.2.1 (24 characters max) and model and route labels up to 100 each. Optional text fields `scope`, `provider_contact`, `pricing_quotas`, `docs` and `migration_rollback` each allow 1,000 characters within the total byte limit. Missing fields prevent readiness. Live mode also requires boolean `accept_cost: true`, a single explicit model and distinct slugs. This is an operator attestation. The server cannot prove approval or the key's upstream spend cap.

Poll once a second until `completed`, `failed` or `interrupted`. A completed job can be HOLD. After a lost response, inspect history before any resubmission. Review once per completed run. CANARY requires a live result with all checks including route identity and complete notes. Simulation and legacy runs can only record HOLD. The browser generates Markdown and JSON from the selected saved run.

### OpenRouter boundary

- `GET /api/v1/models/{author}/{slug}/endpoints` uses no key. Discovery sends the model identifier, waits up to 10 seconds per socket operation and displays USD per token multiplied by a million. A fresh preflight saves both providers, source and retrieval time before admitting a live run. It checks exact tags, distinct provider names, listed structured outputs and nonnegative prompt/output pricing.
- `POST /api/v1/chat/completions` sends the server key, model, bundled system instruction, synthetic ticket, schema and routing settings. Use one allowed provider per request, no fallback, standard tier, require parameters, temperature zero, 128 output tokens and 15-second socket timeout. No automatic retry. The response must report the requested model and the catalog provider name for the identity check. Missing metadata and aliases hold conservatively. A provider name cannot independently establish the serving region or hardware. See [provider selection](https://openrouter.ai/docs/guides/routing/provider-selection).
- Both operators and automation must treat 401/402/403 from inference as a shared stop. Skipped rows stay in the quality denominator and do not count as attempted calls or distinct tested cases. A 429, malformed envelope, refusal, invalid schema or semantic mismatch remains visible. Unknown cost on either route prevents a pass. The comparison caps the candidate mean at $0.005. This threshold is not a billing cap.
