# Dialectica Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build **Dialectica**, a cross-platform (Claude Code, Codex, Antigravity) anti-sycophancy architectural decision skill package with a deterministic Python state-machine CLI that outputs structured Pros & Cons and ADR Markdown reports.

**Architecture:** Canonical skill assets live in `skills/dialectica/` (`SKILL.md`, `references/`, `scripts/decision_log.py`) as the single source of truth. A zero-dependency Python 3.10+ CLI enforces the 5-stage dialectical gate (`FRAME`, `INTERROGATE`, `STEELMAN`, `RISK_SCAN`, `VERDICT`) so no agent can skip interrogation or produce an unchallenged verdict. Thin plugin manifests (`.claude-plugin/plugin.json`, `.codex-plugin/plugin.json`) and an idempotent `install.sh` distribute the same package cleanly to Claude Code, Codex, and Antigravity.

**Tech Stack:** Python 3.10+ (stdlib only: `argparse`, `json`, `pathlib`, `re`, `sys`, `unicodedata`, `unittest`), POSIX Shell (`install.sh`), Markdown (`SKILL.md`, ADR templates).

**Spec:** `docs/superpowers/specs/2026-12-01-dialectica-design.md`

## Global Constraints

- Runtime MUST be Python `>= 3.10` using standard library only (zero third-party `pip` or `npm` dependencies).
- Single source of truth for skill content MUST be `skills/dialectica/`; no duplicated `SKILL.md` copies across platform directories.
- Cross-platform support MUST cover Claude Code (`.claude-plugin/plugin.json`, `~/.claude/skills/dialectica`), Codex (`.codex-plugin/plugin.json`, `~/.codex/skills/dialectica`), and Antigravity (`~/.agents/skills/dialectica` and project `.agents/skills/dialectica`).
- `decision_log.py validate` and `decision_log.py render` MUST exit with status `2` whenever any of `FRAME`, `INTERROGATE`, `STEELMAN`, or `RISK_SCAN` is missing or fails schema validation.
- Output filenames MUST sanitize slugs to `[a-z0-9-]`, reject unsafe symlink targets on write, and escape Markdown table cells (`|`, newlines, control chars). No HTML output is generated.
- Monthly operating cost MUST remain `$0` (no external API calls from scripts).

## Review Focus

- **Single-option `init` input:** Calling `init` with fewer than 2 options MUST fail with exit code `2` and a clear error message, preventing unchallenged single-option rubber-stamping (tested in Task 1).
- **Incomplete-stage `render` call:** Calling `render` before all 4 pre-verdict stages (`FRAME`, `INTERROGATE`, `STEELMAN`, `RISK_SCAN`) are valid MUST exit `2` and write zero files to `out_dir` (tested in Task 2).
- **Non-ASCII / traversal topic names:** Topics containing Turkish characters or path traversal (`"../LiteLLM vs Ollama: Güvenlik & Maliyet?"`) MUST normalize to safe lowercase ASCII slugs (`litellm-vs-ollama-guvenlik-maliyet`) with no directory escape (tested in Task 1).
- **Symlink / Markdown injection on write:** Writing to a symlinked target path MUST be rejected with exit code `2`, and pipe/newline characters in table cells MUST be sanitized so generated Markdown tables cannot be corrupted (tested in Task 2).
- **Idempotent re-installation:** Running `install.sh --target all` twice against existing target directories MUST succeed without creating nested `dialectica/dialectica` folders or broken symlinks (tested in Task 4).

---

## File Structure

