# Contributing to Antilogia

Thank you for helping keep Antilogia rigorous, deterministic, and dependency-free.

---

## Core Design Constraints

Every pull request must preserve these invariants:

1. **Python 3.10+ standard library only:** Do not add third-party Python or Node.js dependencies to `skills/antilogia/` or `tests/`.
2. **Pure Markdown output only:** `decision_log.py` must emit clean GitHub-flavored Markdown ADRs with zero HTML output (no `--html` flags, no raw HTML tags in templates or `SKILL.md`).
3. **Single canonical skill source:** Edit files under `skills/antilogia/` only—do not duplicate skill assets across platform directories.
4. **Security invariants:** Preserve all symlink, ancestor-directory, `..`, FIFO (`O_NOFOLLOW | O_NONBLOCK`), JSON size/depth, atomic `0o600` write, C0/C1/BiDi/GFM sanitization, and `install.sh` safety guards.
5. **Test-Driven Development (TDD):** Add or update failing unit/installer tests in `tests/` before implementing fixes or features.

---

## Development Setup & Verification

Run all verification suites locally before opening a pull request:

```bash
# 1. Python state-machine, validation, sanitization, and skill-contract tests
python3 -m unittest discover -s tests -p "test_decision_log.py" -v

# 2. Cross-platform installer & plugin manifest tests
bash tests/test_install.sh

# 3. Optional: Validate Claude Code plugin manifest (if Claude CLI is installed)
claude plugin validate .
```

All suites must pass with zero warnings or leftover temporary files.

---

## Pull Request Checklist

- [ ] Tests added/updated for new behavior or bug fixes (TDD)
- [ ] `python3 -m unittest discover -s tests -p "test_decision_log.py" -v` passes
- [ ] `bash tests/test_install.sh` passes
- [ ] Zero third-party dependencies introduced
- [ ] Zero HTML output introduced
- [ ] Documentation (`README.md`, `SKILL.md`, `SECURITY.md`) updated if behavior changed
