#!/usr/bin/env bash
set -euo pipefail

# Build S3HiveCore.xcframework (Embedded Pure-Rust Engine for Native SwiftUI iOS App)
# Produces a single universal XCFramework supporting:
#   - Physical iPhone & iPad (aarch64-apple-ios)
#   - Apple Silicon iOS Simulator (aarch64-apple-ios-sim)

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT_DIR="${ROOT_DIR}/ios/Frameworks"
XCFRAMEWORK="${OUT_DIR}/S3HiveCore.xcframework"
HEADERS_DIR="${ROOT_DIR}/crates/s3-fly-ios/include"

if ! xcodebuild -version >/dev/null 2>&1; then
  echo "ERROR: Full Xcode.app is required to package S3HiveCore.xcframework."
  echo "Install Xcode from the Mac App Store, then run:"
  echo "  sudo xcode-select -s /Applications/Xcode.app/Contents/Developer"
  exit 1
fi

echo "==> Installing Rust iOS targets (if missing)..."
rustup target add aarch64-apple-ios aarch64-apple-ios-sim

echo "==> Building s3-fly-ios for physical iPhone (aarch64-apple-ios, release)..."
cargo build --manifest-path "${ROOT_DIR}/Cargo.toml" \
  -p s3-fly-ios --target aarch64-apple-ios --release

echo "==> Building s3-fly-ios for Apple Silicon iOS Simulator (aarch64-apple-ios-sim, release)..."
cargo build --manifest-path "${ROOT_DIR}/Cargo.toml" \
  -p s3-fly-ios --target aarch64-apple-ios-sim --release

rm -rf "${XCFRAMEWORK}"
mkdir -p "${OUT_DIR}"

echo "==> Packaging ${XCFRAMEWORK}..."
xcodebuild -create-xcframework \
  -library "${ROOT_DIR}/target/aarch64-apple-ios/release/libs3_fly_ios.a" \
  -headers "${HEADERS_DIR}" \
  -library "${ROOT_DIR}/target/aarch64-apple-ios-sim/release/libs3_fly_ios.a" \
  -headers "${HEADERS_DIR}" \
  -output "${XCFRAMEWORK}"

echo ""
echo "SUCCESS: Built ${XCFRAMEWORK}"
echo "Next step: Open ios/S3HiveApp/S3HiveApp.xcodeproj in Xcode, drag ios/Frameworks/S3HiveCore.xcframework"
echo "into 'Frameworks, Libraries, and Embedded Content' (Do Not Embed, staticlib), select your iPhone, and press Cmd+R!"
