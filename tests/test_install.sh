#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

BASE_TMP="${TMPDIR:-/tmp}"
TMP_ROOT="$(mktemp -d "${BASE_TMP%/}/dialectica-test.XXXXXX")"
cleanup() {
  rm -rf -- "$TMP_ROOT"
}
trap cleanup EXIT

TMP_HOME="$TMP_ROOT/home with spaces"
mkdir -p -- "$TMP_HOME"

fail() {
  echo "FAIL: $*" >&2
  exit 1
}

assert_file() {
  local path="$1"
  [[ -f "$path" ]] || fail "Expected file does not exist: $path"
}

assert_dir_not_symlink() {
  local path="$1"
  [[ -d "$path" && ! -L "$path" ]] || fail "Expected real directory (non-symlink): $path"
}

assert_symlink_to_source() {
  local link_path="$1"
  local expected_src="$2"
  [[ -L "$link_path" ]] || fail "Expected symlink at: $link_path"
  local target
  target="$(python3 -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "$link_path")"
  local expected_real
  expected_real="$(python3 -c 'import os, sys; print(os.path.realpath(sys.argv[1]))' "$expected_src")"
  [[ "$target" == "$expected_real" ]] || fail "Symlink $link_path resolves to '$target', expected '$expected_real'"
}

assert_exit_code() {
  local expected="$1"
  shift
  local rc=0
  "$@" >/dev/null 2>&1 || rc=$?
  [[ "$rc" -eq "$expected" ]] || fail "Expected exit code $expected for [$*], got $rc"
}

echo "1. Validating plugin manifests..."
for manifest in "$REPO_ROOT/.claude-plugin/plugin.json" "$REPO_ROOT/.codex-plugin/plugin.json"; do
  assert_file "$manifest"
  python3 -m json.tool "$manifest" >/dev/null || fail "Invalid JSON in $manifest"
  python3 - "$manifest" <<'PY' || fail "Manifest fields invalid in $manifest"
import json, sys
with open(sys.argv[1], "r", encoding="utf-8") as f:
    data = json.load(f)
assert data.get("name") == "dialectica", f"Unexpected name: {data.get('name')}"
assert data.get("skills") == "./skills", f"Unexpected skills: {data.get('skills')}"
version = data.get("version")
assert isinstance(version, str) and version.strip(), f"Missing/empty version: {version!r}"
description = data.get("description")
assert isinstance(description, str) and description.strip(), f"Missing/empty description: {description!r}"
PY
done

INSTALL_SH="$REPO_ROOT/install.sh"
[[ -x "$INSTALL_SH" ]] || fail "install.sh is missing or not executable: $INSTALL_SH"

TARGETS=(
  "$TMP_HOME/.claude/skills/dialectica"
  "$TMP_HOME/.codex/skills/dialectica"
  "$TMP_HOME/.agents/skills/dialectica"
)
SOURCE_SKILL="$REPO_ROOT/skills/dialectica"

# Ensure __pycache__ exists in source scripts before copy to verify pruning
python3 -B -c 'import py_compile, sys; py_compile.compile(sys.argv[1])' "$SOURCE_SKILL/scripts/decision_log.py" 2>/dev/null || true
python3 -c 'import sys; sys.path.insert(0, sys.argv[1]); import decision_log' "$SOURCE_SKILL/scripts"

echo "2. Testing fresh copy install from different working directory into path with spaces..."
(cd "$TMP_ROOT" && "$INSTALL_SH" --target all --home "$TMP_HOME")

for dest in "${TARGETS[@]}"; do
  assert_dir_not_symlink "$dest"
  assert_file "$dest/SKILL.md"
  assert_file "$dest/references/domains.md"
  assert_file "$dest/references/fallacies.md"
  assert_file "$dest/scripts/decision_log.py"
  [[ ! -e "$dest/dialectica" ]] || fail "Unexpected nested dialectica/dialectica at $dest/dialectica"
  [[ -z "$(find "$dest" -name "__pycache__")" ]] || fail "Unexpected __pycache__ found in $dest"
done

echo "3. Testing idempotent second copy install..."
"$INSTALL_SH" --target all --home "$TMP_HOME"
for dest in "${TARGETS[@]}"; do
  assert_dir_not_symlink "$dest"
  assert_file "$dest/SKILL.md"
  assert_file "$dest/references/domains.md"
  assert_file "$dest/references/fallacies.md"
  assert_file "$dest/scripts/decision_log.py"
  [[ ! -e "$dest/dialectica" ]] || fail "Nested dialectica/dialectica created on re-install at $dest/dialectica"
  [[ -z "$(find "$dest" -name "__pycache__")" ]] || fail "Unexpected __pycache__ found after re-install in $dest"
