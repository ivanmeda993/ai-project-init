#!/usr/bin/env bash
# install.sh — install ai-project-init skill into ~/.claude/skills/
#
# Usage:
#   curl -sSL https://raw.githubusercontent.com/ivanmilicevicmeda/ai-project-init/main/install.sh | bash
#
# Or, if you've already cloned the repo:
#   bash install.sh

set -euo pipefail

REPO_URL="${REPO_URL:-https://github.com/ivanmilicevicmeda/ai-project-init.git}"
BRANCH="${BRANCH:-main}"
SKILL_NAME="ai-project-init"
DEST="${HOME}/.claude/skills/${SKILL_NAME}"

color_red()    { printf "\033[31m%s\033[0m" "$1"; }
color_green()  { printf "\033[32m%s\033[0m" "$1"; }
color_yellow() { printf "\033[33m%s\033[0m" "$1"; }
color_blue()   { printf "\033[34m%s\033[0m" "$1"; }
header()       { printf "\n$(color_blue '%s')\n" "$1"; }
ok()           { printf "  $(color_green '✓') %s\n" "$1"; }
warn()         { printf "  $(color_yellow '⚠') %s\n" "$1"; }
fail()         { printf "  $(color_red '✗') %s\n" "$1"; exit 1; }

header "ai-project-init installer"

# Detect environment
if ! command -v git >/dev/null 2>&1; then
  fail "git is required but not installed."
fi

# Decide source: cloned repo or remote
if [[ -d "skills/${SKILL_NAME}" ]] && [[ -f "skills/${SKILL_NAME}/SKILL.md" ]]; then
  SRC="$(pwd)/skills/${SKILL_NAME}"
  ok "running from cloned repo: $(pwd)"
elif [[ -d "${SKILL_NAME}/skills/${SKILL_NAME}" ]]; then
  SRC="$(pwd)/${SKILL_NAME}/skills/${SKILL_NAME}"
  ok "running from parent of cloned repo"
else
  TMPDIR=$(mktemp -d)
  trap 'rm -rf "$TMPDIR"' EXIT
  ok "cloning ${REPO_URL} (branch ${BRANCH}) into temp dir"
  git clone --depth 1 --branch "${BRANCH}" "${REPO_URL}" "${TMPDIR}/${SKILL_NAME}" 2>&1 | sed 's/^/    /'
  SRC="${TMPDIR}/${SKILL_NAME}/skills/${SKILL_NAME}"
fi

if [[ ! -f "${SRC}/SKILL.md" ]]; then
  fail "could not find SKILL.md at ${SRC}"
fi

# Backup existing install if present
if [[ -d "${DEST}" ]]; then
  BACKUP="${DEST}.bak-$(date +%Y%m%d-%H%M%S)"
  warn "found existing skill at ${DEST}"
  mv "${DEST}" "${BACKUP}"
  ok "backed up to ${BACKUP}"
fi

mkdir -p "$(dirname "${DEST}")"
cp -r "${SRC}" "${DEST}"
ok "skill copied to ${DEST}"

# Make scripts executable
find "${DEST}/scripts" -name '*.py' -exec chmod +x {} \; 2>/dev/null || true
find "${DEST}/assets/shared/claude/scripts" -name '*.sh' -exec chmod +x {} \; 2>/dev/null || true
ok "scripts marked executable"

# Verify
if [[ -f "${DEST}/SKILL.md" ]] && [[ -d "${DEST}/assets" ]] && [[ -d "${DEST}/references" ]]; then
  ok "install verified"
else
  fail "install verification failed"
fi

header "Next steps"
cat <<EOF
  1. Open Claude Code.
  2. In any project, ask:

       "init this project for AI"

     or in Serbian:

       "namesti claude rules ovde"

  3. The skill will detect the stack, ask confirmation, then write the system.

Documentation: https://github.com/ivanmilicevicmeda/ai-project-init
Issues:        https://github.com/ivanmilicevicmeda/ai-project-init/issues
EOF
