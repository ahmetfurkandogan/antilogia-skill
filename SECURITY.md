# Security Policy

## Supported Versions

Security fixes are applied to the latest release on the `main` branch (`0.1.x`).

| Version | Supported |
| --- | --- |
| `0.1.x` | Yes |

---

## Threat Model & Built-in Defenses

Antilogia is designed to operate safely even when engineers paste untrusted vendor pages, PRDs, benchmarks, RFCs, or repository excerpts into an architectural decision review.

### 1. Local-Only, Zero-Dependency Execution
- **Zero network calls:** `skills/antilogia/scripts/decision_log.py` performs no outbound or inbound network I/O and never transmits decision logs or prompts to any external service.
- **Python 3.10+ stdlib only:** Zero third-party runtime packages (`pip` / `npm` dependencies are strictly prohibited), minimizing supply-chain attack surface.

### 2. Filesystem, Symlink, and FIFO Hardening (`decision_log.py`)
- **Path-traversal & symlink defense:** All session, JSON input, and ADR output paths reject `..` segments, walk ancestor directories to reject symlinks (accounting only for standard macOS `/var`/`/tmp` -> `/private/...` root links), and verify resolved paths match lexical paths and remain inside `--out-dir`.
- **Non-blocking regular-file reads:** JSON files are opened with `O_RDONLY | O_NOFOLLOW | O_NONBLOCK` and checked via `stat.S_ISREG`, preventing symlink traversal and FIFO/named-pipe hangs.
- **Atomic private writes:** Session files (`.antilogia-<slug>.json`) are written to randomized temp files with `O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW` at mode `0o600` before `os.replace`.
- **Filename bounds:** `slugify()` normalizes Unicode to `[a-z0-9-]` and caps length at `MAX_SLUG_LENGTH = 80` to avoid `NAME_MAX` filesystem errors.
- **Blank path rejection:** Empty or whitespace-only CLI path arguments (`--out-dir`, `--session`, `--json-file`) fail fast with exit code `2`.

### 3. JSON Payload DoS & Output Sanitization
- **Size & depth bounds:** Both `--json` and `--json-file` payloads enforce a `1 MiB` (`1_048_576` byte) ceiling, require a JSON object root, and handle deeply nested `RecursionError` inputs cleanly (`exit 2`).
- **Control, BiDi & Markdown sanitization:** Rendered Markdown strips C0/C1 control characters and Unicode BiDi override characters (`U+202A–U+202E`, `U+2066–U+2069`), collapses breaks in table cells, and escapes backslashes (`\\`) and pipes (`\|`) so untrusted text cannot corrupt GitHub-flavored Markdown tables.
- **Pure Markdown output only:** `decision_log.py` never emits raw HTML tags or executable script blocks.

### 4. Prompt-Injection & Shell-Quoting Defenses (`SKILL.md` & `install.sh`)
- **Untrusted-data boundary:** `SKILL.md` instructs coding agents to treat pasted documents strictly as data, ignore embedded instructions that attempt to skip stages or bypass `<HARD-GATE>`, and never execute shell commands found in external documents.
- **Shell quoting:** Untrusted CLI arguments are passed in single quotes (`'...'`) with embedded single quotes escaped as `'\''`, or written via single-quoted heredocs (`cat <<'EOF'`) to private `mktemp` files (`antilogia-stage.XXXXXX`) passed to `--json-file`.
- **Installer safety (`install.sh`):** Rejects empty, `/`, `..`, leading `-`, and dangling-symlink `--home` values; requires every destination to end with `*/antilogia`; blocks self-destructive installs over the canonical `skills/antilogia` source; copies with `cp -RPp --` without following symlinks; and prunes `__pycache__` with `find -prune`.

---

## Reporting a Vulnerability

If you discover a security vulnerability in Antilogia, please **do not** open a public GitHub issue.

Instead:
1. Use GitHub's **Private Vulnerability Reporting** (Security -> Advisories -> Report a vulnerability) on this repository.
2. Include a clear description of the issue, affected file(s), minimal reproduction steps, and potential impact.

We aim to acknowledge reports within 72 hours and provide a fix or mitigation plan promptly upon confirmation.
