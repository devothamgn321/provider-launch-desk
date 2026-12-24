# 04 · Tradeoffs

- **One modality first.** Text structured extraction closes the easiest demonstrable launch gap. Different modalities need separate latency, quality, metadata and acceptance definitions.
- **Pin providers instead of masking failures.** A benchmark must tell us which route failed. Runtime fallback belongs to the downstream application policy, not benchmark measurement.
- **Synthetic cases rather than customer content.** Repeatable and safe to share; weak coverage of actual user distributions. Broaden only with approved evidence and separate benchmark versions.
- **Serialized runs instead of a queue platform.** Keeps retries and billing legible; low throughput. A multi-user service needs a durable worker queue, transactional quotas, timeouts and worker liveness.
- **SQLite and stdlib over managed services.** Portable and simple to back up. One operator/process only; don't assume multi-replica throughput, distributed rate limits or immutable auditing.
- **Basic auth over local loopback.** No signup, reset, cookies or collection. Do not deploy this auth or development server as a public product. Add managed identity, TLS and release controls before staging outside loopback.
- **Hold by default rather than fake success.** Missing cost/launch evidence or a critical miss blocks advancement. No automated canary, rollout or fallback configuration changes.

## 0.2.0 decisions

- The desk is the single paid entry point. Removing standalone CLI live execution closes a daily quota bypass. A future CLI can call the protected server after explicit approval. A new or restored database resets the effective ledger, so the key also needs an upstream cap.
- Current catalog validation reduces wasted calls. An outage or alias can block an otherwise valid route. Require a reviewed mapping before accepting aliases. Provider name equality cannot establish the exact serving region. See [OpenRouter routing](https://openrouter.ai/docs/guides/routing/provider-selection).
- One decision per run preserves the original operator rationale. A fresh run supersedes a mistaken decision. An alias behind one shared login is not verified identity, and a local database is editable. Add managed identities and independent auditing for shared deployment.
- Requiring complete baseline costs prevents a misleading comparison. Login and billing failures stop both providers. The summary records attempted calls separately from scheduled coverage.
