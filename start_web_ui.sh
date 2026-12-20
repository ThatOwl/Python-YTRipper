#!/bin/bash
# Start the Python-YTRipper web UI/backend from the repository root.
# See README_WebUI.md for environment overrides.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR" || exit 1

echo "Repository root: $SCRIPT_DIR"

if [ "${YTRIPPER_WEB_UPDATE_REPO:-0}" = "1" ]; then
    bash "$SCRIPT_DIR/microtools/install.sh" --repo-only || exit 1
fi

VENV_DIR=".venv"
if [ ! -d "$VENV_DIR" ]; then
    echo "Creating virtual environment..."
    python3 -m venv "$VENV_DIR" || exit 1
fi

VENV_PYTHON="$SCRIPT_DIR/$VENV_DIR/bin/python3"
if [ ! -x "$VENV_PYTHON" ]; then
    VENV_PYTHON="$SCRIPT_DIR/$VENV_DIR/bin/python"
fi

if [ ! -x "$VENV_PYTHON" ]; then
    echo "Could not find a Python interpreter in $VENV_DIR" >&2
    exit 1
fi

export PROJECT_ROOT="$SCRIPT_DIR"
export PYTHONPATH="$SCRIPT_DIR/source${PYTHONPATH:+:$PYTHONPATH}"

exec "$VENV_PYTHON" -m web.launcher
