#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
OUT_DIR="${ROOT_DIR}/android/app/src/main/jniLibs"
TARGETS="${ANDROID_TARGETS:-arm64-v8a armeabi-v7a x86_64}"

if ! command -v cargo-ndk >/dev/null 2>&1; then
  echo "cargo-ndk is required. Install via: cargo install cargo-ndk" >&2
  exit 1
fi

mkdir -p "${OUT_DIR}"

ARGS=()
for abi in ${TARGETS}; do
  ARGS+=(-t "${abi}")
done

echo "Building s3-fly-android JNI libraries (${TARGETS}) -> ${OUT_DIR}"
(
  cd "${ROOT_DIR}"
  cargo ndk "${ARGS[@]}" --platform 26 -o "${OUT_DIR}" build --release -p s3-fly-android
)

find "${OUT_DIR}" -name "libs3_fly_android.so" -exec ls -lh {} +
