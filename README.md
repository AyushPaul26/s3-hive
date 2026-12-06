<div align="center">

# S3-Hive: Bio-Distributed Object Storage in Pure Rust

**What if nature designed Amazon S3 across the Macs, NAS servers, phones, and offsite cloud buckets you already own?**

[![Rust](https://img.shields.io/badge/Rust-100%25_Pure_Rust-B83B28?style=flat-square&logo=rust)](Cargo.toml)
[![Protocol](https://img.shields.io/badge/Protocol-v2_Binary_QUIC_%2B_S3_XML-0071E3?style=flat-square)](PROTOCOL.md)
[![Book](https://img.shields.io/badge/Engineering_Book-208_Page_PDF-C87D1B?style=flat-square)](docs/book/S3-Hive-Bio-Distributed-Object-Storage.pdf)
[![Diagrams](https://img.shields.io/badge/Visuals-Excalidraw_v2_%2B_Animated_GIFs-1E7F43?style=flat-square)](docs/diagrams/)
[![UI](https://img.shields.io/badge/Desktop_%2B_Web-GPUI_Metal_%2B_Apple_HIG_PWA-6D3AC7?style=flat-square)](crates/s3-fly-desktop/)

<br/>

<img src="docs/book/assets/plate_hardware_swarm.jpg" alt="S3-Hive Distributed Real Hardware Mesh" width="880" />

*A leaderless, zero-knowledge, S3-compatible storage swarm connecting MacBooks, Mac Studios, Linux NAS towers, iPhones (`ClientOnly`), and encrypted Backblaze B2, Cloudflare R2, or AWS S3 Cloud Witnesses.*

</div>

---

## Why S3-Hive?

Saving personal or team files usually leaves you stuck between two frustrating choices. You can pay monthly rent to a cloud giant forever while they hold your metadata and index your files, or you can trust a single external USB drive and hope coffee, disk corruption, or ransomware never catches up with you.

**S3-Hive** gives you a third path. Inspired by how a honeybee colony stores food, repairs broken cells, and defends itself with **no central boss**, S3-Hive pools the everyday hardware you already own into a self-healing, zero-knowledge Amazon S3 compatible swarm. It comes with a **pure-Rust Apple Metal desktop app** (`GPUI`, zero Electron), a built-in **Apple HIG Daylight and Dark Web PWA**, **Dropbox-style local folder sync**, and drop-in support for `aws s3`, `restic`, and `rclone`.

| Capability | How S3-Hive Does It | What You Get |
|---|---|---|
| **Striped Reed-Solomon `RS(k,m)`** | Splits files into **4 MiB** stripes over `GF(2⁸)` (`RS(6,4)` default = `1.67×` disk overhead, survives any **4** simultaneous losses) with BLAKE3 Merkle roots | Instant O(1) HTTP `206` seeking on 4K videos without buffering the whole file, while beating `3×` mirroring in both cost and safety |
| **Honest Durability Math** | Reports both theoretical IID Markov nines and realistic correlated-failure `effective_durability_nines` using exact **Poisson-Binomial DP** | Clear warnings (`quorum_warning`) whenever sleeping laptops or single-house power risks threaten your files |
| **Zero-Knowledge 3-Lane Privacy** | Per-file `Common`, `PrivateVault` (**16-word 128-bit Argon2id** encrypted *before* sharding), and `LocalOnly` lanes, plus forward-secret `key_epoch` rotation | Peers and Cloud Witnesses hold scrambled shards without seeing filenames or keys. Guests never see Private or Local files |
| **Encrypted S3 Cloud Witness** | `PeerBackend::S3Witness` talks genuine **AWS SigV4** (`AWS4-HMAC-SHA256`) to Backblaze B2, Cloudflare R2, AWS S3, or MinIO | Keeps quorum alive when laptops close their lids and adds an offsite failure zone for pennies a month |
| **NAT-Traversing P2P (`iroh` QUIC v2)** | `iroh 1.6` mutual Ed25519 QUIC hole-punching, `SH\x02\x00` binary `postcard` frames (`ALPN: s3-hive/p2p/2`), LAN UDP multicast discovery, and `X-Hive-Auth` BLAKE3 MACs | Macs and NAS boxes sync smoothly across home routers and continents with less than `1.02×` framing overhead |
| **Hardware Empathy & Youth Migration** | Live OS probes (`df -k`, `pmset`/sysfs, `boottime`, NVMe SMART wear), weighted HRW (`-w / ln u`), and `ClientOnly` mode for phones | Automatically moves shards off aging (`≥ 4 yr`), worn (`≥ 75%` SMART), or nearly full (`≥ 90%`) drives onto newer Macs and NAS servers |
| **Adaptive Immune & AI Cortex** | BLAKE3 bit-rot quarantine, LEDBAT-paced Macrophage healing, Ransomware Mass-Delete Shield (`DeleteMarkers`), and an online **UCB1 Bandit** with automatic rollback | Blocks corrupt peers, turns mass-delete storms into recoverable versions, and tunes cache/hedging automatically |
| **3-Way Bidirectional Folder Sync** | `FolderSyncManager` 5-second loop with a 3-way BLAKE3 ledger (`folder_sync.json`), atomic `.tmp → fsync → rename` writes, and `.sync-conflict` copies | True Dropbox-style Finder and Linux folder mirroring with **zero lost edits** when two machines work offline |
| **Everyday, Standard & Pro UIs** | Unified **Apple HIG Daylight** plus toggleable Dark Studio across both the **Rust GPUI 60 FPS Metal Desktop** and the zero-CDN **Web PWA** | Clean and jargon-free for family members in *Everyday*, with a full 3D Hive, AI Cortex, Immune lab, and S3 console in *Pro* |

---

## Animated Architecture in Motion

> Every diagram in S3-Hive draws **real physical hardware** (MacBook Pro, Mac Studio, 4-Bay Linux NAS, iPhone, and Encrypted Cloud Witness) instead of plain boxes.

<table>
  <tr>
    <td width="50%" align="center">
      <b>1. Striped RS(6,4) Scatter &amp; Macrophage Self-Healing</b><br/><br/>
      <img src="docs/diagrams/animated/anim-reed-solomon-healing.gif" alt="Reed-Solomon Self-Healing Animation" width="100%" />
    </td>
    <td width="50%" align="center">
      <b>2. Hedged Speculative Quorum Read (Straggler Cancellation)</b><br/><br/>
      <img src="docs/diagrams/animated/anim-hedged-quorum-read.gif" alt="Hedged Quorum Read Animation" width="100%" />
    </td>
  </tr>
  <tr>
    <td width="50%" align="center">
      <b>3. Three Privacy Lanes: Member vs. Pollinator Guest Isolation</b><br/><br/>
      <img src="docs/diagrams/animated/anim-three-lanes-privacy.gif" alt="Three Privacy Lanes Animation" width="100%" />
    </td>
    <td width="50%" align="center">
      <b>4. 3-Way BLAKE3 Bidirectional Folder Sync &amp; Conflict Safety</b><br/><br/>
      <img src="docs/diagrams/animated/anim-folder-sync.gif" alt="Bidirectional Folder Sync Animation" width="100%" />
    </td>
  </tr>
</table>

---

## Read the Book (Conversational O'Reilly-Style PDF)

<table>
  <tr>
    <td width="270" align="center" valign="top">
      <a href="docs/book/S3-Hive-Bio-Distributed-Object-Storage.pdf">
        <img src="docs/book/assets/cover_honeybee.jpg" alt="Designing Bio-Distributed Object Storage Cover" width="230" />
      </a>
      <br/><br/>
      <a href="docs/book/S3-Hive-Bio-Distributed-Object-Storage.pdf">
        <b>Download Full 208-Page PDF (10.2 MB)</b>
      </a>
      <br/>
      <sub><i>US Trade Edition · 208 Pages · 14 Chapters + 4 Appendices · 19 Figures · Clickable Bookmarks</i></sub>
    </td>
    <td valign="top">
      <h3><i>Designing Bio-Distributed Object Storage: Inside S3-Hive</i></h3>
      <p>A readable, story-driven engineering book written so both curious beginners and seasoned Rust developers can enjoy it cover to cover. Every topic opens with a plain-English mental model and everyday analogy before walking straight into the real Rust structs, equations, wire diagrams, and quantitative charts from all 7 crates.</p>
      <ul>
        <li><b>Part I: Foundations (Ch. 1 to 4).</b> Leaderless beehive design, Galois Field <code>GF(2⁸)</code> and 4 MiB striped Reed-Solomon with O(1) video seeking, honest correlated-failure Markov and Poisson-Binomial math, crash-safe <code>fsync</code> disks, ACID <code>redb</code>, HLC CRDTs, and safe Orphan GC.</li>
        <li><b>Part II: Cryptography &amp; Swarms (Ch. 5 to 8).</b> Three strict privacy lanes, 16-word Argon2id vaults, sealed <code>0600</code> keystores, BitTorrent-style <code>MetadataTorrent</code> and Pollinator guest passes, forward-secret key epoch rotation, <code>iroh</code> QUIC v2 binary framing, and zero-knowledge S3 Cloud Witnesses.</li>
        <li><b>Part III: Biological Intelligence (Ch. 9 to 12).</b> Weighted Rendezvous placement (<code>-w / ln u</code>), hedged speculative quorum reads, viral mitosis, live OS hardware probing and Youth Migration, Byzantine quarantine, LEDBAT Macrophages, the Ransomware Shield, and online UCB1 bandit tuning.</li>
        <li><b>Part IV &amp; Appendices (Ch. 13 to 14, App. A to D).</b> 3-way BLAKE3 local folder sync, full S3 REST XML gateway, pure-Rust 60 FPS GPUI Apple Metal architecture, complete API reference, 5-node Docker chaos playbook, threat model, and a 44-term plain-English glossary.</li>
      </ul>
    </td>
  </tr>
</table>

---

## Editable Excalidraw & Vector Architecture Diagrams

All **8 system architecture diagrams** come both as crisp, infinitely scalable SVGs and as **editable `.excalidraw` v2 source files** you can open and customize directly in [excalidraw.com](https://excalidraw.com) or VS Code.

### System Overview: Real Multi-Zone Hardware Mesh
<img src="docs/diagrams/01-system-architecture.svg" alt="S3-Hive System Architecture" width="100%" />

<details>
<summary><b>Browse all 8 Realistic-Hardware Architecture Diagrams (SVG + Editable Excalidraw Sources)</b></summary>

| # | Architecture View | Editable Source |
|---|---|---|
| 1 | **Bio-Distributed Hardware Mesh** (Clients, S3 Engine, Multi-Zone Devices & Cloud Witness) | [`01-system-architecture.excalidraw`](docs/diagrams/01-system-architecture.excalidraw) · [`SVG`](docs/diagrams/01-system-architecture.svg) |
| 2 | **4 MiB Striped Reed-Solomon `RS(6,4)` & O(1) HTTP 206 Seeking** | [`02-striped-reed-solomon.excalidraw`](docs/diagrams/02-striped-reed-solomon.excalidraw) · [`SVG`](docs/diagrams/02-striped-reed-solomon.svg) |
| 3 | **Three Strict Privacy Lanes** (`Common` vs. `PrivateVault` vs. `LocalOnly`) | [`03-three-privacy-lanes.excalidraw`](docs/diagrams/03-three-privacy-lanes.excalidraw) · [`SVG`](docs/diagrams/03-three-privacy-lanes.svg) |
| 4 | **Cryptographic Key Hierarchy, Argon2id & Sealed `0600` Keystore** | [`04-crypto-key-hierarchy.excalidraw`](docs/diagrams/04-crypto-key-hierarchy.excalidraw) · [`SVG`](docs/diagrams/04-crypto-key-hierarchy.svg) |
| 5 | **Pheromone Routing, Hedged Quorum Reads & UCB1 AI Cortex** | [`05-hedged-reads-and-cortex.excalidraw`](docs/diagrams/05-hedged-reads-and-cortex.excalidraw) · [`SVG`](docs/diagrams/05-hedged-reads-and-cortex.svg) |
| 6 | **Adaptive Immune Defense, Bit-Rot Quarantine & LEDBAT Healing** | [`06-immune-and-healing.excalidraw`](docs/diagrams/06-immune-and-healing.excalidraw) · [`SVG`](docs/diagrams/06-immune-and-healing.svg) |
| 7 | **Live OS Hardware Telemetry, Youth Migration & Cloud Witness Quorum** | [`07-cloud-witness-and-youth-migration.excalidraw`](docs/diagrams/07-cloud-witness-and-youth-migration.excalidraw) · [`SVG`](docs/diagrams/07-cloud-witness-and-youth-migration.svg) |
| 8 | **Bidirectional 3-Way BLAKE3 Folder Sync & `iroh` QUIC v2 Wire Framing** | [`08-bidirectional-folder-sync-and-p2p.excalidraw`](docs/diagrams/08-bidirectional-folder-sync-and-p2p.excalidraw) · [`SVG`](docs/diagrams/08-bidirectional-folder-sync-and-p2p.svg) |

<br/>

<img src="docs/diagrams/02-striped-reed-solomon.svg" alt="Striped Reed-Solomon" width="100%" />
<br/>
<img src="docs/diagrams/03-three-privacy-lanes.svg" alt="Three Privacy Lanes" width="100%" />
<br/>
<img src="docs/diagrams/05-hedged-reads-and-cortex.svg" alt="Hedged Reads and AI Cortex" width="100%" />
<br/>
<img src="docs/diagrams/08-bidirectional-folder-sync-and-p2p.svg" alt="Folder Sync and iroh QUIC" width="100%" />

</details>

---

## Quick Start

### 1. Native Pure-Rust Apple Metal Desktop App (Everyday, Standard & Pro)

```bash
cargo run -p s3-fly-desktop
```

This launches a native GPU-accelerated macOS window (`Rust + GPUI 0.2.2`, zero Electron) with a live 10-host `RS(6,4)` hive, an `iroh` QUIC P2P endpoint, the full S3 REST XML API on `http://127.0.0.1:9000`, and a matching Web PWA at `http://127.0.0.1:9000/ui`. You can switch anytime between **Everyday** (a calm personal drive with zero jargon), **Standard** (family cloud plus live 3D Hive), and **Pro** (AI Cortex, Immune chaos controls, and S3 API tools).

### 2. Live 5-Node Multi-Zone Docker Cluster + 22-Check E2E Chaos Suite

Start 5 real networked containers across `az-1` through `az-5` (`RS(3,2)`, mixing Mac Studio, MacBook M4, Linux NAS, Cloud Witness, and Aging 6.5-year PC hardware profiles):

```bash
docker compose up -d --build
# Open the Web UI in your browser:
open http://127.0.0.1:9101/ui

# Run the live 22-check E2E verification and chaos suite
# (cross-container RS scatter, SigV4 auth, live node kill, disk bit-rot healing,
#  S3 Cloud Witness offload, 3-way folder sync .sync-conflict, orphan shard GC):
python3 scripts/docker_e2e_test.py
```

### 3. Drop-In AWS CLI v2, Restic & Rclone Integration

```bash
export AWS_ACCESS_KEY_ID=s3flyadmin
export AWS_SECRET_ACCESS_KEY=s3flysecretkey

# AWS CLI v2 (authentic AWS4-HMAC-SHA256 SigV4 signing)
aws --endpoint-url http://127.0.0.1:9101 s3 ls
aws --endpoint-url http://127.0.0.1:9101 s3 cp ./movie.mp4 s3://family-cloud/movie.mp4

# Restic encrypted snapshots directly into S3-Hive
restic -r s3:http://127.0.0.1:9101/dna-backups init
restic -r s3:http://127.0.0.1:9101/dna-backups backup ~/Documents

# Rclone mount or sync
rclone lsd :s3,provider=Other,endpoint=http://127.0.0.1:9101,access_key_id=s3flyadmin,secret_access_key=s3flysecretkey:
```

### 4. Attach an Encrypted S3 Cloud Witness & Local Folder Sync

```bash
# Start a headless node with an offsite Backblaze B2 or Cloudflare R2 witness and live Finder sync
cargo run -p s3-fly-server -- \
  --node-id mac-studio-01 \
  --bind 0.0.0.0:9000 \
  --zone home-studio \
  --data-dir ./.s3hive-data \
  --require-s3-auth \
  --s3-witness "b2-offsite|https://s3.us-west-004.backblazeb2.com|my-opaque-shards|KEY|SECRET|us-west-004|offsite-b2" \
  --sync-folder "$HOME/Documents/FamilySync:family-cloud:common"
```

---

## Workspace Architecture (7 Pure-Rust Crates)

```text
crates/
├── s3-fly-core/      # GF(2^8) Reed-Solomon, AES-256-GCM, Argon2id 16-word Vault, Sealed 0600 Keystore,
│                     # AWS SigV4 (client + server + presign), Markov & Poisson-Binomial durability,
│                     # Weighted HRW placement, live OS hardware telemetry, MetadataTorrent, KeyEpoch
├── s3-fly-storage/   # Crash-safe atomic DiskShardStore (65,536-bucket fanout + Orphan GC),
│                     # embedded ACID redb catalog + HLC CRDT merge + Merkle delta digests, L1 HotCache
├── s3-fly-immune/    # Byzantine peer trust decay & quarantine, T-Cell adaptive token-bucket limiter,
│                     # 10s sliding-window Ransomware Mass-Delete Shield (auto-versioning DeleteMarkers)
├── s3-fly-cortex/    # Online contextual UCB1 multi-armed bandit + evolutionary OrganismGenome with
│                     # multi-objective fitness scoring and automatic SLA rollback protection
├── s3-fly-swarm/     # HiveOrganism: 4 MiB striped RS scatter, hedged quorum reads, LEDBAT Macrophage
│                     # healing, Youth Migration, Viral Mitosis, iroh QUIC v2 binary P2P, LPD multicast,
│                     # PeerBackend::S3Witness, and 3-way BLAKE3 FolderSyncManager
├── s3-fly-server/    # Axum 0.8 S3 REST XML API + /_fly/* Control API + /_peer/* Authenticated Mesh RPC,
│                     # Argon2id LAN passcode + Pollinator Pass auth, embedded Everyday/Standard/Pro Web PWA
└── s3-fly-desktop/   # Pure-Rust GPU-accelerated macOS desktop app (GPUI 0.2.2 on Apple Metal),
                      # non-blocking Tokio<->GPUI bridge, 60fps isometric 3D honeycomb canvas
```

---

## Specifications, Book & Tests

- **Wire & Security Spec**: [`PROTOCOL.md`](PROTOCOL.md) (framing, cryptography, threat boundaries, S3 Witness, and 3-way folder sync contracts).
- **Full Engineering Book**: [`docs/book/S3-Hive-Bio-Distributed-Object-Storage.pdf`](docs/book/S3-Hive-Bio-Distributed-Object-Storage.pdf) (208-page illustrated guide with plain-English analogies, math, diagrams, charts, and Rust code).
- **Visual Assets**: [`docs/diagrams/`](docs/diagrams/) (8 editable `.excalidraw` scenes, 8 vector `.svg` files, and 4 animated `.gif` visuals).
- **Test Suites**:
  ```bash
  cargo test --workspace            # Core math, crypto, storage, immune, cortex & HTTP S3 integration tests
  python3 scripts/docker_e2e_test.py # Live 5-container multi-zone chaos & feature verification
  ```
