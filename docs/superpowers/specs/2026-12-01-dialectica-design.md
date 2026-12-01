# Dialectica — Design Specification

**Date:** 2026-12-01  
**Status:** Draft (Pending Approval)  
**Target Repository:** `/Users/a.furkan/dialectica`

---

## 1. Intent & Why

AI coding agents suffer from sycophancy: when a developer asks "Should I use LiteLLM Proxy or Ollama?", models tend to agree with the user's implicit leaning, gloss over operational pain, and jump straight to implementation.

**Dialectica** is an anti-sycophancy architectural decision skill package. Before a software project begins, it forces rigorous dialectical interrogation across architecture, tooling, security, deployment, and cost—refusing to approve a choice until blind spots, fallacies, and failure modes are confronted. Its concrete output is a structured **Pros & Cons** analysis and **Architecture Decision Record (ADR)** committed directly into the user's project.

## 2. Goals, Non-Goals, and Anti-Goals

### Goals
- Work seamlessly on **Claude Code**, **Codex**, and **Antigravity** from a single source of truth (`skills/dialectica/`).
- Enforce a strict 5-stage dialectical state machine backed by a deterministic Python CLI (`scripts/decision_log.py`) so the agent cannot skip interrogation or emit a verdict without completing required stages.
- Produce clean, commit-ready **Pros & Cons + ADR Markdown** (`docs/decisions/NNN-<slug>.md`) with zero HTML surface area.
- Follow the high-star open-source skill repository layout (`.claude-plugin/plugin.json`, `.codex-plugin/plugin.json`, `skills/dialectica/`, `install.sh`, badges, real example output in `README.md`).
- Cost **$0/month** to operate (uses the user's existing AI subscription; zero external APIs or pip/npm runtime dependencies).

### Non-Goals
- Hosting a cloud SaaS backend or database.
- Calling LLM APIs directly from Python scripts (the host agent—Claude, Codex, or Antigravity—provides reasoning).
- Acting as a general-purpose chat or code-generation framework.

### Anti-Goals
- Allowing the agent to praise or validate the user's initial preference ("Great choice!").
- Requiring external packages (`pip install`, `npm install`) to run the skill's scripts.
- Duplicating `SKILL.md` across three folders where copies drift out of sync.

## 3. Global Constraints

- **Runtime:** Python `>= 3.10`, standard library only (zero third-party packages).
- **Platforms:** Claude Code (`.claude-plugin/plugin.json`, `~/.claude/skills/dialectica`), Codex (`.codex-plugin/plugin.json`, `~/.codex/skills/dialectica`), Antigravity (`~/.agents/skills/dialectica`, project `.agents/skills/dialectica`).
- **Single Source of Truth:** Canonical skill lives in `skills/dialectica/`. Platform installs copy or symlink from this directory via `install.sh`.
- **Gate Enforcement:** `decision_log.py render` MUST exit with non-zero status (`2`) if any required stage (`FRAME`, `INTERROGATE`, `STEELMAN`, `RISK_SCAN`) is missing or incomplete.
- **Output Safety:** Output filenames MUST sanitize slugs to `[a-z0-9-]`, reject path traversal and unsafe symlink targets on write, and neutralize Markdown table-breaking/control characters in generated tables. No HTML output is generated.

## 4. Approaches Considered

1. **Pure MCP Server (TypeScript State Machine):** Strong programmatic enforcement and $0 cost via existing agent subscriptions, but requires `mcp_config.json` setup per platform and adds tool-schema overhead to every session.
2. **Local Web App (Next.js + SQLite + Ollama/BYOK):** Rich visual experience, but cannot leverage existing Claude/Antigravity subscriptions directly—forces either weaker local models or paid API keys.
3. **Smart Skill Package (`SKILL.md` + `references/` + deterministic Python `scripts/`) — Selected:** Zero background processes, zero idle token overhead (progressive disclosure), native cross-platform support across Claude Code, Codex, and Antigravity, and proven GitHub star velocity. Deterministic stage enforcement is preserved via `scripts/decision_log.py`.

## 5. Architecture & Component Design

```text
dialectica/
├── .claude-plugin/
│   └── plugin.json                 # Claude Code plugin manifest
├── .codex-plugin/
│   └── plugin.json                 # Codex CLI plugin manifest
├── skills/
│   └── dialectica/
│       ├── SKILL.md                # Progressive-disclosure frontmatter + <HARD-GATE> protocol
│       ├── references/
│       │   ├── domains.md          # Blind-spot checklists: Architecture, Security, Deployment, Cost, Lock-in
│       │   └── fallacies.md        # Engineering decision fallacies + detection cues
│       └── scripts/
│           └── decision_log.py     # Zero-dep Python 3.10+ state machine & ADR Markdown renderer
├── tests/
│   └── test_decision_log.py        # unittest suite (stdlib only, no pytest required)
├── examples/
│   └── 001-litellm-proxy-vs-ollama.md  # Concrete example ADR output for GitHub README
├── install.sh                      # Cross-platform installer (--target claude|codex|antigravity|all)
├── LICENSE                         # MIT
└── README.md                       # Star-ready docs: problem, demo, install, example output
```

### 5-Stage Dialectical Protocol
1. **`FRAME`**: Capture topic, at least 2 options (or "adopt vs. do nothing" for single-option decisions), hard constraints (budget, team size, timeline, compliance), and the user's initial leaning.
2. **`INTERROGATE`**: Ask sharp Socratic questions (max 2 per turn) targeting missing constraints and potential fallacies (`references/fallacies.md`). Record user answers and detected fallacies.
3. **`STEELMAN`**: Construct the strongest possible case *against* the user's leaning (and *for* the unfavored option), plus a 6-month pre-mortem ("If this choice fails in production in 6 months, why?").
4. **`RISK_SCAN`**: Score each option across 5 dimensions from `references/domains.md` (`architecture`, `security`, `deployment`, `cost`, `lock_in`) on a 1–5 risk scale with one-line justification each.
5. **`VERDICT` (`render`)**: Generate numbered ADR Markdown (`NNN-<slug>.md`) containing Decision Summary, Constraints, Side-by-Side **Pros & Cons**, Steelman & Pre-Mortem, 5-Dimension Risk Matrix, Detected Fallacies, and Reversal Triggers ("When to revisit this decision").

### `scripts/decision_log.py` CLI Contract
- `init --topic STR --options OPT [OPT ...] [--out-dir DIR] [--session FILE]` → Creates session JSON, prints session path.
- `record --session FILE --stage {FRAME,INTERROGATE,STEELMAN,RISK_SCAN} (--json STR | --json-file FILE)` → Validates stage schema, updates session JSON.
- `validate --session FILE` → Prints JSON `{valid: bool, missing_stages: [...], errors: [...]}`; exit `0` if valid, `2` if incomplete.
- `render --session FILE [--out-dir DIR] --chosen STR --rationale STR --revisit STR` → Runs `validate` first; fails with exit `2` if incomplete; otherwise writes `NNN-<slug>.md` (auto-incrementing `NNN` from existing files in `out-dir`).
