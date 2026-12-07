# S3-Hive Native iOS App (SwiftUI + Embedded Pure-Rust Core)

A native Apple HIG iPhone and iPad app (`iOS 17+`) combining **SwiftUI** on the front with the **embedded pure-Rust S3-Hive v3 engine** (`crates/s3-fly-ios` packaged as `S3HiveCore.xcframework`) underneath.

## What You Get on Your iPhone

- **Everyday Personal Drive (`My Drive`)**: Native `PhotosPicker` camera roll uploads, iOS Files importer, pull-to-refresh, swipe-to-delete, built-in preview sheet, and strict 3-lane isolation (`Shared Drive`, `Private Lockbox`, `This iPhone`).
- **Opportunistic Charging Mobile Peer (`Mobile Peer`)**: Reads real `UIDevice.batteryState` and registers an official iOS `BGProcessingTask` (`com.s3hive.app.overnight-peer-sync`, `requiresExternalPower = true`). Your iPhone contributes encrypted swarm capacity while plugged in overnight and flips cleanly to `Dormant` when unplugged so your Mac and NAS never waste upload bandwidth rebuilding its shards.
- **Face ID Private Vault & Shamir Recovery (`Lab & Safety`)**: Hardware-backed iOS Keychain + Face ID / Touch ID protection for your 16-word Zero-Knowledge recovery phrase and 2-of-3 Shamir `GF(2^8)` guardian shares.
- **Immutable WORM Snapshots, Availability Simulator & 224-Node Benchmark**: Interactive sliders + Home Fleet Mix simulator, 30-day WORM snapshot locking and restore, and on-device deterministic lab benchmarks.
- **Works Immediately in Two Modes**:
  1. **Embedded Pure-Rust Mode (Recommended)**: After running `./ios/scripts/build_ios_xcframework.sh` and linking `S3HiveCore.xcframework`, the full Rust storage organism runs natively inside the iPhone app.
  2. **Instant Companion LAN Mode (Zero Cross-Compile Setup)**: Open the Xcode project right away without building the XCFramework, point the `Sharing` tab at your Mac/NAS LAN address (`http://<your-mac-ip>:9000`), and browse/upload immediately.

---

## Option 1: Install Without Xcode on Your Mac (GitHub Actions Cloud Build + Sideloadly / AltStore)

Don't have 40 GB free for Xcode locally? GitHub's free macOS runners automatically compile the embedded pure-Rust `S3HiveCore.xcframework` and package **`S3HiveApp-unsigned.ipa`** for you:

1. Open your repository on GitHub -> click the **Actions** tab -> select **Build Native iOS App (IPA + Embedded Rust)**.
2. Click the latest completed run (or click **Run workflow** to trigger a fresh build).
3. Under **Artifacts**, download **`S3HiveApp-iOS-IPA`** and unzip `S3HiveApp-unsigned.ipa`.
4. Install onto your iPhone over USB with your free Apple ID:
   - **Sideloadly** (Mac/Windows, ~100 MB, zero Xcode needed): Plug in your iPhone, open Sideloadly, drag `S3HiveApp-unsigned.ipa` in, enter your Apple ID, and click **Start**.
   - **AltStore / SideStore**: AirDrop or send `S3HiveApp-unsigned.ipa` to your iPhone and open it in AltStore/SideStore to install & auto-refresh over Wi-Fi.
5. On your iPhone, enable **Developer Mode** under **Settings -> Privacy & Security -> Developer Mode**, and trust your Apple ID certificate once under **Settings -> General -> VPN & Device Management**.

---

## Export a Signed IPA for Registered Devices

Signed export uses an Apple Distribution identity and a matching Ad Hoc profile for `com.s3hive.app`. Add them as GitHub Actions secrets.

| Secret | Value |
|---|---|
| `IOS_CERTIFICATE_BASE64` | Base64 of the distribution certificate and private key exported as a `.p12` from Keychain Access |
| `IOS_CERTIFICATE_PASSWORD` | Password used to export the `.p12` |
| `IOS_PROVISIONING_PROFILE_BASE64` | Base64 of the Ad Hoc `.mobileprovision` with the devices registered for testing |

Run **Build Native iOS App (IPA + Embedded Rust XCFramework)** from **Actions** with **Export an Apple-signed IPA for registered devices** enabled. Download **S3HiveApp-iOS-Signed-IPA** and install `S3HiveApp.ipa` on a device included in the profile. The profile is embedded in the IPA, so use a private repository if its device list needs to stay private. [Apple distribution guide](https://developer.apple.com/documentation/xcode/distributing-apps-to-your-development-devices)

## Option 2: Build & Install Locally with Xcode

### 1. Make Sure Full Xcode Is Installed & Selected
Install **Xcode** from the Mac App Store, then point your developer tools to it:
```bash
sudo xcode-select -s /Applications/Xcode.app/Contents/Developer
xcodebuild -version
```

### 2. Build the Embedded Rust XCFramework (`S3HiveCore.xcframework`)
From the repository root, run:
```bash
./ios/scripts/build_ios_xcframework.sh
```
This installs `aarch64-apple-ios` and `aarch64-apple-ios-sim` via `rustup`, builds `crates/s3-fly-ios` in release mode, and writes `ios/Frameworks/S3HiveCore.xcframework`.

### 3. Open in Xcode & Install to Your iPhone
1. Open `ios/S3HiveApp/S3HiveApp.xcodeproj` in Xcode.
2. *(For full embedded Rust mode)* Drag `ios/Frameworks/S3HiveCore.xcframework` into the **S3HiveApp** target under **General -> Frameworks, Libraries, and Embedded Content** (set to **Do Not Embed**, since it is a static library).
3. Go to **Signing & Capabilities**:
   - Check **Automatically manage signing**.
   - Select your **Apple ID (Personal Team)** under **Team** (free Apple ID works for USB installs for 7 days; a paid Apple Developer account enables 1-year installs and TestFlight).
   - Change **Bundle Identifier** from `com.s3hive.app` to something unique (for example `com.yourname.s3hive`).
4. Plug your iPhone into your Mac via USB, trust the Mac on your iPhone, and enable **Developer Mode** on iPhone under **Settings -> Privacy & Security -> Developer Mode**.
5. Pick your iPhone from the top device selector in Xcode and press **Cmd + R**!

> On first launch with a free Apple ID, iOS asks you to trust your developer certificate once under **Settings -> General -> VPN & Device Management**.
