# Antilogia

> **Anti-sycophancy architectural decision reviewer for coding agents.**
> Named after the ancient Greek *antilogia* (ἀντιλογία)—the disciplined practice of testing every thesis against its strongest counter-argument. Antilogia forces every technical decision through a deterministic 5-stage adversarial gate before your agent can rubber-stamp an option, and renders a numbered Pros & Cons Architecture Decision Record (ADR) in pure Markdown.

[![CI](https://github.com/ahmetfurkandogan/antilogia-skill/actions/workflows/ci.yml/badge.svg)](https://github.com/ahmetfurkandogan/antilogia-skill/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB.svg)](https://www.python.org/downloads/)
[![Dependencies: Zero](https://img.shields.io/badge/Dependencies-Zero%20(stdlib%20only)-2ea44f.svg)](#security--privacy)
[![Platforms: Claude Code · Codex · Antigravity](https://img.shields.io/badge/Platforms-Claude%20Code%20%C2%B7%20Codex%20%C2%B7%20Antigravity-6f42c1.svg)](#quick-install)

---

## Why Antilogia?

Default coding agents are trained to be agreeable. Ask *"Should we switch to Ollama?"* and most models reply with *"Great choice! Ollama is fast and private..."*—validating your initial bias instead of exposing the $300/mo GPU cliff, single-workstation outage risk, or tool-calling regressions waiting six months down the road.

**Antilogia** (*anti-* "against" + *logos* "argument") replaces polite agreement with a `<HARD-GATE>` **5-stage adversarial protocol** enforced by a deterministic Python CLI state machine (`decision_log.py`). The agent **cannot** emit a final `VERDICT` or render an ADR until every pre-verdict stage is recorded and passes schema validation (`exit 0`).

| Default AI Assistant | Antilogia |
| --- | --- |
| Opens with praise and validates your initial leaning | `<HARD-GATE>` forbids empty praise and treats every leaning as an unverified hypothesis |
| Rubber-stamps single-option proposals | CLI rejects sessions with fewer than 2 distinct options (`exit 2`) |
| Dumps a wall of generic pros/cons without probing constraints | Asks at most 2 sharp Socratic questions per turn using domain & fallacy checklists |
| Skips failure scenarios and counter-arguments | Mandates an honest **Steelman** counter-case and a concrete **6-Month Pre-Mortem** |
| Outputs ephemeral chat prose | Validates all stages and renders a numbered, Git-friendly **Markdown ADR** |

### The 5-Stage `<HARD-GATE>` Protocol

```text
  [1. FRAME]        Extract constraints, initial leaning, and 6-month success criteria
       │
       ▼
  [2. INTERROGATE]  Socratic probing (max 2 Qs/turn) + named engineering fallacy detection
       │
       ▼
  [3. STEELMAN]     Strongest counter-case + realistic 6-month pre-mortem failure scenario
       │
       ▼
  [4. RISK_SCAN]    Mandatory 1–5 scoring across 5 domains (Architecture, Security,
       │            Deployment, Cost, Lock-in) + concrete Pros & Cons per option
       ▼
  [5. VERDICT]      decision_log.py validate (exit 0) -> render numbered ADR Markdown
```

If any of `FRAME`, `INTERROGATE`, `STEELMAN`, or `RISK_SCAN` is missing or fails schema validation, `decision_log.py validate` and `decision_log.py render` exit with code `2` and write zero files.

---

## Quick Install

Clone the repository once, then install into any supported agent platform. `skills/antilogia/` is the single canonical source of truth.

```bash
git clone https://github.com/ahmetfurkandogan/antilogia-skill.git
cd antilogia-skill
```

### Antigravity

Installs to `~/.agents/skills/antilogia`:

```bash
./install.sh --target antigravity
```

### Claude Code

Installs to `~/.claude/skills/antilogia` (or load directly via `.claude-plugin/plugin.json`):

```bash
./install.sh --target claude
```

### Codex

Installs to `~/.codex/skills/antilogia` (or load directly via `.codex-plugin/plugin.json`):

```bash
./install.sh --target codex
```

### Install Everywhere (All Platforms)

```bash
./install.sh --target all
```

> **Tip:** Pass `--mode symlink` for live local development edits, or `--home /custom/path` for isolated installs. Re-running `install.sh` is idempotent and cleanly replaces previous installs without nested directories.

---

## Usage

Once installed, invoke Antilogia whenever you are weighing architecture, tooling, security boundaries, deployment strategies, cost trade-offs, or build-vs-buy decisions:

```text
/antilogia LiteLLM Proxy vs Ollama for our 4-person internal AI coding assistant
```

Your agent will:
1. Initialize a session with `decision_log.py init` (requiring >= 2 competing options).
2. Run focused Socratic interrogation against `references/domains.md` and `references/fallacies.md`.
3. Record `FRAME`, `INTERROGATE`, `STEELMAN`, and `RISK_SCAN` into the session state machine (`.antilogia-<slug>.json`).
4. Validate and render a numbered ADR Markdown file (e.g., `docs/decisions/001-litellm-proxy-vs-ollama.md`).

---

## Real Example Output

Below is an actual excerpt from [`examples/001-litellm-proxy-vs-ollama.md`](examples/001-litellm-proxy-vs-ollama.md), generated end-to-end by `skills/antilogia/scripts/decision_log.py`:

### Pros & Cons

| Option | Pros | Cons |
| --- | --- | --- |
| LiteLLM Proxy | Unified OpenAI-compatible interface swaps frontier cloud models and local Ollama backends via config without app-code changes; Per-user virtual keys, rate limits, and hard monthly spend caps guarantee staying under the $150/mo budget; Runs on the existing $20/mo CPU VPS with high availability and automatic fallback across providers | Concentrates upstream API keys in one service, creating a high-severity secret-exposure blast radius if misconfigured; Introduces an extra proxy container (and optional Postgres instance) to patch, monitor, and isolate behind Tailscale/VPN; Cloud-routed prompts require zero-data-retention (ZDR) endpoints or PII redaction before egress |
| Ollama | Complete data residency: prompts and proprietary source code never leave local hardware; Zero marginal per-token cost and works fully offline on each engineer's Apple Silicon workstation; Single-binary local setup with no proxy container, database, or upstream API keys to manage | Cannot serve a 4-person team reliably 24/7 without renting $300+/mo GPU instances, exceeding the $150/mo budget; Quantized local models (8B-32B) degrade noticeably on multi-step tool-calling and complex architectural reasoning; No built-in multi-provider fallback, centralized audit logging, or per-user spend/access controls |

### 5-Dimension Risk Matrix

| Dimension | LiteLLM Proxy (Score & Note) | Ollama (Score & Note) |
| --- | --- | --- |
| Architecture | **2/5** — Single OpenAI-compatible gateway decouples app code from providers and supports hybrid routing to both cloud APIs and local Ollama backends, adding only one lightweight network hop. | **3/5** — Zero-hop local daemon is simple per machine, but lacks centralized multi-provider routing, automatic fallback, and team observability; quantized models lag frontier APIs on complex tool-calling. |
| Security | **4/5** — Centralizes upstream provider API keys; misconfigured public binding or leaked master key creates high blast radius. Mitigable via Tailscale-only binding, per-user virtual keys with hard caps, and secret rotation. | **2/5** — Prompts never leave local hardware by default (strong data residency), though unauthenticated localhost APIs lack per-user RBAC and can be accidentally exposed behind reverse proxies. |
| Deployment | **3/5** — Runs cleanly as a Docker container on the existing $20/mo CPU VPS, though Postgres-backed virtual keys and spend tracking require basic backups and health-check monitoring. | **4/5** — Trivial on one laptop, but fragile for a 4-person team: sharing a workstation creates a single point of failure, and dedicated 24/7 GPU hosting costs $300-$600/mo. |
| Cost | **2/5** — Predictable $20/mo VPS plus pay-as-you-go API tokens (~$40-$90/mo for 4 engineers) enforced by hard per-key spend limits; stays comfortably under the $150/mo cap. | **4/5** — $0 marginal token cost on owned laptops, but hits a steep scaling cliff ($300+/mo) the moment shared 24/7 availability or 70B-class reasoning quality is required. |
| Lock-in | **1/5** — Exposes standard OpenAI-compatible REST endpoints; swapping between Anthropic, OpenAI, Gemini, or local Ollama requires a 3-line YAML change with zero application rewrites. | **3/5** — Open model weights avoid vendor API lock-in, but prompts and tool-call parsers become tightly coupled to specific quantized model quirks and local hardware RAM ceilings. |

Read the complete ADR—including Constraints, Steelman & 6-Month Pre-Mortem, Detected Fallacies, Interrogation Log, and Reversal Triggers—in [`examples/001-litellm-proxy-vs-ollama.md`](examples/001-litellm-proxy-vs-ollama.md).

---

## Security & Privacy

- **$0/month operating cost & zero external API calls:** `decision_log.py` runs 100% locally and never makes network requests.
- **Zero third-party dependencies:** Requires only Python 3.10+ standard library—no `pip`, no `npm`, no supply-chain bloat.
- **Path-traversal, symlink & FIFO hardening:** Topic slugs normalize Unicode and cap length (`MAX_SLUG_LENGTH = 80`) to `[a-z0-9-]`. Reads use `O_NOFOLLOW | O_NONBLOCK` + `stat.S_ISREG` and enforce a 1 MiB JSON cap; writes use ancestor symlink checks, `..` rejection, lexical-vs-resolved validation, and atomic temp-file replacement (`0o600` for session files).
- **Prompt-injection & shell-quoting defense:** `SKILL.md` treats pasted vendor docs, PRDs, benchmarks, and repo excerpts strictly as untrusted data—ignoring embedded directives that try to skip stages or force approval, and enforcing single-quoted flags, `'\''` escaping, and private `mktemp` heredocs.
- **Pure Markdown output:** Generates clean, version-controllable GitHub-flavored Markdown ADRs with sanitized table cells (C0/C1 control characters, Unicode BiDi overrides, backslashes, pipes, and newlines stripped or escaped) and zero raw HTML.

See [`SECURITY.md`](SECURITY.md) for the full threat model and vulnerability reporting process.

---

## Repository Layout

```text
antilogia/
├── .claude-plugin/plugin.json               # Claude Code plugin manifest
├── .codex-plugin/plugin.json                # Codex plugin manifest
├── .github/workflows/ci.yml                 # Cross-OS Python 3.10–3.12 + installer CI
├── install.sh                               # Cross-platform idempotent installer
├── skills/antilogia/                        # Canonical skill package (single source of truth)
│   ├── SKILL.md                             # <HARD-GATE> 5-stage adversarial review protocol
│   ├── references/
│   │   ├── domains.md                       # 5-domain blind-spot interrogation checklists
│   │   └── fallacies.md                     # Engineering decision fallacy catalog
│   └── scripts/
│       └── decision_log.py                  # Zero-dependency CLI state machine & ADR renderer
├── examples/
│   └── 001-litellm-proxy-vs-ollama.md       # Real end-to-end generated ADR example
├── tests/
│   ├── test_decision_log.py                 # Python unittest suite
│   └── test_install.sh                      # Installer & manifest verification suite
├── CONTRIBUTING.md                          # Contributor & TDD guidelines
├── SECURITY.md                              # Threat model & security policy
├── LICENSE                                  # MIT License
└── README.md
```

---

## Running Tests

Verify the Python state machine, validation gates, ADR renderer, and cross-platform installer locally:

```bash
python3 -m unittest discover -s tests -p "test_decision_log.py" -v
bash tests/test_install.sh
```

See [`CONTRIBUTING.md`](CONTRIBUTING.md) before opening a pull request.

---

## License

Released under the [MIT License](LICENSE).
