#!/usr/bin/env bash
set -euo pipefail

# Generates ONE permanent 2048-bit RSA Android release keystore outside the Git repository,
# configures gitignored android/keystore.properties for local builds, and prints the exact
# 4 GitHub Actions Secrets so every CI APK updates cleanly in-place without uninstalling.

ROOT_DIR="$(cd "$(dirname "$0")/../.." && pwd)"
KEY_DIR="${S3HIVE_KEY_DIR:-${HOME}/.s3hive-keys}"
KEYSTORE_PATH="${KEY_DIR}/s3hive-release.jks"
KEY_ALIAS="${ANDROID_KEY_ALIAS:-s3hive}"
DNAME="${ANDROID_KEY_DNAME:-CN=S3-Hive, OU=Mobile, O=S3-Hive, L=Local, S=CA, C=US}"

KEYTOOL_BIN=""
if [[ -n "${JAVA_HOME:-}" && -x "${JAVA_HOME}/bin/keytool" ]]; then
  KEYTOOL_BIN="${JAVA_HOME}/bin/keytool"
else
  for candidate in /Library/Java/JavaVirtualMachines/*/Contents/Home/bin/keytool; do
    if [[ -x "${candidate}" ]]; then
      KEYTOOL_BIN="${candidate}"
      break
    fi
  done
fi
if [[ -z "${KEYTOOL_BIN}" ]] && command -v keytool >/dev/null 2>&1; then
  KEYTOOL_BIN="$(command -v keytool)"
fi
if [[ -z "${KEYTOOL_BIN}" ]]; then
  echo "Error: keytool (from JDK) not found. Install Temurin/OpenJDK or set JAVA_HOME." >&2
  exit 1
fi

mkdir -p "${KEY_DIR}"
chmod 700 "${KEY_DIR}"

if [[ -f "${KEYSTORE_PATH}" ]]; then
  echo "Existing keystore found at: ${KEYSTORE_PATH}"
  echo "Refusing to overwrite it (keep your original keystore so in-place APK upgrades never break!)."
  echo "To inspect or re-export base64, run: base64 -i \"${KEYSTORE_PATH}\" | tr -d '\\n'"
  exit 0
fi

if [[ -n "${ANDROID_KEYSTORE_PASSWORD:-}" ]]; then
  STORE_PASS="${ANDROID_KEYSTORE_PASSWORD}"
else
  # Generate a strong 24-character random password safely (avoids pipefail SIGPIPE)
  STORE_PASS="$(openssl rand -hex 16)"
fi
KEY_PASS="${ANDROID_KEY_PASSWORD:-${STORE_PASS}}"

"${KEYTOOL_BIN}" -genkeypair -v \
  -keystore "${KEYSTORE_PATH}" \
  -storetype PKCS12 \
  -alias "${KEY_ALIAS}" \
  -keyalg RSA \
  -keysize 2048 \
  -validity 10000 \
  -storepass "${STORE_PASS}" \
  -keypass "${KEY_PASS}" \
  -dname "${DNAME}"

chmod 600 "${KEYSTORE_PATH}"

# Write local gitignored keystore.properties for local Gradle builds
PROPS_PATH="${ROOT_DIR}/android/keystore.properties"
cat > "${PROPS_PATH}" <<EOF
storeFile=${KEYSTORE_PATH}
storePassword=${STORE_PASS}
keyAlias=${KEY_ALIAS}
keyPassword=${KEY_PASS}
EOF
chmod 600 "${PROPS_PATH}"

B64="$(base64 < "${KEYSTORE_PATH}" | tr -d '\n')"

echo ""
echo "========================================================================"
echo "  Permanent Android Release Keystore Created!"
echo "========================================================================"
echo "Saved safely OUTSIDE Git at: ${KEYSTORE_PATH}"
echo "Local Gradle config written (gitignored): ${PROPS_PATH}"
echo ""
echo "Add these 4 Repository Secrets in GitHub:"
echo "  Settings -> Secrets and variables -> Actions -> New repository secret"
echo ""
echo "1) ANDROID_KEY_ALIAS:"
echo "   ${KEY_ALIAS}"
echo ""
echo "2) ANDROID_KEYSTORE_PASSWORD:"
echo "   ${STORE_PASS}"
echo ""
echo "3) ANDROID_KEY_PASSWORD:"
echo "   ${KEY_PASS}"
echo ""
echo "4) ANDROID_KEYSTORE_BASE64:"
echo "${B64}"
echo ""
echo "IMPORTANT: Back up ${KEYSTORE_PATH} and the password in your password manager!"
echo "========================================================================"
