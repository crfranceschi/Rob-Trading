#!/bin/bash
# SessionStart hook for Claude Code on the web.
# Installs Python dependencies so tests and tooling work in remote sessions.
set -euo pipefail

# Only run in the remote (Claude Code on the web) environment.
if [ "${CLAUDE_CODE_REMOTE:-}" != "true" ]; then
  exit 0
fi

cd "${CLAUDE_PROJECT_DIR:-.}"

echo "[session-start] Installing Python dependencies..."

# MetaTrader5 is a Windows-only package with no Linux distribution, so it cannot
# be installed in the remote Linux container. Install everything else from
# requirements.txt, filtering out that line (comments and blank lines kept out).
grep -viE '^\s*MetaTrader5' requirements.txt \
  | grep -vE '^\s*#' \
  | grep -vE '^\s*$' > /tmp/requirements-remote.txt

python3 -m pip install --quiet --disable-pip-version-check -r /tmp/requirements-remote.txt

echo "[session-start] Dependencies installed."
