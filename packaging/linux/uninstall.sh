#!/usr/bin/env bash
set -euo pipefail

BIN_DIR="${HOME}/.local/bin"
APPS_DIR="${HOME}/.local/share/applications"
ICON_FILE="${HOME}/.local/share/icons/hicolor/256x256/apps/qualityscaler.png"
DESKTOP_FILE="${APPS_DIR}/QualityScaler.desktop"

rm -f "${BIN_DIR}/qualityscaler" "${BIN_DIR}/qs-cli" "${ICON_FILE}" "${DESKTOP_FILE}"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "${APPS_DIR}" >/dev/null 2>&1 || true
fi

echo "Removed QualityScaler user symlinks, icon, and desktop entry."
echo "You can now delete this directory if you wish."
