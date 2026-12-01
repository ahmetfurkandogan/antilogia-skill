#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

TMP_ROOT="$(mktemp -d)"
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

echo "2. Testing fresh copy install from different working directory into path with spaces..."
(cd "$TMP_ROOT" && "$INSTALL_SH" --target all --home "$TMP_HOME")

for dest in "${TARGETS[@]}"; do
  assert_dir_not_symlink "$dest"
  assert_file "$dest/SKILL.md"
  assert_file "$dest/references/domains.md"
  assert_file "$dest/references/fallacies.md"
  assert_file "$dest/scripts/decision_log.py"
  [[ ! -e "$dest/dialectica" ]] || fail "Unexpected nested dialectica/dialectica at $dest/dialectica"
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
done

echo "6. Testing installed CLI execution..."
python3 "$TMP_HOME/.agents/skills/dialectica/scripts/decision_log.py" --help >/dev/null || fail "Installed decision_log.py --help failed"

echo "7. Testing invalid arguments and security guards..."
assert_exit_code 2 "$INSTALL_SH" --target foo --home "$TMP_HOME"
assert_exit_code 2 "$INSTALL_SH" --mode bar --home "$TMP_HOME"
assert_exit_code 2 "$INSTALL_SH" --target all --home ""
assert_exit_code 2 "$INSTALL_SH" --target all --home "/"
assert_exit_code 0 "$INSTALL_SH" --help

echo "ALL INSTALL TESTS PASSED"
