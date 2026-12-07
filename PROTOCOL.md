# S3-Hive Protocol Specification (v2)

This specification covers wire framing, cryptography and threat model, striped Reed-Solomon layout, encrypted S3 Cloud Witness, bidirectional folder sync, durability estimates, and S3-compatible client integration.

---

## 1. Architecture Overview

S3-Hive combines an **S3-compatible HTTP REST API** with a **BitTorrent-inspired P2P swarm (`iroh` QUIC + LAN HTTP)** and **device-aware Reed-Solomon `RS(k, m)` erasure coding** across personal computers, NAS servers, and optional encrypted S3 Cloud Witnesses.

| Layer | Implementation | Persistence / Wire Format |
|---|---|---|
| **Catalog & State** | Embedded ACID `redb` (`catalog.redb`) + HLC CRDT merge | Crash-safe transactional B-Tree, automatic legacy JSON migration |
| **Chunking & Erasure** | Fixed 4 MiB stripes (`DEFAULT_STRIPE_SIZE = 4 MiB`), `RS(k, m)` | Independent AES-256-GCM encrypted stripes; O(1) HTTP `206` range seeking |
| **P2P Transport** | `iroh` QUIC ALPN `s3-hive/p2p/2` + LAN HTTP `/_peer/*` | v2 binary `postcard` framing (`SH\x02\x00` + u32 BE length) + BLAKE3 MAC |
| **Cloud Witness** | `PeerBackend::S3Witness` (AWS S3 / Backblaze B2 / Cloudflare R2 / MinIO) | Genuine AWS SigV4 `PUT`/`GET`/`HEAD`, opaque encrypted `.shard` objects only |
| **Folder Sync** | `FolderSyncManager` (`folder_sync.json`) | 3-way BLAKE3 reconciliation, atomic `.tmp` rename, `.sync-conflict-*` copies |
| **Hardware Telemetry** | OS probe (`df -k`, `pmset`/`/sys/class/power_supply`, `boottime`/`/proc/uptime`, SMART wear) | Feeds Youth Migration & placement weights |

---

## 2. Cryptography & Threat Model

### 2.1 Key Derivation & Personal Vault
- **Recovery Phrase**: 16 words from a 256-word curated wordlist = **128 bits of cryptographic entropy** (legacy 8-word phrases remain accepted for backward recovery).
- **KDF**: **Argon2id** (`m = 16 MiB`, `t = 2`, `p = 1`) with domain-separated salts (`s3-hive-vault-v2:`, `s3-hive-group-v2:`) derives 256-bit keys resistant to offline GPU brute-force attacks.
- **Sealed Local Keystore**: Sensitive files on disk (`vault.json`, `witnesses.json`) are encrypted at rest using **AES-256-GCM** keyed by a host-bound machine secret (`machine_key.bin`, `0600` POSIX permissions) with envelope prefix `S3HIVE-SEALED-V2:`.

### 2.2 Object & Stripe Encryption (AEAD)
- Every stripe is encrypted **before** Reed-Solomon sharding using **AES-256-GCM** with a unique random 96-bit nonce and Associated Authenticated Data (AAD) binding:
  ```
  AAD = "s3-hive:v2:{bucket}/{key}#stripe={index}@epoch={key_epoch}"
  ```
- **Three Strict Privacy Lanes**:
  1. `common`: Encrypted with the Swarm Group's current epoch key (`key_epoch`), visible to authorized group members and revocable **Pollinator** guest passes (`X-S3Fly-Pass` / `?pass=pol-...`).
  2. `private_vault`: Zero-knowledge encrypted with the uploader's personal 128-bit Vault key **before** sharding; peers host opaque parity shards without ever decrypting filenames or payloads.
  3. `local_only`: Encrypted with the local node key and strictly confined to local storage (zero peer replication).

### 2.3 Group Membership Revocation & Forward Key Rotation
- Revoking a device (`POST /_fly/groups/{id}/revoke`) adds the device ID to `revoked_devices`, increments `key_epoch`, and derives a fresh 256-bit epoch key chained from the previous epoch key + fresh 256-bit OS CSPRNG entropy.
- New writes encrypt under the incremented `key_epoch` while remaining group members retain historical epoch keys in `epoch_keys` to read pre-revocation objects.