- `skills/dialectica/scripts/decision_log.py` — CLI & library: session initialization, stage validation, ADR numbering, Markdown renderer, standalone HTML renderer.
- `tests/test_decision_log.py` — `unittest` suite covering state machine, validation gates, slug sanitization, ADR numbering, Markdown/HTML rendering, and XSS escaping.
- `skills/dialectica/references/domains.md` — Blind-spot interrogation checklists for Architecture, Security, Deployment, Cost, and Lock-in/Maintenance.
- `skills/dialectica/references/fallacies.md` — Engineering decision fallacy catalog with detection cues and counter-questions.
- `skills/dialectica/SKILL.md` — Cross-platform Agent Skill frontmatter + `<HARD-GATE>` 5-stage dialectical protocol referencing `references/` and `scripts/decision_log.py`.
- `.claude-plugin/plugin.json` — Claude Code plugin manifest pointing to `skills/dialectica`.
- `.codex-plugin/plugin.json` — Codex CLI plugin manifest pointing to `skills/dialectica`.
- `install.sh` — Cross-platform installer supporting `--target claude|codex|antigravity|all` and `--home <dir>` (for isolated testing).
- `tests/test_install.sh` — Shell verification script testing fresh install, idempotent re-install, and manifest JSON validity.
- `examples/001-litellm-proxy-vs-ollama.md` — Real, script-generated example ADR output for GitHub showcase.
- `README.md` & `LICENSE` — High-clarity open-source README (problem, 5-stage flow, 1-command install for Claude/Codex/Antigravity, real example output) and MIT license.

---

### Task 1: Session State Machine & Stage Validation (`decision_log.py` Core)

**Files:**
- Create: `skills/dialectica/scripts/decision_log.py`
- Test: `tests/test_decision_log.py`

**Interfaces:**
- Consumes: Python 3.10+ stdlib only.
- Produces in `skills/dialectica/scripts/decision_log.py`:
  - `REQUIRED_STAGES = ("FRAME", "INTERROGATE", "STEELMAN", "RISK_SCAN")`
  - `RISK_DOMAINS = ("architecture", "security", "deployment", "cost", "lock_in")`
  - `slugify(text: str) -> str`
  - `next_adr_number(out_dir: Path) -> int`
  - `init_session(topic: str, options: list[str], session_path: Path) -> dict`
  - `record_stage(session_path: Path, stage: str, data: dict) -> dict`
  - `validate_session(session: dict) -> tuple[bool, list[str], list[str]]` (returns `(valid, missing_stages, errors)`)
  - `main(argv: list[str] | None = None) -> int` supporting `init`, `record`, `validate` subcommands.

- [ ] **Step 1: Write failing unit tests for `slugify`, `init_session`, `record_stage`, and `validate_session`**

