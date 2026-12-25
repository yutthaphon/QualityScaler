#!/usr/bin/env bash
set -euo pipefail

SELF_PATH="$(readlink -f "${BASH_SOURCE[0]}")"
APP_DIR="$(dirname "${SELF_PATH}")"

BIN_DIR="${HOME}/.local/bin"
APPS_DIR="${HOME}/.local/share/applications"
ICON_DIR="${HOME}/.local/share/icons/hicolor/256x256/apps"
DESKTOP_FILE="${APPS_DIR}/QualityScaler.desktop"

mkdir -p "${BIN_DIR}" "${APPS_DIR}" "${ICON_DIR}"

ln -sfn "${APP_DIR}/QualityScaler" "${BIN_DIR}/qualityscaler"
ln -sfn "${APP_DIR}/qs-cli" "${BIN_DIR}/qs-cli"

if [ -f "${APP_DIR}/Assets/logo.png" ]; then
    cp -f "${APP_DIR}/Assets/logo.png" "${ICON_DIR}/qualityscaler.png"
fi

cat > "${DESKTOP_FILE}" <<EOF
[Desktop Entry]
Type=Application
Name=QualityScaler
Comment=AI Image/Video Upscaler (CUDA 12 / CPU)
Exec="${APP_DIR}/QualityScaler" %F
Icon=qualityscaler
Terminal=false
Categories=AudioVideo;Graphics;Video;
StartupNotify=true
EOF

chmod 644 "${DESKTOP_FILE}"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "${APPS_DIR}" >/dev/null 2>&1 || true
fi

echo "Installed QualityScaler user integration:"
echo "  GUI command: ${BIN_DIR}/qualityscaler"
echo "  CLI command: ${BIN_DIR}/qs-cli"
echo "  Launcher:    ${DESKTOP_FILE}"
echo "To remove later, run: ${APP_DIR}/uninstall.sh"