### 2.4 Mutual Peer Authentication & S3 SigV4
- **HTTP Peer Mesh (`/_peer/*`)**: Every request carries `X-Hive-Auth: v1:<unix_ts>:<blake3_keyed_mac>` covering `method`, `path`, `timestamp`, and `blake3(body)` with a ±120s replay window.
- **`iroh` QUIC P2P**: Authenticated via `iroh` mutual Ed25519 TLS plus `PeerAuthKey` MAC verification on every framed request.
- **S3 Client Auth**: Supports both standard **AWS SigV4 `Authorization: AWS4-HMAC-SHA256 ...`** headers (with `x-amz-content-sha256` payload digest verification or `UNSIGNED-PAYLOAD`) and **SigV4 Presigned Query URLs** (`X-Amz-Signature`). SigV4 authentication is enabled by default on the S3 API. Network-facing binds require explicit, non-default S3 credentials and a unique cluster secret.

### 2.5 Security Boundaries

Keep the HTTP listener on localhost or a trusted private network. The peer API uses separate authentication. Restrict the web and control interfaces to operators.

- **Protected**:
  - Confidentiality & integrity against malicious/compromised shard-holding peers or S3 Cloud Witness providers (AEAD + BLAKE3).
  - Silent disk bit-rot (verified on every read + continuous Macrophage scrubbing + RS reconstruction).
  - Unauthorized LAN/peer access to `/_peer/*` endpoints and Pollinator access to `private_vault` / `local_only` lanes.
- **Out of Scope**:
  - Compromised local OS / root malware on the unlocked owner device.
  - Metadata traffic-analysis resistance (S3-Hive is a family/team storage swarm, not an anonymity mixnet like Tor).

---

## 3. Binary P2P Wire Protocol (v2)

- **ALPN**: `s3-hive/p2p/2` (backward-compatible fallback to `s3-hive/p2p/1` JSON).
- **Frame Format**:
  ```
  +-------------------+------------------+--------------------------+
  | Magic (4 bytes)   | Length (u32 BE)  | Postcard Payload (N B)   |
  | 0x53 0x48 0x02 00 | max 64 MiB       | P2pRequest / P2pResponse |
  +-------------------+------------------+--------------------------+
  ```
- **Operations**: `Ping`, `PutShard { hash, data, heal }`, `GetShard { hash }`, `Gossip { msg }`, `TorrentHandshake`, `TorrentSync`, `TorrentPiece`.
- **Delta Gossip**: Peers exchange per-bucket BLAKE3 `CatalogDigest` vectors first and only transfer objects for buckets whose digest differs, merged deterministically via Hybrid Logical Clock (`HlcTimestamp`) LWW + tombstone CRDT rules.

---

## 4. Striped Reed-Solomon Layout & O(1) Range Reads

Objects larger than `stripe_size` (default `4 MiB`, configurable via `--stripe-size-kb`) are split into ordered `StripeManifest` segments:
- Each stripe `i` is independently encrypted and RS(`k, m`)-encoded into `k + m` content-addressed BLAKE3 shards distributed across distinct failure zones using device-aware placement weights.
- **O(1) HTTP `206 Partial Content`**: A `Range: bytes=start-end` request computes `first_stripe = start / stripe_size` and `last_stripe = end / stripe_size`, fetches and reconstructs **only** the overlapping stripes, and returns exact byte slice + `Content-Range` header: enabling instant seeking on multi-gigabyte 4K videos and audio streams without buffering the full object.
- **Orphan Shard GC**: `POST /_fly/gc?min_age=<secs>` (and the periodic background GC loop) cross-references disk shard hashes against all live + historical `redb` catalog manifests and removes unreferenced shards older than `min_age`.
- **LEDBAT Repair Pacer**: Background Macrophage heals and Youth Migrations pass through a token-bucket bandwidth cap (`--repair-budget-mbps`, default `16 MiB/s`) with automatic yield during foreground S3 latency spikes.