done

echo "4. Testing symlink mode replacing copy install cleanly..."
"$INSTALL_SH" --target all --home "$TMP_HOME" --mode symlink
for dest in "${TARGETS[@]}"; do
  assert_symlink_to_source "$dest" "$SOURCE_SKILL"
  assert_file "$dest/SKILL.md"
  assert_file "$dest/references/domains.md"
  assert_file "$dest/references/fallacies.md"
  assert_file "$dest/scripts/decision_log.py"
done

echo "5. Testing copy mode replacing symlink install cleanly..."
"$INSTALL_SH" --target all --home "$TMP_HOME" --mode copy
for dest in "${TARGETS[@]}"; do
  assert_dir_not_symlink "$dest"
  assert_file "$dest/SKILL.md"
  assert_file "$dest/references/domains.md"
  assert_file "$dest/references/fallacies.md"
  assert_file "$dest/scripts/decision_log.py"
  [[ ! -e "$dest/dialectica" ]] || fail "Nested dialectica/dialectica created after symlink->copy at $dest/dialectica"
  [[ -z "$(find "$dest" -name "__pycache__")" ]] || fail "Unexpected __pycache__ found after symlink->copy in $dest"
done

echo "6. Testing single-target isolation (--target claude)..."
SINGLE_HOME="$TMP_ROOT/single target home"
mkdir -p -- "$SINGLE_HOME"
"$INSTALL_SH" --target claude --home "$SINGLE_HOME"
assert_dir_not_symlink "$SINGLE_HOME/.claude/skills/dialectica"
assert_file "$SINGLE_HOME/.claude/skills/dialectica/SKILL.md"
[[ ! -e "$SINGLE_HOME/.codex" ]] || fail "Single-target claude unexpectedly created .codex"
[[ ! -e "$SINGLE_HOME/.agents" ]] || fail "Single-target claude unexpectedly created .agents"

echo "7. Testing installed CLI execution..."
python3 "$TMP_HOME/.agents/skills/dialectica/scripts/decision_log.py" --help >/dev/null || fail "Installed decision_log.py --help failed"

echo "8. Testing invalid arguments and security guards..."
assert_exit_code 2 "$INSTALL_SH" --target foo --home "$TMP_HOME"
assert_exit_code 2 "$INSTALL_SH" --mode bar --home "$TMP_HOME"
assert_exit_code 2 "$INSTALL_SH" --target
assert_exit_code 2 "$INSTALL_SH" --home
assert_exit_code 2 "$INSTALL_SH" --mode
assert_exit_code 2 "$INSTALL_SH" --unknown
assert_exit_code 2 "$INSTALL_SH" --target all --home ""
assert_exit_code 2 "$INSTALL_SH" --target all --home "/"
assert_exit_code 2 "$INSTALL_SH" --target all --home "///"
assert_exit_code 2 "$INSTALL_SH" --target all --home "/tmp/.."
assert_exit_code 2 "$INSTALL_SH" --target all --home ".."
assert_exit_code 2 "$INSTALL_SH" --target all --home "-foo"
ln -s / "$TMP_ROOT/root_link"
assert_exit_code 2 "$INSTALL_SH" --target claude --home "$TMP_ROOT/root_link"
ln -s "$TMP_ROOT/nonexistent_home_target" "$TMP_ROOT/dangling_home_link"
assert_exit_code 2 "$INSTALL_SH" --target claude --home "$TMP_ROOT/dangling_home_link"
assert_exit_code 0 "$INSTALL_SH" --help

echo "9. Testing self-destruction guard (symlinked parent to repo skills)..."
MOCK_REPO="$TMP_ROOT/mock_repo"
mkdir -p -- "$MOCK_REPO/skills"
cp -RPp -- "$INSTALL_SH" "$MOCK_REPO/install.sh"
cp -RPp -- "$SOURCE_SKILL" "$MOCK_REPO/skills/dialectica"
SELF_HOME="$TMP_ROOT/self_destruct_home"
mkdir -p -- "$SELF_HOME/.claude"
ln -s -- "$MOCK_REPO/skills" "$SELF_HOME/.claude/skills"
assert_exit_code 2 "$MOCK_REPO/install.sh" --target claude --home "$SELF_HOME"
assert_file "$MOCK_REPO/skills/dialectica/SKILL.md"
assert_file "$MOCK_REPO/skills/dialectica/scripts/decision_log.py"

echo "ALL INSTALL TESTS PASSED"
