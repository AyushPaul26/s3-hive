# 🐝 S3-Fly — Bio-Distributed 11-Nines S3 Organism in Pure Rust

> *What if nature designed Amazon S3?*

**S3-Fly** is a ground-up, 100% Rust rewrite of an Amazon S3–compatible distributed object store engineered like a living organism — complete with a **pure-Rust GPU-accelerated desktop app built with GPUI** (following Discord's *Project Phoenix* architecture: zero Electron, zero Chromium, zero JavaScript).

---

## Key Capabilities & SLAs

| Target | S3-Fly Engineering Mechanism | Achieved Baseline |
|---|---|---|
| **11 Nines Durability** (`99.999999999%`) | Reed-Solomon `RS(6, 4)` erasure coding over `GF(2^8)` across independent failure domains + per-shard **BLAKE3** cryptographic checksums + atomic `temp -> fsync -> rename` disk commits + **AES-256-GCM SSE-S3** | **~15.9 nines** annual survival (`RS(6,4)`, 2% AFR, 1h parallel repair; survives **4 simultaneous host losses or bit-rot faults**) |
| **4 Nines Availability** (`99.99%`) | Active-active stateless gateway + **SWIM Gossip** membership + **HRW (Rendezvous)** zone-diverse placement + any `k` of `k+m` quorum reads | **~7.5 nines** read availability even on ordinary 99% commodity hosts |
| **Ultra-Low Tail Latency** | Lock-free **L1 Adaptive Hot Cache** + **Hedged Speculative Quorum Reads** (fans out to `k + h` lowest-RTT pheromone-ranked hosts, reconstructs the microsecond the `k`-th valid shard arrives) | Sub-millisecond L1 hits; straggler-free p99 reads |
| **Self-Repairing Hive** | Continuous **Macrophage** background bit-rot scrubbing & dead-host shard regeneration + zero-config host joining (`--join <seed>`) | Autonomous wound healing & re-homing without manual intervention |
| **Viral Adaptation & Self-Defense** | **Viral Mitosis** (hot objects clone onto edge peers) + **Adaptive Immune System** (Byzantine shard quarantine via trust decay, T-Cell adaptive rate limiter, Ransomware mass-delete shield) | Rejects tampered peers & converts mass-delete attacks into versioned soft DeleteMarkers |
| **AI Self-Improvement Loop** | **Neuro-Endocrine AI Cortex** running an online **UCB1 Contextual Multi-Armed Bandit** + Evolutionary Genome Mutator with live fitness evaluation and automatic rollback | Continuously tunes hedged fanout, L1 cache sizing, mitosis threshold, scrub cadence, and `RS(k,m)` profile |
| **Pure-Rust GPU Desktop App** | Native Metal/GPU flexbox UI in **Rust + GPUI** (same stack as Zed & Discord *Project Phoenix*) embedding a live 10-host organism + S3 HTTP server | Interactive Bucket/Object Explorer, Live Hive Chaos Lab, AI Cortex Dashboard, Immune Monitor & API Console |

---

## Workspace Crates

```text
crates/
├── s3-fly-core/      # Reed-Solomon RS(k,m), BLAKE3 Merkle, AES-256-GCM SSE-S3, AWS SigV4, 11-9s Markov math, HRW placement
├── s3-fly-storage/   # Crash-safe fsync DiskShardStore, L1 HotCache, persistent S3 catalog (versioning, multipart, lifecycle, CRDT)
├── s3-fly-immune/    # Byzantine peer quarantine, trust decay, T-cell adaptive rate limiter, ransomware mass-delete shield
├── s3-fly-cortex/    # Online UCB1 multi-armed bandit + evolutionary DNA genome optimizer with fitness scoring & rollback
├── s3-fly-swarm/     # Distributed HiveOrganism: hedged quorum reads, Macrophage healing, viral mitosis, SWIM gossip & RPC
├── s3-fly-server/    # S3 REST XML API + /_fly/* Control API + /_peer/* Swarm RPC + `s3-fly-node` CLI binary
└── s3-fly-desktop/   # Discord-style pure-Rust GPU desktop app (GPUI 0.2.2) with embedded 10-host hive & live chaos controls
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the complete biological mapping, Markov durability formulas, and Discord *Project Phoenix* GPUI analysis.

---

## Quick Start

### 1. Launch the Pure-Rust GPU Desktop App (Includes Embedded 10-Host 11-Nines Hive + S3 API)

```bash
cargo run -p s3-fly-desktop
```

This boots:
- A native GPU-accelerated Discord-style dark desktop window (`Rust + GPUI`),
- A real 10-host (`az-alpha` .. `az-epsilon`) `RS(6,4)` on-disk hive organism,
- The full S3 REST XML API listening on `http://127.0.0.1:9000`.

Inside the Desktop App you can:
- Create buckets, upload encrypted erasure-coded objects, toggle Versioning / SSE-S3, generate **AWS SigV4 Presigned URLs**, and run **8x Hedged Read Bursts**;
- Open **HIVE** to **Hot-Add Hosts**, **Kill/Revive Hosts**, **Inject real on-disk Bit-Rot**, and click **Heal Swarm (Macrophages)** to watch Reed-Solomon regenerate shards live;
- Open **AI** to inspect the UCB1 bandit rewards, mutable genome DNA, fitness score, and trigger generations;
- Open **SEC** to simulate a **Ransomware Delete Storm** and watch the Immune System auto-enable Versioning & protect objects.

### 2. Run Headless Multi-Host Nodes ("Just Add Hosts to Network")

Start Node 1 (seed host):
```bash
cargo run -p s3-fly-server -- \
  --node-id bee-01 \
  --bind 127.0.0.1:9000 \
  --zone az-alpha \
  --data-dir ./.data-bee-01 \
  --virtual-peers 9
```

Hot-add a second networked host onto the live hive:
```bash
cargo run -p s3-fly-server -- \
  --node-id bee-02 \
  --bind 127.0.0.1:9001 \
  --zone az-beta \
  --data-dir ./.data-bee-02 \
  --virtual-peers 0 \
  --join http://127.0.0.1:9000
```

### 3. Use Standard S3 Tools (`curl` / `aws s3`) & Organism APIs

```bash
# Create a bucket & upload an object (encrypted with AES-256-GCM + RS(6,4) across 10 hosts)
curl -X PUT http://127.0.0.1:9000/my-bucket
curl -X PUT http://127.0.0.1:9000/my-bucket/hello.txt -d "11 nines bio-distributed S3!"

# Download full object or HTTP Range (206 Partial Content)
curl http://127.0.0.1:9000/my-bucket/hello.txt
curl -H "Range: bytes=0-7" http://127.0.0.1:9000/my-bucket/hello.txt

# Inspect live 11-nines durability, availability, latency & AI Cortex telemetry
curl http://127.0.0.1:9000/_fly/status | jq

# Generate a real AWS SigV4 presigned URL
curl "http://127.0.0.1:9000/_fly/presign?bucket=my-bucket&key=hello.txt&expires=300" | jq

# Chaos test: kill a host, inject disk bit-rot, and heal autonomously
curl -X POST http://127.0.0.1:9000/_fly/nodes/bee-host-01/kill
curl -X POST http://127.0.0.1:9000/_fly/chaos/corrupt
curl -X POST http://127.0.0.1:9000/_fly/heal | jq
curl -X POST http://127.0.0.1:9000/_fly/cortex/evolve | jq
```

---

## Supported S3 Features

- **Buckets**: `ListBuckets`, `CreateBucket`, `DeleteBucket`, `HeadBucket`, `ListObjectsV2` (prefix, delimiter/`CommonPrefixes`, pagination), `BucketVersioning` (`Enabled`/`Suspended`), `ListObjectVersions`, `BucketEncryption` (SSE-S3 AES-256-GCM), `BucketTagging`, `BucketPolicy` (JSON), `BucketLifecycle` (automated background reaper), `BucketCORS`, Batch `DeleteObjects`
- **Objects**: `PutObject` (custom `x-amz-meta-*`), `GetObject` (HTTP `Range` 206, `If-None-Match` 304, `If-Match` 412, `versionId`), `HeadObject`, `CopyObject`, `DeleteObject` (DeleteMarkers + Ransomware Shield), `ObjectTagging`
- **Multipart Uploads**: `CreateMultipartUpload`, `UploadPart`, `ListParts`, `ListMultipartUploads`, `CompleteMultipartUpload`, `AbortMultipartUpload`
- **Auth**: AWS Signature V4 (`AWS4-HMAC-SHA256`) + Presigned URL generation & verification

---

## Running Tests

```bash
cargo test --workspace
```
