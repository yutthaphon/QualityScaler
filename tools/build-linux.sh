#!/usr/bin/env bash
# Build a self-contained QualityScaler (--onedir) bundle for Linux.
#
#   sudo apt install python3 python3-venv python3-tk ffmpeg
#   python3 -m venv .venv && .venv/bin/pip install -r requirements-linux.txt
#   tools/build-linux.sh
#
# Result: dist/QualityScaler/ (GUI/CLI binary, qs-cli wrapper, install.sh,
# AI-onnx/, and Assets/ without ffplay).

set -euo pipefail

cd "$(dirname "$0")/.."

PYTHON="${PYTHON:-.venv/bin/python}"

if [ ! -x "$PYTHON" ]; then
    echo "Virtualenv interpreter not found: $PYTHON" >&2
    echo "Create it first: python3 -m venv .venv && .venv/bin/pip install -r requirements-linux.txt" >&2
    exit 1
fi

"$PYTHON" -m PyInstaller --noconfirm --clean QualityScaler.spec

echo
echo "Built: dist/QualityScaler/"
echo "GUI:   ./dist/QualityScaler/QualityScaler"
echo "CLI:   ./dist/QualityScaler/qs-cli --help"