---

## 5. Encrypted S3 Cloud Witness (`PeerBackend::S3Witness`)

Any S3-compatible bucket (AWS S3, Backblaze B2, Cloudflare R2, Hetzner, MinIO, or another S3-Hive node) can be attached as a `CloudWitness` node:
- **Zero-Knowledge Guarantee**: The witness only ever receives encrypted `.shard` blobs at:
  ```
  PUT /{bucket}/[prefix/]shards/{hash[0..2]}/{hash}.shard
  ```
  signed with genuine `Authorization: AWS4-HMAC-SHA256`. It never receives catalog metadata, filenames, group keys, or enough shards alone to reconstruct an object.
- **24/7 Quorum**: Prevents read stalls when laptops sleep or travel, and adds an independent offsite failure domain (`distinct_failure_domains += 1`) that dramatically boosts effective durability.
- **CLI / API**:
  - CLI: `--s3-witness "b2-01|https://s3.us-west-004.backblazeb2.com|my-shards|KEY|SECRET|us-west-004|offsite-b2"`
  - REST: `POST /_fly/witnesses`, `GET /_fly/witnesses` (secret redacted), `POST /_fly/witnesses/{id}/remove`.

---

## 6. Bidirectional Local Folder Sync Protocol

`FolderSyncManager` reconciles any local directory with `(bucket, prefix, scope)` every 5 seconds (and on-demand via `POST /_fly/sync-folders/{id}/run`):
- Maintains a persistent 3-way BLAKE3 ledger (`folder_sync.json`) recording `{ local_blake3, remote_blake3_root, remote_version_id }`.
- **Decision Matrix**:
  - Local changed only → upload to S3-Hive (`PUT`)
  - Remote changed only → download & atomic rename (`.s3hive.tmp.*` → target path)
  - Clean local delete (remote unchanged) → delete from S3-Hive
  - Clean remote delete (local unchanged) → delete local file
  - Concurrent offline edit (both changed since last sync) → **zero data loss**: preserve local copy as `<stem>.sync-conflict-<node_id>.<ext>` and download remote version to canonical path.
- **Built-in Ignores**: `.DS_Store`, `._*`, `.git`, `Thumbs.db`, `*.tmp`, `*.part`, `*.swp`, `.s3hive.tmp.*`.

---

## 7. Device-Aware Telemetry & Realistic Durability Model

### 7.1 Live OS Hardware Telemetry
Every 30 seconds (and via `POST /_fly/nodes/telemetry`), each node probes:
- Disk capacity & free bytes (`df -k` on `data_dir`; usage `>= 90%` penalizes placement weight and triggers aging migration).
- Power state (`pmset -g batt` on macOS; `/sys/class/power_supply` on Linux).
- Continuous OS uptime (`sysctl -n kern.boottime` / `/proc/uptime`).
- NVMe/SSD SMART wear percentage (`POST /_fly/nodes/{id}/smart-wear`; wear `>= 75%` triggers proactive **Youth Migration** off the degrading drive).
- Rolling observed peer heartbeat ratio (`heartbeat_ok / heartbeat_total`) updating live `uptime_score`.
- **`ClientOnly` Role**: Battery-powered phones default to `StorageRole::ClientOnly` (`storage_eligible = false`), storing 0 shards while browsing/uploading cleanly.

### 7.2 Honest Effective Durability
`DurabilityReport` reports **both**:
1. `durability_nines`: Theoretical IID Markov MTTDL nines.
2. `effective_durability_nines`: Realistic correlated-failure durability computed from:
   - Storage-eligible nodes only (`storage_eligible_nodes`)
   - Distinct physical/cloud failure zones (`distinct_failure_domains`)
   - Exact **Poisson-Binomial** heterogeneous availability across the live device mix
   - Correlated outage penalties (shared home power/Wi-Fi collapse)
   - Explicit `quorum_warning` whenever correlated failure risk or sleeping laptops threaten quorum.

---

## 8. Drop-In Ecosystem Usage (`aws s3`, `rclone`, `restic`)

