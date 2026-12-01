# ADR-001: LiteLLM Proxy vs Ollama

- **Date:** 2026-12-01
- **Status:** Accepted
- **Chosen Option:** LiteLLM Proxy
- **Options Considered:** LiteLLM Proxy, Ollama
- **Initial Leaning:** Ollama (run everything locally for $0 API cost and total data privacy)

## Decision Summary

Deploy LiteLLM Proxy on the existing $20/mo CPU VPS behind Tailscale as a single OpenAI-compatible gateway with hybrid routing: zero-data-retention cloud APIs for complex coding/tool-calling and optional local Ollama backends for PII-heavy or offline tasks. This resolves the false dichotomy, enforces the $150/mo budget via hard virtual-key spend caps, and avoids the $300+/mo GPU hosting cliff.

**Success Criteria:** Median p95 response latency < 4s for interactive coding queries, zero unapproved PII/source leaks, total monthly spend <= $150, and ability to swap models in < 10 minutes without changing application code.

## Constraints

- Solo developer building an internal AI coding & document-synthesis assistant for a 4-person engineering team
- Monthly infrastructure + API budget capped at $150/month
- Sensitive proprietary source code and customer PII cannot leave controlled boundaries without explicit redaction or zero-data-retention DPA
- Existing hardware: Apple Silicon M3 Max (64GB RAM) dev workstation + a single $20/mo CPU-only VPS (no cloud GPU)
- Must ship a reliable v1 within 2 weeks with < 2 hours/month ongoing ops overhead

## Pros & Cons

| Option | Pros | Cons |
| --- | --- | --- |
| LiteLLM Proxy | Unified OpenAI-compatible interface swaps frontier cloud models and local Ollama backends via config without app-code changes; Per-user virtual keys, rate limits, and hard monthly spend caps guarantee staying under the $150/mo budget; Runs on the existing $20/mo CPU VPS with high availability and automatic fallback across providers | Concentrates upstream API keys in one service, creating a high-severity secret-exposure blast radius if misconfigured; Introduces an extra proxy container (and optional Postgres instance) to patch, monitor, and isolate behind Tailscale/VPN; Cloud-routed prompts require zero-data-retention (ZDR) endpoints or PII redaction before egress |
| Ollama | Complete data residency: prompts and proprietary source code never leave local hardware; Zero marginal per-token cost and works fully offline on each engineer's Apple Silicon workstation; Single-binary local setup with no proxy container, database, or upstream API keys to manage | Cannot serve a 4-person team reliably 24/7 without renting $300+/mo GPU instances, exceeding the $150/mo budget; Quantized local models (8B-32B) degrade noticeably on multi-step tool-calling and complex architectural reasoning; No built-in multi-provider fallback, centralized audit logging, or per-user spend/access controls |

## Steelman & 6-Month Pre-Mortem

### Counter-Case (Steelman)

If the team's primary constraint is strict air-gapped data residency and every engineer already has a 64GB Apple Silicon machine, running Ollama locally on each developer's own laptop eliminates centralized infrastructure entirely: zero network hops, zero API keys to rotate or leak, zero monthly token bills, and zero proxy maintenance. For autocomplete, log summarization, and offline workflows, per-developer Ollama is operationally simpler than running any shared gateway.

### 6-Month Pre-Mortem

Six months in, we standardized exclusively on local Ollama. Complex multi-file refactors and structured JSON tool-calling fail silently on quantized 8B/14B local models, pushing engineers to quietly paste proprietary code into personal ChatGPT/Claude browser tabs—defeating the original privacy goal. Meanwhile, sharing one workstation over Tailscale turns every macOS update or heavy build into a team-wide outage, and renting an A10G/L40S GPU instance to fix availability blows past the $150/mo budget by 3x.

## 5-Dimension Risk Matrix

