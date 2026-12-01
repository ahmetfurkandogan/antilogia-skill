#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -P -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SOURCE_DIR="$SCRIPT_DIR/skills/dialectica"

TARGET="all"
TARGET_HOME="${HOME:-}"
MODE="copy"

usage() {
  cat <<'EOF'
Usage: install.sh [OPTIONS]

Install the Dialectica skill package for Claude Code, Codex, and/or Antigravity.

Options:
  --target {claude|codex|antigravity|all}  Platform target (default: all)
  --home DIR                               Home directory override (default: $HOME)
  --mode {copy|symlink}                    Install mode (default: copy)
  -h, --help                               Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --target)
      if [[ $# -lt 2 ]]; then
        echo "Error: --target requires a value." >&2
        exit 2
      fi
      TARGET="$2"
      shift 2
      ;;
    --home)
      if [[ $# -lt 2 ]]; then
        echo "Error: --home requires a value." >&2
        exit 2
      fi
      TARGET_HOME="$2"
      shift 2
      ;;
    --mode)
      if [[ $# -lt 2 ]]; then
        echo "Error: --mode requires a value." >&2
        exit 2
      fi
      MODE="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Error: Unknown argument: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

case "$TARGET" in
  claude|codex|antigravity|all)
    ;;
  *)
    echo "Error: Invalid --target '$TARGET'. Must be one of: claude, codex, antigravity, all." >&2
    exit 2
    ;;
esac

case "$MODE" in
  copy|symlink)
    ;;
  *)
    echo "Error: Invalid --mode '$MODE'. Must be one of: copy, symlink." >&2
    exit 2
    ;;
esac

if [[ -z "$TARGET_HOME" || "$TARGET_HOME" == "/" ]]; then
  echo "Error: --home must be a non-empty path other than '/'." >&2
  exit 2
fi

if [[ "$TARGET_HOME" == -* ]]; then
  echo "Error: --home must not start with '-'." >&2
  exit 2
fi

if [[ "$TARGET_HOME" =~ (^|/)\.\.(/|$) ]]; then
  echo "Error: --home must not contain '..' path segments." >&2
  exit 2
fi

while [[ "$TARGET_HOME" == */ ]]; do
  TARGET_HOME="${TARGET_HOME%/}"
done

if [[ -z "$TARGET_HOME" || "$TARGET_HOME" == "/" ]]; then
  echo "Error: --home must be a non-empty path other than '/'." >&2
  exit 2
fi

if [[ -L "$TARGET_HOME" && ! -e "$TARGET_HOME" ]]; then
  echo "Error: --home '$TARGET_HOME' is a dangling symlink." >&2
  exit 2
fi

if [[ -e "$TARGET_HOME" ]]; then
  if [[ ! -d "$TARGET_HOME" ]]; then
    echo "Error: --home '$TARGET_HOME' exists and is not a directory." >&2
    exit 2
  fi
  real_home="$(cd -P -- "$TARGET_HOME" && pwd)"
  if [[ -z "$real_home" || "$real_home" == "/" ]]; then
    echo "Error: --home must not resolve to '/'." >&2
    exit 2
  fi
fi

if [[ ! -d "$SOURCE_DIR" || ! -f "$SOURCE_DIR/SKILL.md" ]]; then
  echo "Error: Canonical skill directory not found at '$SOURCE_DIR'." >&2
  exit 2
fi

REAL_SOURCE="$(cd -P -- "$SOURCE_DIR" && pwd)"

install_one() {
  local dest="$1"
  local parent_dir
  local real_parent

  if [[ -z "$dest" || "$dest" == "/" || "$dest" != */dialectica ]]; then
    echo "Error: Refusing unsafe destination path '$dest'." >&2
    exit 2
  fi

  parent_dir="$(dirname -- "$dest")"
  mkdir -p -- "$parent_dir"

  real_parent="$(cd -P -- "$parent_dir" && pwd)"
  if [[ -z "$real_parent" || "$real_parent" == "/" ]]; then
    echo "Error: Refusing unsafe resolved parent directory '$real_parent'." >&2
    exit 2
  fi

  if [[ "$real_parent/$(basename -- "$dest")" == "$REAL_SOURCE" ]]; then
    echo "Error: Refusing self-destructive install over canonical source '$REAL_SOURCE'." >&2
    exit 2
  fi

  if [[ -L "$dest" ]]; then
    rm -f -- "$dest"
  elif [[ -e "$dest" ]]; then
    rm -rf -- "$dest"
  fi

  if [[ "$MODE" == "symlink" ]]; then
    ln -s -- "$SOURCE_DIR" "$dest"
    echo "Linked dialectica -> $dest"
  else
    mkdir -p -- "$dest"
    cp -RPp -- "$SOURCE_DIR/." "$dest/"
    find -- "$dest" -type d -name "__pycache__" -prune -exec rm -rf -- {} +
    echo "Installed dialectica -> $dest"
  fi
}

if [[ "$TARGET" == "claude" || "$TARGET" == "all" ]]; then
  install_one "$TARGET_HOME/.claude/skills/dialectica"
fi

if [[ "$TARGET" == "codex" || "$TARGET" == "all" ]]; then
  install_one "$TARGET_HOME/.codex/skills/dialectica"
fi

if [[ "$TARGET" == "antigravity" || "$TARGET" == "all" ]]; then
  install_one "$TARGET_HOME/.agents/skills/dialectica"
fi
