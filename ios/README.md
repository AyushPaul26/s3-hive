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

## Step-by-Step: Install on Your iPhone with Xcode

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
