#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PLUGIN_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

export PYTHONPATH="${PLUGIN_ROOT}/src${PYTHONPATH:+:${PYTHONPATH}}"

# 1. Prefer the plugin's dedicated virtual environment if present
if [[ -x "${PLUGIN_ROOT}/.venv/bin/python" ]]; then
  exec "${PLUGIN_ROOT}/.venv/bin/python" -m opportunity_scanner.server "$@"
fi

# 2. Otherwise use uv if installed (automatically provisions dependencies)
if command -v uv >/dev/null 2>&1; then
  exec uv run --directory "${PLUGIN_ROOT}" python -m opportunity_scanner.server "$@"
fi

# 3. Fallback to system python3
if command -v python3 >/dev/null 2>&1; then
  exec python3 -m opportunity_scanner.server "$@"
fi

echo "Error: Python 3.10+ not found. Please install Python or run setup in ${PLUGIN_ROOT}." >&2
exit 1