```bash
# 1. AWS CLI v2 (uses authentic AWS SigV4 Authorization headers)
export AWS_ACCESS_KEY_ID=s3flyadmin
export AWS_SECRET_ACCESS_KEY=s3flysecretkey
aws --endpoint-url http://127.0.0.1:9000 s3 ls
aws --endpoint-url http://127.0.0.1:9000 s3 cp ./photo.jpg s3://hive-media/photo.jpg

# 2. Restic encrypted snapshots directly into S3-Hive
restic -r s3:http://127.0.0.1:9000/dna-backups init
restic -r s3:http://127.0.0.1:9000/dna-backups backup ~/Documents

# 3. Rclone mount / sync
rclone lsd :s3,provider=Other,endpoint=http://127.0.0.1:9000,access_key_id=s3flyadmin,secret_access_key=s3flysecretkey:
```

---

## 9. S3-Hive v3 Adaptive Architecture & Hardening (`s3-hive/3.0`)

S3-Hive v3 upgrades the core storage engine, optimizer, security plane, and verification pipeline for heterogeneous personal hardware fleets (mixing always-on NAS anchors, sleeping laptops, opportunistic charging phones, and offsite Cloud Witnesses).

### 9.1 Availability-Aware Erasure Coding & Minimum-Cost Cloud Placement
- Separates **permanent data loss** (annual disk failure rate + repair MTTR) from **temporary read unavailability** (per-peer online probability `p_i`).
- Uses exact **Poisson-Binomial dynamic programming** (`evaluate_poisson_binomial_read_availability`) over heterogeneous peer uptime scores to drive shard placement (`select_availability_aware_nodes`) and profile selection (`plan_availability_aware_storage`).
- Minimizes monthly cloud witness spend by placing local Anchor and Mobile peers first and substituting the exact minimum number of cheapest Cloud Witness peers needed to satisfy `P(online >= k) >= A_target`.

### 9.2 Intelligent Hybrid Redundancy & Lifecycle Transitions
- Object-level classification (`classify_object`, `select_hybrid_strategy`) picks the right encoding per object:
  - `SmallHot` / `MutableActive`: `Replication(3x)` for sub-millisecond reads and fast overwrites, automatically compacting to `LRC(6,2,2)` once stabilized (`evaluate_lifecycle_transition`).
  - `LargeVideo` / `Standard`: `LRC(6,2,2)` (`1.67x` amplification, O(1) range seeking, 50% single-shard repair savings).
  - `ArchivedMedia`: `LRC(12,2,2)` (`1.33x` amplification).
  - `CriticalDocument` / `PrivateVault`: high-parity encoding with mandatory offsite Cloud Witness placement.
  - `Temporary`: minimal `Replication(2x)`.

### 9.3 Local Reconstruction Codes (`LRC(k, l, g)`) & Risk-Based Lazy Repair
- Implemented in `crates/s3-fly-core/src/lrc.rs` over `GF(2^8)`: splits `k` data shards into `l` disjoint local XOR parity groups plus `g` global Reed-Solomon parities.
- Single-shard local repair (`repair_single_shard_local`) reconstructs any missing data shard in `LRC(6,2,2)` by reading only **3 source shards** instead of 6 (cutting residential repair traffic by 50%).
- **TotalRecall-style Risk-Based Lazy Repair**: `heal_swarm` defers rebuilding shards assigned to temporarily `Dormant` peers inside the optimizer's grace window whenever surviving healthy shards maintain safe redundancy margin (`> k`).

### 9.4 Vault-Scoped FastCDC Deduplication & Compression-Before-Encryption
- **FastCDC** (`crates/s3-fly-core/src/dedup.rs`) uses a deterministic 256-entry Gear rolling hash with normalized chunking masks (`mask_s`, `mask_l`) so duplicate media across family devices deduplicates even after prefix edits.
- Chunk identifiers use keyed BLAKE3 (`BLAKE3_keyed(vault_dedup_key, plaintext_chunk)`) scoped strictly inside each authorized vault or lane, preventing cross-vault existence side-channel leaks.
- **Pre-encryption compression** (`compress_before_encrypt`, `flate2` zlib fast) shrinks compressible payloads (JSON, logs, text, code) before AES-256-GCM sealing while automatically skipping already-compressed media (`jpeg`, `heic`, `mp4`, `zip`, `zst`).

