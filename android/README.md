# S3-Hive Native Android App (Kotlin + Jetpack Compose + Embedded Rust JNI)

Runs the full pure-Rust S3-Hive storage engine (`crates/s3-fly-android` -> `libs3_fly_android.so`) natively on Android 8.0+ (`minSdk = 26`, `arm64-v8a`, `armeabi-v7a`, `x86_64`) with Material 3 Jetpack Compose UI:

- **My Drive**: Common, Private Lockbox (zero-knowledge 16-word Argon2id), and Local Only lanes, optimistic animated upload bars, system document/media picker, and `from Android` / `from Mac` / `from iPhone` device badges.
- **Hives & Sharing**: Create/Join Hives via passphrase, `s3fly://join?...` deep links, or live CameraX + ZXing QR scanner, storage breakdown bars, per-Hive storage caps, and `Your device` / `Other member` pills.
- **Identity & Safety**: Zero-server Option A Cryptographic User Identity QR pairing (scan from Mac/Linux/Windows/iPhone with automatic zero-loss Private Lockbox migration), WORM immutable snapshots, PoR audits, and the Poisson-Binomial Availability Lab.
- **Mobile Peer**: Live Android `BatteryManager` charging state and `WorkManager` overnight charging sync.

## Try it with Linux

Install the release APK, join a Hive created on Linux, and open a shared sample file. [Linux and Android quickstart](../docs/quickstart-linux-android.md)

## Permanent Release Keystore (Seamless In-Place Updates)

By default, builds without a release keystore fall back to a temporary debug key. To ensure every future GitHub Actions APK updates cleanly in-place without uninstalling:

1. Generate your personal keystore once (stored safely outside Git at `~/.s3hive-keys/s3hive-release.jks`):
   ```bash
   ./android/scripts/create_release_keystore.sh
   ```
2. Add the 4 printed values to **GitHub -> Settings -> Secrets and variables -> Actions**:
   - `ANDROID_KEYSTORE_BASE64`
   - `ANDROID_KEYSTORE_PASSWORD`
   - `ANDROID_KEY_ALIAS`
   - `ANDROID_KEY_PASSWORD`
3. Every future workflow run automatically increments `versionCode` using `GITHUB_RUN_NUMBER` and signs with your permanent key.

## Building Locally

1. Install Rust Android targets and `cargo-ndk`:
   ```bash
   rustup target add aarch64-linux-android armv7-linux-androideabi x86_64-linux-android
   cargo install cargo-ndk
   ```
2. Compile the embedded Rust JNI libraries:
   ```bash
   ./android/scripts/build_android_jni.sh
   ```
3. Open `android/` in Android Studio or build an APK via Gradle:
   ```bash
   cd android && gradle assembleRelease
   ```
   Or download the ready-to-install `S3HiveApp-Android-APK` artifact built automatically by `.github/workflows/android-build.yml`.