Create `tests/test_decision_log.py` importing from `skills/dialectica/scripts/decision_log.py` with tests:
```python
def test_slugify_turkish_and_traversal():
    assert slugify("../LiteLLM vs Ollama: Güvenlik & Maliyet?") == "litellm-vs-ollama-guvenlik-maliyet"

def test_init_rejects_fewer_than_two_options():
    # main(["init", "--topic", "Only One", "--options", "Ollama", "--session", str(tmp)]) returns exit code 2

def test_validate_fails_when_stages_missing():
    # fresh session -> valid is False, missing_stages == list(REQUIRED_STAGES), CLI exit code 2

def test_record_stage_validates_risk_scan_domains_and_bounds():
    # RISK_SCAN missing "security" or score 6 -> raises ValueError / CLI exit code 2
    # All 4 valid stages -> validate_session returns (True, [], [])
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `python3 -m unittest discover -s tests -p "test_decision_log.py" -v`
Expected: FAIL (`ModuleNotFoundError` for `decision_log`).

- [ ] **Step 3: Implement core state machine and CLI subcommands (`init`, `record`, `validate`) in `skills/dialectica/scripts/decision_log.py`**

Implement:
- `slugify(text: str) -> str`: normalize Turkish chars (`ğ->g`, `ü->u`, `ş->s`, `ı->i`, `İ->i`, `ö->o`, `ç->c`), strip diacritics via `unicodedata.normalize("NFKD", ...)`, lowercase, replace non-`[a-z0-9]` runs with `-`, strip leading/trailing `-`, fallback to `"decision"` if empty.
- `next_adr_number(out_dir: Path) -> int`: scan `NNN-*.md` in `out_dir` (return `1` if dir absent or empty, else `max + 1`).
- Stage schemas enforced by `record_stage` and `validate_session`:
  - `FRAME`: non-empty `constraints` (list[str]), non-empty `initial_leaning` (str), `success_criteria` (str).
  - `INTERROGATE`: non-empty `qa` (list of `{question, answer}`), `detected_fallacies` (list[str], may be empty list).
  - `STEELMAN`: non-empty `counter_case` (str), non-empty `pre_mortem_6m` (str).
  - `RISK_SCAN`: dict `scores` mapping each option to all 5 `RISK_DOMAINS` (`score`: int 1–5, `note`: non-empty str), plus `pros_cons` mapping each option to `{pros: list[str], cons: list[str]}` (each non-empty).
- CLI `main()` returning `0` on success, `2` on validation/argument failure.

- [ ] **Step 4: Run tests to verify they pass**

Run: `python3 -m unittest discover -s tests -p "test_decision_log.py" -v`
Expected: PASS (all Task 1 tests green).

- [ ] **Step 5: Commit**

```bash
git init
git add skills/dialectica/scripts/decision_log.py tests/test_decision_log.py
git commit -m "feat: add dialectica session state machine and validation CLI"
```

---

### Task 2: ADR Markdown Renderer (`render`) & Output Hardening

**Files:**
- Modify: `skills/dialectica/scripts/decision_log.py`
- Modify: `tests/test_decision_log.py`

**Interfaces:**
- Consumes: `validate_session`, `slugify`, `next_adr_number`, `RISK_DOMAINS` from Task 1.
- Produces in `skills/dialectica/scripts/decision_log.py`:
  - `sanitize_md_cell(text: str) -> str`
  - `render_markdown(session: dict, adr_number: int, verdict: dict) -> str`
  - CLI subcommand `render --session FILE --out-dir DIR --chosen STR --rationale STR --revisit STR`

- [ ] **Step 1: Add failing tests for `render` gate, ADR Markdown structure, auto-increment numbering, symlink rejection, and Markdown table sanitization**

Append to `tests/test_decision_log.py`:
```python
def test_render_blocks_incomplete_session_and_writes_no_files():
    # incomplete session -> exit code 2, out_dir remains empty

def test_render_creates_numbered_adr_markdown_with_pros_cons():
    # valid session -> creates 001-litellm-vs-ollama.md containing
    # "## Pros & Cons", "## Steelman & 6-Month Pre-Mortem", "## 5-Dimension Risk Matrix", "## Reversal Triggers"
    # second render -> creates 002-...md

def test_render_rejects_symlink_output_and_sanitizes_table_cells():
    # symlinked out_dir or target file -> exit code 2
    # cell text containing "a | b\nc" -> escaped as "a \\| b c" in Markdown table
