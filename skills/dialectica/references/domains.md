# Dialectica Risk-Domain Interrogation Checklists

Use these checklists during `INTERROGATE` and `RISK_SCAN` to expose blind spots across all five required `RISK_DOMAINS` (`architecture`, `security`, `deployment`, `cost`, `lock_in`). Never ask all questions at once—select the 1–2 highest-leverage blind spots per turn.

## Risk Scoring Rubric (1–5)

Each option must receive an integer score (`1`–`5`) and a concrete, evidence-backed `note` for every domain in `RISK_SCAN`:

| Score | Meaning |
| --- | --- |
| **1** | Minimal risk — proven pattern, trivial mitigation, low blast radius. |
| **2** | Low risk — manageable with standard engineering discipline. |
| **3** | Moderate risk — requires deliberate design, monitoring, or operational effort. |
| **4** | High risk — significant failure modes, hidden cost, or security/exit exposure. |
| **5** | Critical risk — unmitigated single point of failure, severe security gap, or existential lock-in. |

---

## 1. `architecture`

Focus: coupling, state ownership, failure propagation, concurrency, and evolution.

- **State & Consistency:** Which component owns the source of truth, and what happens during partial writes, retries, or network partitions?
- **Failure Propagation:** If this dependency hangs or returns 5xx for 5 minutes, does the caller degrade gracefully with bounded timeouts, or does it exhaust worker pools and cascade?
- **Latency & Throughput Budget:** What is the p99 latency overhead of adding this hop, and where is the first bottleneck at 10x current traffic?
- **Schema & Contract Evolution:** How do you ship breaking schema, protocol, or model-format changes without coordinated big-bang deployments?
- **Operational Complexity vs. Team Size:** Does the architecture introduce distributed state, consensus, or async orchestration that a small team cannot debug at 3 AM?

## 2. `security`

Focus: authentication, secrets, prompt injection, blast radius, and supply chain.

- **Auth & Authorization Boundaries:** Where are caller identities verified, and can a compromised internal service escalate privileges or read another tenant's data?
- **Secrets Lifecycle:** How are API keys, signing secrets, and model credentials injected, scoped (least privilege), audited, and rotated without downtime?
- **Prompt Injection & Untrusted Data:** Where does untrusted user, document, or third-party content cross into prompts, SQL, shell commands, or tool invocations—and what enforces the boundary?
- **Blast Radius & Lateral Movement:** If this component is fully compromised, what is the worst-case data exfiltration or write capability from its network segment and IAM role?
- **Supply Chain & Provenance:** Are dependencies, base container images, or model weights pinned by digest, actively maintained, and scanned for CVEs—or are you pulling unvetted upstream code?

## 3. `deployment`

Focus: CI/CD, rollback realism, single points of failure, cold starts, and observability.

- **CI/CD & Environment Parity:** Can an engineer reproduce, test, and deploy this locally and in staging identically to production without manual console clicks?
- **Rollback Realism:** If a release breaks production 10 minutes after deploy, can you roll back in under 5 minutes—including database migrations, config, and stateful caches?
- **Single Point of Failure (SPOF):** Which single process, gateway, GPU node, region, or control plane takes down the entire product if it dies?
- **Cold Starts & Warm-Up:** What is the cold-start time (container pull, model weight load, JVM/runtime warm-up) during autoscale spikes or node replacements?
- **Observability & On-Call:** What concrete metrics, structured logs, traces, and alerts tell you *why* it failed—not just *that* it failed?

## 4. `cost`

Focus: hidden egress, scaling cliffs, idle burn, and token/compute burn.

- **Network Egress & Cross-AZ Fees:** Are you paying hidden per-GB egress, NAT gateway, or cross-AZ transfer fees between compute, storage, and external APIs?
- **Scaling Cliff:** At what exact user, request, or seat threshold does pricing jump non-linearly (enterprise tier wall, dedicated cluster minimum, per-seat licensing)?
- **Idle Burn:** What is the fixed monthly floor cost when traffic is zero (reserved GPUs, always-on managed clusters, minimum replica counts)?
- **Token & Retry Burn:** For LLM/API workloads, what caps runaway token usage from retries, long context windows, or agentic loops?
- **Engineering Maintenance Cost:** How many engineer-hours per month will upgrades, patching, and incident response realistically consume?

## 5. `lock_in`

Focus: migration exit cost, bus factor, licensing, and control-plane coupling.

- **Migration Exit Cost:** If this vendor doubles prices, degrades reliability, or sunsets the product in 12 months, how many weeks of engineering does it take to leave?
- **Data & Config Portability:** Can you export all data, embeddings, logs, and routing rules in open formats without lossy transformations?
- **Bus Factor & Hiring Pool:** If the one engineer championing this tool leaves next quarter, can the rest of the team operate and debug it without specialized tribal knowledge?
- **Licensing & Governance Risk:** Is the license genuinely OSI-approved open source, or source-available / single-vendor controlled with a history of relicensing or paywalling critical features (SSO, audit logs, HA)?
- **Proprietary Surface Area:** Are you coupling to a thin swappable adapter interface, or leaking vendor-specific SDKs, DSLs, and workflows across your entire codebase?