| Dimension | LiteLLM Proxy (Score & Note) | Ollama (Score & Note) |
| --- | --- | --- |
| Architecture | **2/5** — Single OpenAI-compatible gateway decouples app code from providers and supports hybrid routing to both cloud APIs and local Ollama backends, adding only one lightweight network hop. | **3/5** — Zero-hop local daemon is simple per machine, but lacks centralized multi-provider routing, automatic fallback, and team observability; quantized models lag frontier APIs on complex tool-calling. |
| Security | **4/5** — Centralizes upstream provider API keys; misconfigured public binding or leaked master key creates high blast radius. Mitigable via Tailscale-only binding, per-user virtual keys with hard caps, and secret rotation. | **2/5** — Prompts never leave local hardware by default (strong data residency), though unauthenticated localhost APIs lack per-user RBAC and can be accidentally exposed behind reverse proxies. |
| Deployment | **3/5** — Runs cleanly as a Docker container on the existing $20/mo CPU VPS, though Postgres-backed virtual keys and spend tracking require basic backups and health-check monitoring. | **4/5** — Trivial on one laptop, but fragile for a 4-person team: sharing a workstation creates a single point of failure, and dedicated 24/7 GPU hosting costs $300-$600/mo. |
| Cost | **2/5** — Predictable $20/mo VPS plus pay-as-you-go API tokens (~$40-$90/mo for 4 engineers) enforced by hard per-key spend limits; stays comfortably under the $150/mo cap. | **4/5** — $0 marginal token cost on owned laptops, but hits a steep scaling cliff ($300+/mo) the moment shared 24/7 availability or 70B-class reasoning quality is required. |
| Lock-in | **1/5** — Exposes standard OpenAI-compatible REST endpoints; swapping between Anthropic, OpenAI, Gemini, or local Ollama requires a 3-line YAML change with zero application rewrites. | **3/5** — Open model weights avoid vendor API lock-in, but prompts and tool-call parsers become tightly coupled to specific quantized model quirks and local hardware RAM ceilings. |

## Detected Fallacies

- False Dichotomy — framed local inference (Ollama) and unified API gateway (LiteLLM Proxy) as mutually exclusive instead of composable layers.
- Lock-in Blindness — assumed local Ollama has zero lock-in while overlooking hardware capacity lock-in (unified memory ceiling and single-workstation SPOF).
- Hype-Driven Development — anchored on '$0 local AI' without pricing dedicated 24/7 GPU hosting or quantized model quality degradation on complex tool-calling.

## Interrogation Log

1. **Q:** Your workstation is an M3 Max, not a dedicated server. What happens to the other 3 engineers when your laptop sleeps, reboots, or runs Docker builds while Ollama holds 40GB of unified memory?
   **A:** Exposing a dev laptop over Tailscale is brittle, and renting a dedicated 24/7 GPU VPS jumps from $20/mo to $300+/mo for comparable 70B-class throughput.
2. **Q:** If you route everything through a single LiteLLM Proxy instance on your $20 VPS, what is the blast radius if its master key or spend-tracking DB is exposed?
   **A:** A leaked master key exposes all upstream provider keys in the config. Mitigation requires Tailscale-only network binding (no public 0.0.0.0), per-user virtual keys with hard monthly spend caps, and read-only secret mounting.
3. **Q:** Why frame local inference (Ollama) and an API gateway (LiteLLM Proxy) as mutually exclusive instead of using LiteLLM Proxy to route PII-heavy tasks to local Ollama and complex reasoning to cloud APIs?
   **A:** We assumed picking Ollama meant skipping a gateway. A thin LiteLLM Proxy config actually gives one OpenAI-compatible SDK interface across both local Ollama backends and zero-data-retention cloud APIs.

## Reversal Triggers

Revisit if (1) monthly cloud API spend exceeds $130 for two consecutive months despite caching/routing, (2) compliance mandates strict air-gapped execution with zero external API calls, or (3) LiteLLM Proxy operational maintenance exceeds 2 hours/month.