```

- [ ] **Step 2: Run tests to verify new tests fail**

Run: `python3 -m unittest discover -s tests -p "test_decision_log.py" -v`
Expected: FAIL (`render_markdown` / `render` subcommand missing).

- [ ] **Step 3: Implement `sanitize_md_cell`, `render_markdown`, and `render` CLI subcommand in `skills/dialectica/scripts/decision_log.py`**

- `sanitize_md_cell(text: str) -> str`: strip ASCII control chars, collapse newlines to single spaces, escape `|` as `\|`.
- `render_markdown`: clean GitHub-flavored Markdown with ADR header (number, date, status, chosen option), Constraints, Side-by-Side **Pros & Cons**, Steelman & 6-Month Pre-Mortem, 5-Dimension Risk Matrix table, Detected Fallacies, Interrogation Q&A log, and Reversal Triggers.
- `render` CLI subcommand: validates session first (exit `2` if invalid), rejects symlink `out_dir` or symlink target file (exit `2`), verifies resolved target stays inside resolved `out_dir`, writes `NNN-<slug>.md` with `O_NOFOLLOW` / safe write, prints created file path.

- [ ] **Step 4: Run tests to verify all pass**

Run: `python3 -m unittest discover -s tests -p "test_decision_log.py" -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add skills/dialectica/scripts/decision_log.py tests/test_decision_log.py
git commit -m "feat: add hardened ADR markdown renderer"
```

---

### Task 3: Reference Knowledge Base & `SKILL.md` Protocol

**Files:**
- Create: `skills/dialectica/references/domains.md`
- Create: `skills/dialectica/references/fallacies.md`
- Create: `skills/dialectica/SKILL.md`
- Modify: `tests/test_decision_log.py` (add frontmatter & reference integrity test)

**Interfaces:**
- Consumes: `scripts/decision_log.py` CLI contract from Tasks 1–2.
- Produces:
  - `skills/dialectica/SKILL.md` with valid YAML frontmatter (`name: dialectica`, concise trigger `description`), `<HARD-GATE>` anti-sycophancy rules, and exact `python3 <skill-dir>/scripts/decision_log.py` workflow commands.
  - `skills/dialectica/references/domains.md` covering all 5 `RISK_DOMAINS`.
  - `skills/dialectica/references/fallacies.md` covering 8 concrete engineering fallacies.

- [ ] **Step 1: Add failing skill-package integrity test in `tests/test_decision_log.py`**

```python
def test_skill_frontmatter_and_references_exist():
    # SKILL.md starts with ---, defines "name: dialectica", has non-empty "description:",
    # mentions all 4 pre-verdict stages and "<HARD-GATE>",
    # and references/domains.md + references/fallacies.md exist and are non-empty.
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m unittest tests.test_decision_log.TestDecisionLog.test_skill_frontmatter_and_references_exist -v`
Expected: FAIL (`FileNotFoundError` for `SKILL.md`).

- [ ] **Step 3: Write `references/domains.md`, `references/fallacies.md`, and `SKILL.md`**

- `references/domains.md`: sharp interrogation questions for `architecture`, `security` (auth, secrets, prompt injection, blast radius), `deployment` (CI/CD, rollback, single-point-of-failure, cold starts), `cost` (hidden egress, scaling cliff, idle burn), and `lock_in` (migration exit cost, bus factor).
- `references/fallacies.md`: Hype-Driven Development, Sunk Cost, Resume-Driven Architecture, False Dichotomy, Premature Optimization, Cargo Culting, Lock-in Blindness, Security-by-Obscurity — each with detection cue and Socratic counter-question.
- `SKILL.md`: platform-agnostic instructions (no hardcoded Claude-only or Antigravity-only paths; instructs agent to resolve `scripts/decision_log.py` relative to the installed skill directory), strict anti-sycophancy rules (no praise, max 2 sharp questions per turn, mandatory `STEELMAN` + 6-month pre-mortem, mandatory `decision_log.py render` gate for final Pros & Cons ADR).

- [ ] **Step 4: Run full test suite to verify pass**

Run: `python3 -m unittest discover -s tests -p "test_decision_log.py" -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add skills/dialectica/SKILL.md skills/dialectica/references/ tests/test_decision_log.py
git commit -m "feat: add Dialectica SKILL.md protocol and domain/fallacy references"
```

---

### Task 4: Cross-Platform Manifests (Claude, Codex, Antigravity) & `install.sh`

**Files:**
- Create: `.claude-plugin/plugin.json`
- Create: `.codex-plugin/plugin.json`
- Create: `install.sh`
- Create: `tests/test_install.sh`

**Interfaces:**
- Consumes: `skills/dialectica/` directory from Tasks 1–3.
- Produces:
  - `.claude-plugin/plugin.json` (`name: "dialectica"`, `skills: "./skills"`, `version: "0.1.0"`)
  - `.codex-plugin/plugin.json` (`name: "dialectica"`, `skills: "./skills"`, `version: "0.1.0"`)
  - `install.sh --target {claude|codex|antigravity|all} [--home DIR] [--mode {copy|symlink}]`
    - `claude` → `$HOME/.claude/skills/dialectica`
    - `codex` → `$HOME/.codex/skills/dialectica`
    - `antigravity` → `$HOME/.agents/skills/dialectica`

- [ ] **Step 1: Write failing shell test `tests/test_install.sh`**

Test script that:
1. Validates `.claude-plugin/plugin.json` and `.codex-plugin/plugin.json` parse as valid JSON via `python3 -m json.tool`.
2. Runs `./install.sh --target all --home "$TMP_HOME"` and asserts `SKILL.md` and `scripts/decision_log.py` exist in all 3 target paths (`.claude/skills/dialectica`, `.codex/skills/dialectica`, `.agents/skills/dialectica`).
3. Runs `./install.sh --target all --home "$TMP_HOME"` a second time (idempotency check) and asserts no nested `dialectica/dialectica` directory exists.
4. Executes `python3 "$TMP_HOME/.agents/skills/dialectica/scripts/decision_log.py" --help` and asserts exit `0`.

- [ ] **Step 2: Run test to verify it fails**

Run: `bash tests/test_install.sh`
Expected: FAIL (`install.sh` and plugin manifests missing).

- [ ] **Step 3: Create `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json`, and `install.sh`**

Make `install.sh` executable (`chmod +x install.sh`), POSIX-compatible (`set -euo pipefail`), supporting `--target`, `--home`, and `--mode` (default `copy` for portability, `symlink` for local dev).

- [ ] **Step 4: Run shell test to verify pass**

Run: `bash tests/test_install.sh`
Expected: PASS (exit `0`, all assertions green).

- [ ] **Step 5: Commit**

```bash
git add .claude-plugin/plugin.json .codex-plugin/plugin.json install.sh tests/test_install.sh
git commit -m "feat: add Claude/Codex/Antigravity manifests and cross-platform installer"
```

---

### Task 5: Star-Ready GitHub Showcase (`README.md`, Example ADR, `LICENSE`) & Local Install

**Files:**
- Create: `examples/001-litellm-proxy-vs-ollama.md` (generated by running `decision_log.py` end-to-end)
- Create: `README.md`
- Create: `LICENSE`

**Interfaces:**
- Consumes: `skills/dialectica/scripts/decision_log.py`, `install.sh`.
- Produces: Repo ready to push to GitHub + verified local installation in `~/.agents/skills/dialectica`.

- [ ] **Step 1: Generate real example ADR (`examples/001-litellm-proxy-vs-ollama.md`) using `decision_log.py`**

Run `init` → `record` (all 4 stages for `LiteLLM Proxy` vs `Ollama`) → `render --out-dir examples` using `skills/dialectica/scripts/decision_log.py`, then remove the temporary session JSON.
Expected: `examples/001-litellm-proxy-vs-ollama.md` exists and passes all section checks.

- [ ] **Step 2: Write `README.md` and MIT `LICENSE`**

`README.md` includes:
- Punchy tagline & badges (License, Python 3.10+, Zero Dependencies, Claude / Codex / Antigravity).
- "Why Dialectica?" (the AI sycophancy problem vs. 5-stage dialectical gate diagram).
- 1-command installation blocks for **Antigravity**, **Claude Code**, and **Codex**.
- Usage example (`/dialectica LiteLLM Proxy vs Ollama`) with a real excerpt from `examples/001-litellm-proxy-vs-ollama.md`.
- Repository layout and contributing notes.

- [ ] **Step 3: Run full verification suite and install locally for Antigravity**

Run:
```bash
python3 -m unittest discover -s tests -p "test_decision_log.py" -v
bash tests/test_install.sh
./install.sh --target antigravity
```
Expected: All unit tests PASS, `test_install.sh` PASS, `~/.agents/skills/dialectica/SKILL.md` installed and verified.

- [ ] **Step 4: Commit**

```bash
git add examples/001-litellm-proxy-vs-ollama.md README.md LICENSE
git commit -m "docs: add GitHub README, MIT license, and real LiteLLM vs Ollama example ADR"
```
