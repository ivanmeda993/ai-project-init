#!/usr/bin/env bash
# statusline — short status string shown in Claude Code's input bar.
# Reads the current git branch + last commit short-hash + dirty marker
# and reports the workspace at a glance.
#
# Wired via .claude/settings.json `statusLine.command`.

set -uo pipefail

# Read JSON input from stdin (Claude Code passes session info)
INPUT=$(cat 2>/dev/null || true)
CWD=$(printf '%s' "$INPUT" | jq -r '.workspace.current_dir // .cwd // empty' 2>/dev/null || pwd)

cd "$CWD" 2>/dev/null || cd "$(pwd)"

# Project name from package.json or folder name
PROJECT=$(jq -r '.name // empty' package.json 2>/dev/null || basename "$PWD")

# Git branch + dirty marker
BRANCH=$(git symbolic-ref --short HEAD 2>/dev/null || git rev-parse --short HEAD 2>/dev/null || echo "no-git")
DIRTY=""
if git diff --quiet 2>/dev/null && git diff --cached --quiet 2>/dev/null; then
  DIRTY=""
else
  DIRTY="*"
fi

# Optional: model from input JSON
MODEL=$(printf '%s' "$INPUT" | jq -r '.model.display_name // .model.id // empty' 2>/dev/null)

# Compose
if [[ -n "$MODEL" ]]; then
  printf '%s · %s%s · %s' "$PROJECT" "$BRANCH" "$DIRTY" "$MODEL"
else
  printf '%s · %s%s' "$PROJECT" "$BRANCH" "$DIRTY"
fi
