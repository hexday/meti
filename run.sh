#!/usr/bin/env bash
# ══════════════════════════════════════════
#  MeTi v2 – Run Script (Linux/macOS)
# ══════════════════════════════════════════

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

VENV_DIR="$SCRIPT_DIR/.venv"

# ── Check venv ──
if [ ! -f "$VENV_DIR/bin/python" ]; then
    echo "⚠️  Virtual environment not found. Running install.sh..."
    bash "$SCRIPT_DIR/install.sh" || exit 1
fi

source "$VENV_DIR/bin/activate"

# ── Verify Python version ──
PY_VER=$(python --version 2>&1 | sed -n 's/Python \([0-9]*\.[0-9]*\).*/\1/p')
PY_MINOR=$(echo "$PY_VER" | cut -d. -f2)

if [ "$PY_MINOR" -lt 11 ]; then
    echo "❌ Venv has Python $PY_VER but 3.11+ required."
    echo "   Delete .venv and re-run: ./install.sh"
    exit 1
fi

echo "🚀 Starting MeTi v2 (Python $PY_VER)"
echo ""

exec python main.py "$@"