### 9.5 Dynamic Storage Roles (`StorageRole`)
- Peers support six dynamic roles: `Anchor`, `Mobile` (opportunistic encrypted shard storage on phones while charging or foreground-active), `Dormant` (retains shards safely without triggering rebuild storms), `CloudWitness`, `EdgeCache`, and `ClientOnly`.
- Transitioned dynamically via `POST /_fly/v3/nodes/{id}/role`.

### 9.6 Constrained Multi-Objective Cortex Optimizer
- Formulated in `crates/s3-fly-cortex/src/optimizer.rs`:
  - Minimizes `C_cloud + alpha * C_storage + beta * C_energy + gamma * C_network`
  - Strictly subject to deterministic hard safety constraints: `P(data loss) <= epsilon`, `P(successful read) >= A_target`, and `L_p99 <= L_target`.
- Deterministic safety bounds lock the feasible region so UCB1 exploration can never weaken durability or availability below user targets.

### 9.7 Security & Distributed Correctness Primitives
- **Immutable WORM Recovery Snapshots** (`SnapshotStore`): point-in-time catalog snapshots locked until `locked_until`, refusing deletion and pinning referenced shards against GC.
- **Shamir `(t, n)` Threshold Vault Recovery** (`shamir_split` / `shamir_reconstruct` over `GF(2^8)`): splits the 16-word Personal Vault phrase into guardian shares so losing a device cannot lock the vault.
- **Replay-Resistant Peer Requests** (`ReplayGuard`): ±60s timestamp window + single-use nonce cache + keyed BLAKE3 MAC over `(method, path, timestamp, nonce, body_hash)`.
- **Ed25519 Signed Storage Manifests** (`SignedManifest`): every `ObjectMetadata` manifest is signed by the writer's persistent Ed25519 key (`ed25519-dalek`).
- **Cryptographic Proof of Retrievability (PoR)** (`PorChallenge` / `PorResponse`): randomized byte-window sampling proves on-disk shard retention in 64 bytes of wire proof and feeds failures directly into Byzantine quarantine.
- **Per-Device Capability ACLs** (`DeviceCapability`): restricts compromised member devices to explicit buckets and verbs.
- **Causally Stable Garbage Collection** (`CausalGcTracker`): protects orphaned shards until all active/dormant peers within the dormancy grace window advance their synced HLC watermarks past the deletion timestamp.
- **Quorum Consensus Log** (`QuorumConsensusLog`): protects membership changes, key epoch rotations, and destructive operations with monotonic epoch-numbered `floor(N/2) + 1` Ed25519-signed Anchor votes.

### 9.8 Deterministic Distributed Systems Laboratory (`crates/s3-fly-sim`)
- FoundationDB-style seeded discrete-event simulator (`ChaCha8Rng` + virtual clock) modeling 100 phones, 100 laptops, 20 NAS anchors, and 4 Cloud Witnesses under deterministic network partitions, correlated power outages, permanent disk failures, malicious peers, and clock skew.
- Benchmarks identical workloads across MeshHold-style `3x` Replication, Static `RS(6,4)`, and S3-Hive v3 Adaptive.
- Run locally: `cargo run -p s3-fly-sim -- --seed 42`.

### 9.9 S3-Hive v3 Control API Endpoints
- `GET /_fly/v3/status`
- `POST /_fly/v3/simulate/erasure`
- `POST /_fly/v3/optimizer/targets`
- `GET /_fly/v3/snapshots` & `POST /_fly/v3/snapshots`
- `POST /_fly/v3/snapshots/{id}/restore`
- `POST /_fly/v3/nodes/{id}/role`
- `POST /_fly/v3/vault/threshold-split` & `POST /_fly/v3/vault/threshold-recover`
- `POST /_fly/v3/por/audit`
- `POST /_fly/v3/lab/run`

