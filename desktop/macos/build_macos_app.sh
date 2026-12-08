#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
VERSION="${S3_HIVE_VERSION:-0.1.0}"
ARCH="$(uname -m)"
DIST_DIR="${ROOT_DIR}/dist/macos"
APP_DIR="${DIST_DIR}/S3-Hive.app"
DESKTOP_BIN="${ROOT_DIR}/target/release/s3-fly-desktop"
NODE_BIN="${ROOT_DIR}/target/release/s3-fly-node"
HIVE_BIN="${ROOT_DIR}/target/release/s3-hive"

if [[ ! -f "${DESKTOP_BIN}" ]]; then
  echo "Missing ${DESKTOP_BIN}; run cargo build --release -p s3-fly-desktop -p s3-fly-server -p s3-hive first." >&2
  exit 1
fi

rm -rf "${DIST_DIR}"
mkdir -p "${APP_DIR}/Contents/MacOS" "${APP_DIR}/Contents/Resources"

install -m 0755 "${DESKTOP_BIN}" "${APP_DIR}/Contents/MacOS/s3-fly-desktop"
if [[ -f "${NODE_BIN}" ]]; then
  install -m 0755 "${NODE_BIN}" "${APP_DIR}/Contents/MacOS/s3-fly-node"
fi
if [[ -f "${HIVE_BIN}" ]]; then
  install -m 0755 "${HIVE_BIN}" "${APP_DIR}/Contents/MacOS/s3-hive"
fi
install -m 0644 "${ROOT_DIR}/desktop/assets/s3-hive.svg" "${APP_DIR}/Contents/Resources/s3-hive.svg"

cat > "${APP_DIR}/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key>
  <string>S3-Hive</string>
  <key>CFBundleDisplayName</key>
  <string>S3-Hive</string>
  <key>CFBundleIdentifier</key>
  <string>com.s3hive.desktop</string>
  <key>CFBundleVersion</key>
  <string>${VERSION}</string>
  <key>CFBundleShortVersionString</key>
  <string>${VERSION}</string>
  <key>CFBundleExecutable</key>
  <string>s3-fly-desktop</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>LSMinimumSystemVersion</key>
  <string>13.0</string>
  <key>NSHighResolutionCapable</key>
  <true/>
</dict>
</plist>
EOF

ZIP_OUT="${DIST_DIR}/S3-Hive-macOS-${ARCH}.zip"
(cd "${DIST_DIR}" && zip -r -y "${ZIP_OUT}" S3-Hive.app)
echo "Built macOS app bundle archive: ${ZIP_OUT}"
ls -lh "${ZIP_OUT}"
