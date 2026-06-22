#!/usr/bin/env bash
# ══════════════════════════════════════════
#  MeTi v2 – Install Script (Linux/macOS)
#  Requires Python 3.11+
# ══════════════════════════════════════════

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

echo ""
echo -e "${CYAN}══════════════════════════════════════════${NC}"
echo -e "${BOLD}  MeTi v2 – Installation${NC}"
echo -e "${CYAN}══════════════════════════════════════════${NC}"
echo ""

# ── Helper: extract major.minor from "Python X.Y.Z" ──
get_py_version() {
    "$1" --version 2>&1 | sed -n 's/Python \([0-9]*\.[0-9]*\).*/\1/p'
}

check_py_ok() {
    local ver
    ver=$(get_py_version "$1" 2>/dev/null) || return 1
    local major minor
    major=$(echo "$ver" | cut -d. -f1)
    minor=$(echo "$ver" | cut -d. -f2)
    [ "$major" = "3" ] && [ "$minor" -ge 11 ] && return 0
    return 1
}

# ── Find suitable Python ──
PYTHON=""
for candidate in python3.12 python3.13 python3.11 python3 python; do
    if command -v "$candidate" &>/dev/null; then
        if check_py_ok "$candidate"; then
            PYTHON="$candidate"
            echo -e "${GREEN}✅ Found: $candidate ($(get_py_version "$candidate"))${NC}"
            break
        fi
    fi
done

if [ -z "$PYTHON" ]; then
    echo -e "${RED}❌ Python 3.11+ not found!${NC}"
    echo ""
    echo "  Ubuntu/Debian:"
    echo "    sudo apt install python3.12 python3.12-venv python3.12-dev"
    echo ""
    echo "  macOS:"
    echo "    brew install python@3.12"
    echo ""
    exit 1
fi

# ── Create / validate venv ──
VENV_DIR="$SCRIPT_DIR/.venv"

if [ -d "$VENV_DIR" ]; then
    if [ -f "$VENV_DIR/bin/python" ]; then
        if ! check_py_ok "$VENV_DIR/bin/python"; then
            echo -e "${YELLOW}⚠️  Existing venv too old, recreating...${NC}"
            rm -rf "$VENV_DIR"
        fi
    else
        rm -rf "$VENV_DIR"
    fi
fi

if [ ! -d "$VENV_DIR" ]; then
    echo -e "${CYAN}Creating virtual environment...${NC}"
    "$PYTHON" -m venv "$VENV_DIR" || {
        echo -e "${RED}❌ Failed to create venv. Install python3-venv:${NC}"
        echo "   sudo apt install python3.12-venv"
        exit 1
    }
fi

source "$VENV_DIR/bin/activate"

echo -e "${CYAN}Upgrading pip...${NC}"
pip install --upgrade pip --quiet 2>&1 || {
    echo -e "${RED}❌ pip upgrade failed${NC}"
    exit 1
}

echo -e "${CYAN}Installing dependencies...${NC}"
pip install -r requirements.txt 2>&1 || {
    echo -e "${RED}❌ Dependency installation failed!${NC}"
    echo "   Check the errors above and fix requirements.txt"
    exit 1
}

# ── Verify ──
echo ""
FINAL_VER=$(python --version 2>&1)
echo -e "${GREEN}✅ Python: $FINAL_VER${NC}"

python -c "
import aiogram, sqlalchemy, pydantic, httpx, yaml, apscheduler
print('✅ All dependencies installed')
" 2>&1 || {
    echo -e "${RED}❌ Dependency verification failed${NC}"
    exit 1
}

echo ""
echo -e "${GREEN}══════════════════════════════════════════${NC}"
echo -e "${GREEN}  ✅ Installation complete!${NC}"
echo -e "${GREEN}══════════════════════════════════════════${NC}"
echo ""
echo "  Next: ./run.sh"
echo ""
