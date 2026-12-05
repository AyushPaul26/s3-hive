"""
Part I: Foundations of a Living Storage Organism
Chapters 1–4 of "Designing Bio-Distributed Object Storage: Inside S3-Hive"
"""

from book_schema import (
    analogy,
    bullets,
    clever,
    code,
    eq,
    fig,
    h2,
    h3,
    note,
    p,
    table,
    warning,
)


def _chapter_1() -> dict:
    return {
        "part": 1,
        "part_title": "Foundations of a Living Storage Organism",
        "part_subtitle": (
            "From leaderless biology and finite-field algebra to honest "
            "eleven-nines durability and crash-safe persistence."
        ),
        "part_plate": "assets/plate_hardware_swarm.jpg",
        "number": 1,
        "title": "Why a Beehive Has No Boss",
        "epigraph": (
            "A distributed system is one in which the failure of a computer "
            "you didn't even know existed can render your own computer unusable.",
            "Leslie Lamport, 1987",
        ),
        "summary": (
            "Personal data today is trapped between perpetual cloud rent and "
            "fragile single drives. This chapter introduces S3-Hive's leaderless, "
            "bio-distributed architecture—explaining why honeybee colonies survive "
            "damage without a central boss, how S3-Hive maps biological defense "
            "mechanisms onto seven Rust crates, and what happens millisecond by "
            "millisecond during a PutObject and GetObject request."
        ),
        "blocks": [
            h2("The Cloud Rent Trap and the Fragile USB Drive"),
            p(
                "Every engineer, photographer, and small team eventually runs "
                "headfirst into an uncomfortable storage dilemma. On one side sits "
                "hyperscale cloud object storage—Amazon S3, Cloudflare R2, Google "
                "Cloud Storage, or consumer suites like iCloud and Google One. These "
                "services deliver genuine engineering miracles: your files survive "
                "dead drives, rack fires, and regional storms behind a clean HTTP "
                "API. Yet the price of admission is perpetual rent, opaque egress "
                "metering, unilateral account-suspension risk, and trusting a third "
                "party's datacenter with decades of private photos, source trees, "
                "and financial records. Stop paying the monthly invoice, and your "
                "digital memory evaporates."
            ),
            p(
                "On the other side sits the sleek 4 TB NVMe USB drive perched beside "
                "your laptop. You buy it once, pay zero rent, enjoy sub-millisecond "
                "local throughput, and retain complete physical sovereignty over "
                "every byte. Unfortunately, that drive is also a single point of "
                "catastrophic failure. One knocked-over coffee mug, one silent NAND "
                "controller seizure, one unnoticed bit-flip after three winters in a "
                "drawer, or one apartment burglary turns an irreplaceable archive "
                "into silence. Buying a second USB drive and promising yourself to "
                "run `rsync` every Sunday evening is not an architecture; it is a "
                "chore that quietly decays until the afternoon you actually need it."
            ),
            p(
                "Wait—look around the room and the homes of the people you already "
                "trust. Between your Mac Studio, your partner's MacBook Pro, a quiet "
                "Linux NAS tucked in a closet, a parent's desktop across town, and "
                "perhaps a $4-per-month encrypted bucket on Backblaze B2 or Hetzner, "
                "you already own terabytes of idle, high-speed solid-state storage "
                "spread across multiple physical failure domains. Why can't those "
                "everyday machines pool their spare capacity into a private, "
                "S3-compatible storage fabric that matches cloud durability without "
                "surrendering ownership?"
            ),
            p(
                "Classical distributed storage systems—HDFS, Ceph, GlusterFS, and "
                "traditional enterprise object stores—struggled on personal hardware "
                "for three deeply structural reasons. First, they assumed homogeneous, "
                "always-on rack servers bolted to redundant power feeds and static "
                "LAN subnets, whereas real personal fleets mix 24/7 desktops with "
                "laptops that sleep in backpacks and phones suspended by iOS after "
                "thirty seconds. Second, they relied on a central metadata boss "
                "(a NameNode, monitor quorum, or Raft leader) that stalls writes "
                "the moment the designated leader goes offline or splits across a "
                "home NAT boundary. Third, they treated security as a flat perimeter "
                "rather than allowing friends and family to share storage hardware "
                "while keeping personal vaults cryptographically unreadable to one "
                "another."
            ),
            h2("The Myth of the Queen Boss"),
            p(
                "When software engineers reach for a biological metaphor for "
                "distributed systems, they often picture a beehive as a strict "
                "corporate hierarchy: a regal Queen issuing commands from the center "
                "of the comb while obedient worker bees execute her schedule. "
                "Entomologists have known for decades that this mental model is "
                "completely backwards. In *Apis mellifera*, the queen is a "
                "reproductive specialist, not a CEO, scheduler, or Raft leader. She "
                "never dispatches foragers to clover fields, never assigns nurses to "
                "brood cells, never allocates wax storage chambers, and never "
                "mediates consensus when the colony chooses a new nesting cavity."
            ),
            p(
                "A beehive stays alive for years across harsh winters, predatory "
                "raids, and crushed combs precisely because **no single bee holds a "
                "monopoly on coordination**. Every worker follows simple, local "
                "feedback rules—depositing pheromone gradients along productive "
                "trails, inspecting damaged wax cells and rebuilding them on sight, "
                "quarantining diseased brood, and advertising discoveries through "
                "local peer-to-peer waggle dances. Remove ten percent of the bees "
                "at random and the colony does not pause for a leader election; it "
                "rebalances load within minutes and repairs the damaged comb "
                "automatically."
            ),
            analogy(
                "Stigmergy: Coordination Through Shared State, Not Central Command",
                "Biologists call this coordination pattern *stigmergy*—indirect "
                "communication mediated by modifications left in the shared "
                "environment rather than top-down orders from a boss.\n\n"
                "In S3-Hive, every participating machine is an autonomous peer "
                "running the exact same Rust binary (`HiveOrganism`). There is no "
                "dedicated master server to provision, patch, or failover. When a "
                "peer heals a rotted shard, migrates data off an aging SSD, or "
                "detects a slow link, it updates local state—pheromone latency "
                "scores, trust scores, and Hybrid Logical Clock (HLC) catalog "
                "records—and gossips compact Merkle deltas to its neighbors. Order "
                "emerges from mathematics and local feedback loops rather than a "
                "fragile throne.",
            ),
            p(
                "Even S3-Hive's internal role enum makes this leaderless philosophy "
                "explicit. Inside `crates/s3-fly-core/src/types.rs`, the variant "
                "`HiveRole::QueenOwner` is deliberately documented as a *local* "
                "device perspective—meaning \"the human currently sitting at this "
                "machine\"—rather than a global cluster monarch. Every trusted "
                "member's device sees itself locally as `Colony Bee (This Device)` "
                "and its peers as `Colony Bee (Peer Member)`, while invited visitors "
                "receive revocable `Pollinator` passes scoped strictly to shared "
                "`Common` spaces."
            ),
            code(
                "rust",
                "Listing 1-1: Leaderless colony identity roles and three-lane visibility enforcement (crates/s3-fly-core/src/types.rs)",
                r"""/// Identity role inside an S3-Hive peer-to-peer colony (no central hive owner).
/// - `QueenOwner`: local member device sitting at this machine (full access to Common,
///   own Private Vault, and Local files).
/// - `ColonyBee`: trusted peer member device in the same Swarm Group (sees Common + own Private).
/// - `Pollinator`: invited guest visitor holding a revocable Pollinator Pass (Common spaces ONLY;
///   Private Vault and Local files are strictly invisible and inaccessible).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "snake_case")]
pub enum HiveRole {
    #[default]
    QueenOwner,
    ColonyBee,
    Pollinator,
}

impl ViewerContext {
    pub fn can_view_object(&self, obj: &ObjectMetadata) -> bool {
        match obj.storage_scope {
            StorageVisibility::Common => {
                if self.role.is_pollinator() {
                    self.allowed_buckets.is_empty()
                        || self.allowed_buckets.iter().any(|b| b == &obj.bucket)
                } else {
                    true
                }
            }
            StorageVisibility::PrivateVault => {
                if self.role.is_pollinator() {
                    return false;
                }
                match (&self.vault_owner_id, &obj.vault_owner_id) {
                    (Some(viewer_vid), Some(obj_vid)) => viewer_vid == obj_vid,
                    (_, None) => !obj.uploaded_by_id.is_empty() && obj.uploaded_by_id == self.bee_id,
                    _ => false,
                }
            }
            StorageVisibility::LocalOnly => matches!(self.role, HiveRole::QueenOwner),
        }
    }
}""",
            ),
            warning(
                "Why Central Metadata Leaders Break on Home and Edge Hardware",
                "Consensus protocols like Raft and Paxos are magnificent inside a "
                "wired datacenter where three or five dedicated servers maintain "
                "99.99% uptime and sub-millisecond links. Deploy a 3-node Raft "
                "metadata cluster across a Mac Studio, a MacBook Pro, and a "
                "friend's Linux box over residential broadband, however, and you "
                "inherit a miserable operational trap: the moment two nodes sleep "
                "or a home router reboots, the entire filesystem freezes—refusing "
                "even local writes to your own SSD!\n\n"
                "S3-Hive deliberately chooses an AP-leaning, causally ordered CRDT "
                "catalog (Hybrid Logical Clocks + Merkle delta gossip over `redb`) "
                "paired with immutable, content-addressed BLAKE3 shards. Every "
                "healthy peer can accept local mutations, verify shard integrity "
                "cryptographically without asking a boss, and converge cleanly "
                "when disconnected peers wake up.",
            ),
            h2("From Biology to Rust: Anatomy of a Seven-Crate Organism"),
            p(
                "Translating biological resilience into production systems software "
                "requires ruthless engineering discipline. Metaphors do not protect "
                "bytes; finite fields, authenticated encryption, atomic filesystem "
                "renames, and bounded memory pools do. Figure 1-1 illustrates the "
                "complete physical and logical topology of an S3-Hive mesh—from "
                "standard S3 clients (`aws s3`, `restic`, `rclone`, browsers) and "
                "the native 60fps Metal GPUI desktop application down through the "
                "local organism engine and out across a heterogeneous multi-zone "
                "colony of personal Macs, Linux NAS boxes, and offsite encrypted "
                "Cloud Witnesses."
            ),
            fig(
                "../diagrams/01-system-architecture.svg",
                "Figure 1-1: The S3-Hive bio-distributed hardware mesh showing real multi-zone devices, stateless S3 gateway, and RS(6,4) shard scatter.",
                "wide",
            ),
            p(
                "Notice in Figure 1-1 how S3-Hive refuses to treat every device as "
                "an identical rack server. The Mac Studio in Zone A carries a 100% "
                "baseline hardware weight (`DeviceClass::MacDesktop`) on continuous "
                "AC power; the Home Linux NAS in Zone B carries 96% weight across "
                "NVMe drives; the fresh MacBook Pro M4 in Zone C acts as a high-"
                "trust `Youth Target` even though its lid closes at night; the "
                "offsite Cloud Witness stores strictly opaque `.shard` blobs over "
                "standard AWS SigV4 without ever seeing plaintext keys or metadata; "
                "and the iPhone PWA participates as `ClientOnly` (`storage_eligible "
                "= false`), browsing and uploading seamlessly while holding zero "
                "durability-critical erasure shards."
            ),
            clever(
                "Why Phones Are Explicitly Excluded From Holding Erasure Shards",
                "Mobile operating systems aggressively freeze background sockets "
                "and daemons roughly 30 seconds after the user locks the screen. "
                "If a distributed store assigns Reed-Solomon shards to an iPhone "
                "or Android handset, the swarm suffers constant false-dead alarms, "
                "wasted repair storms, and failed read quorums every time someone "
                "slips their phone into a pocket.\n\n"
                "In `crates/s3-fly-core/src/device.rs`, `DeviceClass::Phone` "
                "therefore sets `default_storage_eligible() -> false` and "
                "`uptime_score = 0.35`. Both `select_placement_nodes` and "
                "`compute_realistic_durability_report` filter strictly on "
                "`NodeInfo::is_storage_eligible()`, guaranteeing that mobile "
                "devices act as first-class clients without poisoning cluster "
                "durability math.",
            ),
            p(
                "Every biological subsystem in S3-Hive maps one-to-one onto a "
                "concrete, testable distributed systems algorithm. Table 1-1 "
                "summarizes this complete translation layer so you can navigate "
                "the rest of the book without ever wondering where an analogy ends "
                "and the code begins."
            ),
            table(
                "Table 1-1: Biological-to-Distributed-Systems Architecture Mapping in S3-Hive",
                [
                    "Biological Concept",
                    "Distributed Systems Mechanism",
                    "Algorithm / Primitive",
                    "Primary Rust Crate",
                ],
                [
                    [
                        "Hexagonal Honeycomb Cells",
                        "Content-addressed, crash-safe erasure shards",
                        "4 MiB striped RS(6,4) over GF(2⁸) + BLAKE3 hex fanout + atomic rename",
                        "`s3-fly-core`, `s3-fly-storage`",
                    ],
                    [
                        "Ant / Bee Pheromone Trails",
                        "Adaptive low-latency peer routing & placement",
                        "EWMA RTT tracking + weighted HRW Rendezvous hashing with zone anti-affinity",
                        "`s3-fly-core`, `s3-fly-swarm`",
                    ],
                    [
                        "Macrophage Scavengers",
                        "Autonomous background bit-rot scrubbing & repair",
                        "Continuous BLAKE3 verification + RS `heal_shards` + LEDBAT pacing",
                        "`s3-fly-swarm`, `s3-fly-core`",
                    ],
                    [
                        "Adaptive Immune T-Cells & Antibodies",
                        "Byzantine quarantine, flood control & ransomware defense",
                        "Per-peer trust decay (`-0.35`/strike, quarantine `< 0.25`), token bucket, 10s delete-burst shield",
                        "`s3-fly-immune`",
                    ],
                    [
                        "Neuro-Endocrine Cortex",
                        "Closed-loop autonomous hyperparameter tuning",
                        "Contextual UCB1 multi-armed bandit + composite fitness + automatic SLA rollback",
                        "`s3-fly-cortex`",
                    ],
                    [
                        "Viral Mitosis",
                        "Dynamic hot-key edge replication",
                        "Access-counter threshold triggers extra shard cloning onto fastest low-RTT peers",
                        "`s3-fly-swarm`, `s3-fly-storage`",
                    ],
                    [
                        "Colony Waggle Dance & Swarming",
                        "Leaderless membership, NAT traversal & delta sync",
                        "SWIM gossip + Merkle `CatalogDigest` + `iroh` 1.6 QUIC/DERP + LAN UDP beacons + BitTorrent rarest-first",
                        "`s3-fly-swarm`, `s3-fly-core`",
                    ],
                    [
                        "Youth Migration",
                        "Predictive hardware wear-out evacuation",
                        "Bathtub-curve `age_factor()` + live NVMe SMART wear (`>= 75%`) proactive shard drain",
                        "`s3-fly-core`, `s3-fly-swarm`",
                    ],
                ],
            ),
            p(
                "To keep compilation fast, unit tests deterministic, and security "
                "boundaries auditable, S3-Hive is organized as a Cargo workspace of "
                "seven strictly layered Rust crates (Rust 2021 edition, resolver "
                "v2). Pure mathematical and cryptographic algorithms live at the "
                "bottom with zero networking or filesystem side effects; I/O, "
                "networking, HTTP XML translation, and GPU rendering stack cleanly "
                "above them. Table 1-2 maps all seven crates in dependency order."
            ),
            table(
                "Table 1-2: The Seven Workspace Crates of S3-Hive",
                ["Crate", "Architectural Layer", "Key Types & Modules", "Core Responsibility"],
                [
                    [
                        "`s3-fly-core`",
                        "Pure Math, Crypto & Types",
                        "`erasure.rs`, `durability.rs`, `crypto.rs`, `placement.rs`, `device.rs`, `types.rs`, `torrent.rs`, `error.rs`",
                        "GF(2⁸) Reed-Solomon encode/decode/heal, Markov + Poisson-Binomial durability, AES-256-GCM, Argon2id, SigV4, HRW placement, HLC clocks, and AWS S3 error codes.",
                    ],
                    [
                        "`s3-fly-storage`",
                        "Local Persistence & L1 Memory",
                        "`DiskShardStore`, `MetadataStore`, `HotCache`, `CatalogDigest`, `CatalogSnapshot`",
                        "Crash-safe `temp -> sync_all -> rename` 2-level hex shard store, hard `AtomicU64` quotas (HTTP 507), embedded ACID `redb` B-tree catalog, HLC CRDT merge, orphan shard GC, and FIFO L1 cache.",
                    ],
                    [
                        "`s3-fly-immune`",
                        "Security & Anomaly Defense",
                        "`ImmuneSystem`, `ImmuneStatus`, `ImmuneAlert`",
                        "Byzantine/bit-rot trust decay & node quarantine, per-client adaptive token-bucket rate limiter (HTTP 429 `SlowDown`), and 10-second sliding-window ransomware mass-delete shield.",
                    ],
                    [
                        "`s3-fly-cortex`",
                        "Autonomous Self-Tuning Engine",
                        "`AiCortex`, `OrganismGenome`, `OrganismMetrics`, `MutationArm`, `CortexDecision`",
                        "Online UCB1 contextual multi-armed bandit evolving 6 live parameters (hedge fanout, hot cache MiB, mitosis threshold, scrub cadence, rate limit, RS profile) with automatic SLA rollback.",
                    ],
                    [
                        "`s3-fly-swarm`",
                        "Distributed Organism Runtime",
                        "`HiveOrganism`, `PeerBackend`, `IrohP2pNode`, `GroupRegistry`, `FolderSyncManager`, `LatencyTracker`",
                        "Coordinates striped PUT/GET/Range/Multipart data plane, hedged quorum reads, `iroh` QUIC v2 + LAN HTTP + S3 Cloud Witness backends, Macrophage healing, Youth Migration, and bidirectional OS folder sync.",
                    ],
                    [
                        "`s3-fly-server`",
                        "Stateless S3 Gateway & Web PWA",
                        "`build_router_with_options`, `AppState`, `WebUiAuth`, `xml.rs`, `web_ui.rs`",
                        "Axum 0.8 HTTP server exposing full AWS S3 REST XML API (SigV4, presigned URLs, HTTP 206, Multipart, Versioning, Lifecycle, CORS), `/_peer/*` authenticated RPCs, `/_fly/*` telemetry APIs, and the Aero Hive mobile PWA.",
                    ],
                    [
                        "`s3-fly-desktop`",
                        "Native GPU Desktop Client",
                        "`DesktopCore`, `UserMode` (`Everyday`/`Simple`/`Tech`), `hive_canvas.rs`, `icons_3d.rs`",
                        "Native 60fps Metal/GPUI desktop application embedding or connecting to the local organism with drag-and-drop uploads, 3-lane privacy browser, live hexagonal hive visualization, and chaos testing controls.",
                    ],
                ],
            ),
            p(
                "At runtime, `HiveOrganism` in `crates/s3-fly-swarm/src/organism.rs` "
                "is the beating heart that wires the lower four crates together. "
                "Notice in Listing 1-2 how lock contention is carefully minimized: "
                "the peer table and Merkle peer-digest cache use lock-sharded "
                "`DashMap`s, hot operational counters (`stripe_size`, "
                "`repair_budget_bytes_per_sec`, `total_heals`, "
                "`total_gc_reclaimed_bytes`) use lock-free `AtomicU64`/`AtomicUsize`, "
                "and rarely mutated control structures (`personal_vault`, "
                "`pollinator_passes`, `s3_witnesses`) use fast `parking_lot::RwLock`s."
            ),
            code(
                "rust",
                "Listing 1-2: The central HiveOrganism runtime struct wiring storage, immune defense, AI cortex, and multi-transport peers (crates/s3-fly-swarm/src/organism.rs)",
                r"""pub struct HiveOrganism {
    pub local_node_id: NodeId,
    pub bind_addr: String,
    pub data_dir: PathBuf,
    pub metadata: Arc<MetadataStore>,
    pub groups: Arc<GroupRegistry>,
    pub folder_sync: Arc<FolderSyncManager>,
    pub cache: Arc<HotCache>,
    pub immune: Arc<ImmuneSystem>,
    pub cortex: Arc<AiCortex>,
    pub sse_key: SseKey,
    pub peer_auth: PeerAuthKey,
    pub creds: SigV4Credentials,
    pub http_client: Client,

    personal_vault: RwLock<PersonalVaultKey>,
    bee_display_name: RwLock<String>,
    pollinator_passes: RwLock<BTreeMap<String, PollinatorPass>>,
    s3_witnesses: RwLock<BTreeMap<String, S3WitnessConfig>>,
    iroh_p2p: RwLock<Option<Arc<IrohP2pNode>>>,
    lan_endpoint: RwLock<String>,
    peers: DashMap<NodeId, PeerHandle>,
    peer_digests: DashMap<NodeId, BTreeMap<String, String>>,
    events: RwLock<VecDeque<OrganismEvent>>,
    latency: LatencyTracker,
    stripe_size: AtomicUsize,
    repair_budget_bytes_per_sec: AtomicU64,
    total_heals: AtomicU64,
    viral_mitosis_clones: AtomicU64,
    total_youth_migrations: AtomicU64,
    total_gc_reclaimed_bytes: AtomicU64,
}""",
            ),
            h2("Life of a PutObject and GetObject Request"),
            p(
                "Architectural diagrams are comforting, but the true character of a "
                "storage system reveals itself only when you trace a single request "
                "from TCP socket to NAND flash—and ask what breaks if any component "
                "crashes halfway through. Let us trace both a `PutObject` write and "
                "a `GetObject` read across a live 10-peer `RS(6, 4)` hive."
            ),
            h3("Tracing PutObject: From HTTP Socket to Durable Multi-Zone Quorum"),
            p(
                "Suppose a photographer runs `aws s3 cp kyoto-4k.mp4 "
                "s3://family-photos/2026/kyoto-4k.mp4` targeting their local "
                "S3-Hive node on port `9000`. The payload is 16 MiB. Here is the "
                "exact pipeline executed inside the organism:"
            ),
            bullets(
                [
                    "**Stage 1 — Ingress, T-Cell Rate Limiting & SigV4 Auth (~0.1–0.3 ms):** "
                    "`s3-fly-server`'s Axum router (`s3_object_dispatch`) checks "
                    "`ImmuneSystem::check_rate_limit(&client)` against the client's "
                    "token bucket (returning HTTP `429 SlowDown` under flood pressure) "
                    "and validates AWS Signature V4 (`verify_sigv4_header`) or "
                    "presigned query signatures in constant time (`ct_eq_str`).",
                    "**Stage 2 — Lane Isolation & Key Selection (~0.05 ms):** "
                    "`HiveOrganism::put_object_scoped` loads `BucketConfig` from the "
                    "in-memory `MetadataStore` read lock, enforces `Pollinator` write "
                    "boundaries (guests can never write into `PrivateVault` or "
                    "`LocalOnly`), allocates a `version_id` (`Uuid::new_v4()` if "
                    "versioning is enabled, else `\"null\"`), and selects the right "
                    "`SseKey` for the bucket's privacy lane and rotation `key_epoch`. "
                    "For `PrivateVault` objects, the filename itself is encrypted with "
                    "`PersonalVaultKey::encrypt_key` so peers never even learn what "
                    "the file is named.",
                    "**Stage 3 — 4 MiB Striping, AEAD & RS(6,4) Encoding (~3–8 ms/stripe):** "
                    "The 16 MiB payload is sliced into four 4 MiB stripes "
                    "(`DEFAULT_STRIPE_SIZE = 4 * 1024 * 1024`). Each stripe moves onto "
                    "Tokio's blocking thread pool (`tokio::task::spawn_blocking`) so "
                    "CPU-heavy cryptography never stalls async network I/O. Inside the "
                    "worker thread, `sse_key.encrypt` seals the stripe with AES-256-GCM "
                    "using a fresh CSPRNG 96-bit nonce and stripe-specific AAD "
                    "`{bucket}/{key}/{version_id}#s={stripe_index}`, then "
                    "`erasure::encode` splits the ciphertext into 6 data shards and 4 "
                    "parity shards (`~699 KiB` each), computing ten BLAKE3-256 shard "
                    "digests and a stripe Merkle root.",
                    "**Stage 4 — Zone-Diverse HRW Placement & Parallel Scatter (~4–45 ms):** "
                    "`select_placement_nodes` hashes the stripe key "
                    "`{bucket}/{key}#{version_id}#s={stripe_index}` with weighted "
                    "Highest Random Weight (HRW) Rendezvous hashing, picking distinct "
                    "physical zones first (Pass 1) before filling remaining shard slots "
                    "(Pass 2). All 10 shards dispatch concurrently via "
                    "`FuturesUnordered` across local `DiskShardStore`, authenticated "
                    "LAN `/_peer/shard/{hash}`, NAT-traversing `iroh` QUIC v2, and "
                    "SigV4 Cloud Witness buckets. Each receiving disk verifies BLAKE3 "
                    "on arrival and commits via `temp -> write_all -> sync_all -> rename`.",
                    "**Stage 5 — Write Quorum Boundary & ACID Catalog Commit (~0.5–2 ms):** "
                    "Look closely at the failure boundary in Listing 1-3: if all 10 "
                    "peers succeed, great; if up to 4 peers time out, sleep, or hit "
                    "HTTP `507 Insufficient Storage`, S3-Hive still succeeds as long as "
                    "`successes >= profile.data_shards` (at least 6 shards persisted), "
                    "recording empty `assigned_nodes` on the missing slots so the "
                    "background Macrophage healer regenerates them onto healthy hosts! "
                    "If fewer than 6 shards persist, `encode_and_scatter_stripe` aborts "
                    "with `S3FlyError::QuorumUnavailable` (HTTP `503`) *before* "
                    "touching the catalog—leaving zero torn metadata. Only after every "
                    "stripe passes write quorum does `MetadataStore::put_object_meta` "
                    "advance the local `HlcTimestamp`, commit atomically to `catalog.redb`, "
                    "warm the L1 `HotCache` (if `<= 16 MiB`), and trigger async group "
                    "replication for `Common` and `PrivateVault` lanes.",
                ]
            ),
            code(
                "rust",
                "Listing 1-3: Parallel shard scatter and strict write-quorum boundary inside encode_and_scatter_stripe (crates/s3-fly-swarm/src/organism.rs)",
                r"""let mut successes = 0usize;
while let Some(joined) = futs.next().await {
    let (idx, node_id, hash, shard_len, res) =
        joined.map_err(|e| S3FlyError::Internal(e.to_string()))?;
    match res {
        Ok(rtt_ms) => {
            successes += 1;
            self.update_peer_rtt(&node_id, rtt_ms, true);
            shard_descriptors[idx] = Some(ShardDescriptor {
                index: idx,
                is_parity: idx >= profile.data_shards,
                blake3_hash: hash,
                size: shard_len,
                assigned_nodes: vec![node_id],
            });
        }
        Err(e) => {
            tracing::warn!("stripe {stripe_index} shard {idx} write to {node_id} failed: {e}");
            self.update_peer_rtt(&node_id, 500.0, false);
            shard_descriptors[idx] = Some(ShardDescriptor {
                index: idx,
                is_parity: idx >= profile.data_shards,
                blake3_hash: hash,
                size: shard_len,
                assigned_nodes: Vec::new(),
            });
        }
    }
}

if successes < profile.data_shards {
    return Err(S3FlyError::QuorumUnavailable(format!(
        "write quorum failed on stripe {stripe_index}: only {successes}/{} shards persisted",
        profile.data_shards
    )));
}""",
            ),
            h3("Tracing GetObject: Hedged Speculative Reads and Byzantine Self-Defense"),
            p(
                "Now trace what happens when a client executes `GET "
                "/family-photos/2026/kyoto-4k.mp4`—either a full download or an "
                "HTTP `Range: bytes=9437184-11534335` video seek:"
            ),
            bullets(
                [
                    "**Step 1 — Metadata Lookup & Read Boundary (~0.02 ms):** "
                    "`get_object_for_viewer` (or `get_object_range_for_viewer`) reads "
                    "`ObjectMetadata` from `MetadataStore` and calls "
                    "`enforce_viewer_read_boundary`, rejecting unauthorized Pollinators "
                    "or mismatched `vault_owner_id` fingerprints with HTTP `403 "
                    "AccessDenied` before fetching a single shard.",
                    "**Step 2 — L1 HotCache Fast Path (~0.05–0.2 ms):** "
                    "If `{bucket}/{key}#{version_id}` sits in RAM inside `HotCache`, "
                    "S3-Hive clones a zero-copy `bytes::Bytes` handle (or slices the "
                    "requested byte range in O(1)), records the read latency, checks "
                    "Viral Mitosis, and returns immediately—never touching disk or "
                    "network!",
                    "**Step 3 — Stripe Selection & Pheromone-Ranked Hedged Fan-Out (~2–15 ms):** "
                    "On a cache miss, range reads filter strictly to overlapping "
                    "stripes via `meta.stripes_for_range(start, clamped_end)`. For each "
                    "needed stripe, `decode_single_stripe` scores every healthy, "
                    "non-quarantined holder of each shard using "
                    "`trust / (1.0 + ewma_rtt_ms / 10.0) * (0.4 + 0.6 * pheromone_score)`. "
                    "Instead of requesting only `k = 6` shards and stalling behind a "
                    "single waking laptop or Wi-Fi retry, S3-Hive launches "
                    "`desired_fanout = (k + genome.hedged_read_fanout).min(total_shards)` "
                    "speculative requests in parallel (default `6 + 2 = 8`!).",
                    "**Step 4 — Streaming BLAKE3 Verification & Early Quorum Exit (~0.5–2 ms):** "
                    "As raw shard responses stream back from `FuturesUnordered`, each "
                    "buffer is immediately hashed with `blake3_hex(&bytes)`. Valid "
                    "shards reinforce the peer's immune trust (`+0.02`) and update "
                    "its EWMA RTT pheromone trail. Any mismatched shard is instantly "
                    "rejected, triggering `ImmuneSystem::record_corrupted_shard` "
                    "(`-0.35` trust; automatic quarantine after 3 strikes or trust "
                    "`< 0.25`) while backfilling the next ranked candidate shard from "
                    "`shard_candidates`. The instant `valid_count >= 6`, the loop "
                    "breaks—ignoring slower stragglers entirely!",
                    "**Step 5 — RS Reconstruction, AEAD Decryption & Background Self-Healing (~2–6 ms):** "
                    "The 6 verified shards enter `spawn_blocking` for "
                    "`erasure::decode` (reconstructing any missing data shards in "
                    "GF(2⁸) and re-verifying their BLAKE3 digests) followed by "
                    "`sse_key.decrypt` against the stripe's bound AAD. If any shard "
                    "failed BLAKE3 during the read, S3-Hive returns the verified "
                    "plaintext to the client without delay while asynchronously "
                    "spawning `org.heal_swarm()` to overwrite the rotted shard on disk.",
                ]
            ),
            table(
                "Table 1-3: End-to-End Request Latency Budgets and Failure Boundaries in S3-Hive",
                [
                    "Operation Path",
                    "Typical Latency (4 MiB Stripe)",
                    "Network / Disk Work",
                    "Failure Boundary & Behavior",
                ],
                [
                    [
                        "`GetObject` (L1 `HotCache` Hit)",
                        "0.05 – 0.25 ms",
                        "Zero disk, zero network; O(1) `Bytes::clone`",
                        "Pure in-memory read; immune to peer outages once warmed.",
                    ],
                    [
                        "`GetObject` / `206 Range` (LAN Hedged Quorum)",
                        "3 – 12 ms",
                        "8 speculative shard reads; stops at first 6 valid BLAKE3 hits",
                        "Tolerates up to 4 dead, slow, bit-rotted, or Byzantine peers transparently.",
                    ],
                    [
                        "`GetObject` (WAN `iroh` QUIC + Cloud Witness)",
                        "25 – 95 ms",
                        "Fast LAN peers win first; offsite witness fills gap if laptops sleep",
                        "Returns HTTP `503 QuorumUnavailable` only if `< k` healthy shards exist across entire colony.",
                    ],
                    [
                        "`PutObject` (16 MiB / 4 Stripes, RS(6,4))",
                        "25 – 140 ms",
                        "4 stripes × (AES-GCM + RS(6,4) + 10 parallel atomic shard writes) + 1 `redb` commit",
                        "Commits if `>= 6/10` shards persist per stripe (Macrophages heal remainder); aborts cleanly with zero orphan catalog entry if `< 6`.",
                    ],
                ],
            ),
            p(
                "Notice the quiet miracle embedded in Step 4 and Step 5 of that "
                "trace: S3-Hive can lose four entire devices—or suffer two dead "
                "drives and two silently corrupted disks at the exact same moment—"
                "and still reconstruct every single byte of your 4K video in "
                "milliseconds while consuming only 1.67× raw disk space. How does "
                "that mathematical trick work without floating-point rounding "
                "errors or multi-gigabyte memory blowups? That brings us straight "
                "into the finite-field algebra of Chapter 2."
            ),
        ],
    }


def _chapter_2() -> dict:
    return {
        "part": 1,
        "part_title": "Foundations of a Living Storage Organism",
        "number": 2,
        "title": "The Shattered Stained-Glass Window: Galois Fields and Striped Reed-Solomon",
        "epigraph": (
            "The fundamental problem of communication is that of reproducing at "
            "one point either exactly or approximately a message selected at "
            "another point.",
            "Claude E. Shannon, A Mathematical Theory of Communication, 1948",
        ),
        "summary": (
            "Replication buys safety with brute-force storage overhead, whereas "
            "Reed-Solomon erasure coding turns algebra into fault tolerance. "
            "This chapter unpacks GF(2^8) finite-field arithmetic byte by byte, "
            "explains why S3-Hive slices objects into independently encrypted "
            "4 MiB stripes for O(1) HTTP 206 video seeking, and walks verbatim "
            "through the Byzantine verify-evict-reconstruct-reverify loop inside "
            "s3-fly-core/src/erasure.rs."
        ),
        "blocks": [
            h2("The Stained-Glass Window and the Tyranny of 3× Mirroring"),
            p(
                "Every distributed storage system begins by confronting a stubborn "
                "physical truth: disks die, laptops vanish, and cosmic rays flip "
                "bits in RAM and flash cells. The oldest defense in computer science "
                "is simple mirroring—making three full copies of every object on "
                "three different machines. Three-way replication is wonderfully easy "
                "to understand, which is why HDFS and early Ceph deployments built "
                "entire empires on it. Yet mirroring scales brutally poorly when "
                "you want true eleven-nines durability on heterogeneous personal "
                "hardware."
            ),
            p(
                "Consider the arithmetic. With 3× mirroring—equivalent to a "
                "degenerate erasure code `RS(1, 2)`—storing 10 TB of family videos "
                "and project archives consumes **30 TB** of physical disk space "
                "(a 3.00× storage multiplier), yet the cluster survives at most "
                "**2 simultaneous failures**. Lose a third machine before repair "
                "completes, and your data is gone forever. Now compare that against "
                "S3-Hive's default profile, `RS(6, 4)` (`ErasureProfile::eleven_nines()`): "
                "the exact same 10 TB of logical data occupies only **16.67 TB** of "
                "raw disk space (a 1.67× overhead ratio—nearly half the hardware "
                "cost of 3× mirroring!), while surviving up to **4 simultaneous "
                "device failures**—twice the simultaneous fault tolerance!"
            ),
            analogy(
                "The Shattered Stained-Glass Window and Polynomial Magic",
                "Picture a priceless cathedral stained-glass window. Under 3× "
                "mirroring, you commission three identical windows and lock them in "
                "three warehouses; you pay triple the glass cost, and if two "
                "warehouses burn down and a hailstone cracks the third, the artwork "
                "is lost.\n\n"
                "Reed-Solomon erasure coding works like an algebraic stained-glass "
                "window. Suppose you represent six equal chunks of your data as "
                "the six coefficients of a degree-5 polynomial: "
                "P(x) = d₀ + d₁x + d₂x² + d₃x³ + d₄x⁴ + d₅x⁵. Recall a fundamental "
                "theorem of algebra: two points uniquely determine a straight line "
                "(degree 1), three points uniquely determine a parabola (degree 2), "
                "and any six distinct points uniquely determine a degree-5 "
                "polynomial. If we evaluate P(x) at ten distinct coordinates and "
                "hand one pane of glass to each of ten peers, you can smash any "
                "four panes—data panes, parity panes, or a mix of both—and the "
                "six surviving shards still lock down the exact polynomial and "
                "restore every single pixel of the original window.",
            ),
            p(
                "In S3-Hive, that algebraic dispersion never operates directly on a "
                "raw multi-gigabyte file in one gulp. As illustrated in Figure 2-1, "
                "every object is first sliced into fixed 4 MiB slabs, each slab is "
                "independently encrypted, and only then is each slab dispersed into "
                "six data shards and four parity shards across distinct failure "
                "zones."
            ),
            fig(
                "assets/plate_reed_solomon.jpg",
                "Figure 2-1: Striped Reed-Solomon dispersion — slicing a 4K media object into 4 MiB slabs before dispersing each slab into 6 data and 4 parity shards.",
                "plate",
            ),
            h2("Arithmetic Without Overflow: Inside the Galois Field GF(2⁸)"),
            p(
                "If you tried to implement that degree-5 polynomial trick using "
                "ordinary integers or IEEE-754 floating-point numbers, disaster "
                "would strike on the very first byte. With ordinary integers, "
                "evaluating *d*₅*x*⁵ at *x* = 10 multiplies an 8-bit byte by "
                "100,000, blowing past 8 bits so parity shards become vastly larger "
                "than data shards. With floating-point numbers, dividing by matrix "
                "pivots during Gaussian elimination introduces tiny rounding errors "
                "(10⁻¹⁶), turning an encrypted video frame into unrecoverable "
                "static. Erasure coding demands a number system where every result "
                "fits cleanly inside **exactly one byte (`0x00`..`0xFF`)** and "
                "every nonzero byte has an exact multiplicative inverse."
            ),
            p(
                "Évariste Galois gave us exactly that structure in 1830: the finite "
                "field **GF(2⁸)** (also written 𝔽₂₅₆). Rather than "
                "treating a byte as an integer from 0 to 255, GF(2⁸) treats its "
                "eight bits (*b*₇, *b*₆, *b*₅, *b*₄, *b*₃, *b*₂, *b*₁, *b*₀) as the "
                "coefficients of a binary polynomial of degree at most 7 whose "
                "coefficients live in GF(2) (arithmetic modulo 2):"
            ),
            eq(
                "<em>b</em>(<em>x</em>) = <em>b</em><sub>7</sub><em>x</em><sup>7</sup> + "
                "<em>b</em><sub>6</sub><em>x</em><sup>6</sup> + "
                "<em>b</em><sub>5</sub><em>x</em><sup>5</sup> + "
                "<em>b</em><sub>4</sub><em>x</em><sup>4</sup> + "
                "<em>b</em><sub>3</sub><em>x</em><sup>3</sup> + "
                "<em>b</em><sub>2</sub><em>x</em><sup>2</sup> + "
                "<em>b</em><sub>1</sub><em>x</em> + <em>b</em><sub>0</sub> "
                "&nbsp;&nbsp;&isin;&nbsp;&nbsp; GF(2)[<em>x</em>] / (<em>x</em><sup>8</sup> + "
                "<em>x</em><sup>4</sup> + <em>x</em><sup>3</sup> + <em>x</em><sup>2</sup> + 1)",
                "Every byte in S3-Hive's reed-solomon-erasure crate is a polynomial modulo the primitive irreducible polynomial p(x) = x⁸ + x⁴ + x³ + x² + 1 (hex 0x11D).",
            ),
            p(
                "Why can't we just use ordinary integer arithmetic modulo 256? "
                "Because 256 is composite (2⁸), not prime: in ℤ₂₅₆, "
                "even numbers like `2` have zero multiplicative inverse (2 · *y* "
                "≡ 1 mod 256 has no solution!), so you cannot invert "
                "encoding matrices! Working modulo a degree-8 *irreducible* "
                "polynomial—one that cannot be factored into lower-degree binary "
                "polynomials, analogous to a prime number—turns all 256 bytes into "
                "a true mathematical field. Notice that S3-Hive's erasure crate "
                "(`reed_solomon_erasure::galois_8::ReedSolomon`) uses the classic "
                "primitive polynomial *x*⁸ + *x*⁴ + *x*³ + *x*² + 1 (`0x11D`), whereas "
                "AES uses *x*⁸ + *x*⁴ + *x*³ + *x* + 1 (`0x11B`); both are degree-8 "
                "irreducible polynomials that construct isomorphic copies of GF(2⁸)."
            ),
            h3("Worked Byte-Level Example: Addition and Multiplication in GF(2⁸)"),
            p(
                "Addition and subtraction in GF(2⁸) are astonishingly fast because "
                "polynomial coefficients add modulo 2 with **zero carry propagation**: "
                "both addition and subtraction are simply bitwise **XOR (`^`)**, and "
                "every byte is its own additive inverse (*a* ⊕ *a* = 0). Take "
                "two bytes `0x53` (`0101_0011`, representing *x*⁶ + *x*⁴ + *x* + 1) "
                "and `0xCA` (`1100_1010`, representing *x*⁷ + *x*⁶ + *x*³ + *x*):"
            ),
            eq(
                "0x53 &oplus; 0xCA &nbsp;=&nbsp; (0101&thinsp;0011)<sub>2</sub> &oplus; "
                "(1100&thinsp;1010)<sub>2</sub> &nbsp;=&nbsp; (1001&thinsp;1001)<sub>2</sub> "
                "&nbsp;=&nbsp; <strong>0x99</strong><br/>"
                "<small>(<em>x</em><sup>6</sup> + <em>x</em><sup>4</sup> + <em>x</em> + 1) + "
                "(<em>x</em><sup>7</sup> + <em>x</em><sup>6</sup> + <em>x</em><sup>3</sup> + <em>x</em>) "
                "= <em>x</em><sup>7</sup> + <em>x</em><sup>4</sup> + <em>x</em><sup>3</sup> + 1 "
                "&nbsp;(the <em>x</em><sup>6</sup> and <em>x</em> terms cancel cleanly mod 2!)</small>",
                "GF(2⁸) addition and subtraction are identical single-cycle XOR operations with no carries.",
            ),
            p(
                "Multiplication is nearly as crisp. Multiplying any byte by `0x02` "
                "(the polynomial *x*) shifts its bits left by one position. If the "
                "high bit (*x*⁷) was `0`, the result still has degree ≤ 7 and "
                "you are done. If the high bit was `1`, shifting produces an *x*⁸ "
                "term, which we immediately reduce modulo *x*⁸ + *x*⁴ + *x*³ + *x*² + 1 "
                "by dropping *x*⁸ and XORing the remaining 8 bits with **`0x1D`** "
                "(`0001_1101`, i.e., *x*⁴ + *x*³ + *x*² + 1). Let us multiply "
                "`0x57` by `0x13` (`0001_0011` = `0x10 ⊕ 0x02 ⊕ 0x01`) step by step:"
            ),
            bullets(
                [
                    "**× 0x01:** `0x57` (`0101_0111`)",
                    "**× 0x02:** `0x57 << 1 = 0xAE` (`1010_1110`; MSB of `0x57` was `0`, no reduction needed)",
                    "**× 0x04:** `(0xAE << 1) & 0xFF = 0x5C`, then MSB of `0xAE` was `1`, so reduce: `0x5C ^ 0x1D = 0x41` (`0100_0001`)",
                    "**× 0x08:** `0x41 << 1 = 0x82` (`1000_0010`; MSB of `0x41` was `0`)",
                    "**× 0x10:** `(0x82 << 1) & 0xFF = 0x04`, then MSB of `0x82` was `1`, so reduce: `0x04 ^ 0x1D = 0x19` (`0001_1001`)",
                    "**Combine terms for `0x13 = 0x10 ⊕ 0x02 ⊕ 0x01`:** `0x19 ^ 0xAE ^ 0x57 = 0xB7 ^ 0x57 =` **`0xE0`**!",
                ]
            ),
            p(
                "Notice that every intermediate and final value stayed strictly "
                "within 8 bits, never overflowed, and is 100% reversible: because "
                "`0x13` has a unique inverse in GF(2⁸), multiplying `0xE0` by "
                "`inv(0x13)` recovers the exact byte `0x57` with zero information "
                "loss."
            ),
            h3("Systematic Vandermonde Matrices and Zero-Overhead Reconstruction"),
            p(
                "To encode *k* = 6 data shards (*D*₀, …, *D*₅) into *n* = 10 "
                "total shards (*D*₀, …, *D*₅, *P*₀, …, *P*₃), S3-Hive uses a "
                "**systematic** Vandermonde-derived generator matrix *G* ∈ "
                "GF(2⁸)¹⁰ˣ⁶. \"Systematic\" means the top "
                "6 × 6 block of *G* is the identity matrix *I*₆, so the "
                "first six shards are left byte-for-byte untouched—only the bottom "
                "4 × 6 parity rows perform linear combinations in GF(2⁸):"
            ),
            eq(
                "<strong>S</strong><sub>10&times;L</sub> &nbsp;=&nbsp; "
                "[ <strong>I</strong><sub>6</sub> &thinsp;/&thinsp; <strong>P</strong><sub>4&times;6</sub> ] "
                "&middot; <strong>D</strong><sub>6&times;L</sub> "
                "&nbsp;&nbsp;&rArr;&nbsp;&nbsp; "
                "<em>P</em><sub><em>j</em></sub>[<em>t</em>] = "
                "&oplus;<sub><em>i</em>=0..5</sub> "
                "(<em>g</em><sub><em>j,i</em></sub> &otimes;<sub>GF(2<sup>8</sup>)</sub> "
                "<em>D</em><sub><em>i</em></sub>[<em>t</em>])",
                "Each parity byte at offset t is a GF(2⁸) dot product of the 6 data bytes at the same offset t. Any 6 surviving rows form an invertible 6×6 submatrix G' whose inverse G'⁻¹ recovers D = G'⁻¹ · S'.",
            ),
            p(
                "Because *G* is derived from a Vandermonde construction over "
                "GF(2⁸), **any** *k* = 6 rows you keep after deleting 4 arbitrary "
                "rows form a nonsingular 6 × 6 submatrix *G*'. During "
                "recovery, `rs.reconstruct(&mut shards)` computes *G*'⁻¹ once "
                "per stripe (just a tiny 6 × 6 Gaussian elimination taking "
                "microseconds) and multiplies it across all *L* byte positions of "
                "the surviving shards. Even better, in the common healthy case "
                "where all 6 data shards `D0..D5` arrive first, reconstruction "
                "performs **zero** matrix math—S3-Hive simply concatenates the six "
                "verified slices!"
            ),
            clever(
                "Multi-Gigabyte-Per-Second GF(2⁸) via SIMD Nibble Shuffles",
                "Doing eight shift-and-XOR loop iterations per byte in scalar code "
                "would crawl at ~80 MB/s. How does `reed-solomon-erasure` encode "
                "and decode 4 MiB stripes in ~2 milliseconds on an Apple Silicon "
                "Mac or x86 laptop?\n\n"
                "Because GF(2⁸) multiplication distributes over XOR, every byte "
                "`b` splits into a 4-bit low nibble (`b & 0x0F`) and a 4-bit high "
                "nibble (`b >> 4`). Multiplying an entire 16-byte or 32-byte "
                "vector by a fixed matrix coefficient `c` becomes just two 16-entry "
                "in-register lookup tables (`vqtbl1q_u8` on Apple Silicon NEON or "
                "`vpshufb` on x86 AVX2) plus one vector XOR—processing 16 to 32 "
                "bytes in ~3 clock cycles with zero cache misses!",
            ),
            h2("Why Naive Erasure Coding Breaks 4K Video—And How 4 MiB Stripes Fix It"),
            p(
                "A seductive trap awaits anyone who wires Reed-Solomon into an S3 "
                "server for the first time: encoding each S3 object as a single "
                "monolithic block. For a 50 KiB JSON file, monolithic coding works "
                "fine. Now upload a 4 GiB 4K ProRes vacation video and open it in "
                "QuickTime or a browser `<video>` player. Two catastrophic failures "
                "hit immediately."
            ),
            p(
                "First, **memory explosion**: encrypting and RS-encoding a 4 GiB "
                "monolithic block requires buffering the entire 4 GiB plaintext "
                "plus 6.67 GiB of shard buffers in RAM—instantly OOM-killing a "
                "16 GiB laptop. Second, **broken seeking**: when a browser scrubs "
                "to minute 28 of a video, it sends an HTTP `Range: bytes=...` "
                "header asking for a 2 MiB window near the middle of the file. If "
                "the whole file is wrapped inside one AES-256-GCM ciphertext and "
                "one RS(6,4) block, the gateway must fetch 4 GiB of shards across "
                "the network, RS-decode 4 GiB, verify one trailing GCM tag at byte "
                "4,294,967,295, and throw away 99.95% of the bytes just to serve a "
                "2 MiB seek!"
            ),
            p(
                "S3-Hive eliminates both failures by slicing every object into "
                "bounded, independently authenticated **4 MiB stripes** "
                "(`DEFAULT_STRIPE_SIZE = 4 * 1024 * 1024` in "
                "`crates/s3-fly-core/src/types.rs`). As shown in Figure 2-2, each "
                "stripe receives its own fresh CSPRNG 96-bit AES-256-GCM nonce and "
                "cryptographically binds its exact position into the AEAD "
                "Associated Authenticated Data (`AAD = {bucket}/{key}/{version_id}#s={stripe_index}`). "
                "Binding `#s={stripe_index}` into the AAD is a subtle security "
                "essential: without it, a malicious peer could swap Stripe #2 with "
                "Stripe #0 from the same file without invalidating either GCM "
                "authentication tag!"
            ),
            fig(
                "../diagrams/02-striped-reed-solomon.svg",
                "Figure 2-2: End-to-end 4 MiB striped RS(6,4) encryption, Vandermonde encoding, zone-diverse placement, and O(1) HTTP 206 video range seek.",
                "wide",
            ),
            h3("Worked O(1) HTTP 206 Range Seek: Range: bytes=9437184-11534335"),
            p(
                "Let us trace a real video scrub request through S3-Hive's range "
                "engine. Suppose a video player requests a 2 MiB slice starting at "
                "9 MiB (`Range: bytes=9437184-11534335`). Listing 2-1 shows the "
                "exact `StripeDescriptor` layout and interval intersection filter "
                "`ObjectMetadata::stripes_for_range` in `crates/s3-fly-core/src/types.rs`."
            ),
            code(
                "rust",
                "Listing 2-1: Fixed 4 MiB stripe descriptor and O(1) range-overlap filter (crates/s3-fly-core/src/types.rs)",
                r"""/// Default chunked stripe size for streaming encryption & Reed-Solomon encoding (4 MiB).
/// Eliminates whole-file RAM buffering and enables O(1) stripe-selective HTTP 206 byte-range seeking.
pub const DEFAULT_STRIPE_SIZE: usize = 4 * 1024 * 1024;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct StripeDescriptor {
    pub index: usize,
    /// Byte offset of this stripe in the original plaintext object.
    pub plaintext_offset: u64,
    /// Byte length of the plaintext slice covered by this stripe.
    pub plaintext_len: usize,
    /// Ciphertext/encoded byte length prior to Reed-Solomon shard padding.
    pub encoded_len: usize,
    /// Per-stripe 96-bit AES-256-GCM nonce (AAD binds bucket/key/version/stripe_index).
    pub sse_nonce: Option<String>,
    /// BLAKE3 Merkle root over this stripe's `k + m` shard hashes.
    pub blake3_root: String,
    pub shards: Vec<ShardDescriptor>,
}

impl ObjectMetadata {
    /// Return only the stripes overlapping plaintext byte range `[start..=end_inclusive]`.
    pub fn stripes_for_range(&self, start: u64, end_inclusive: u64) -> Vec<&StripeDescriptor> {
        self.stripes
            .iter()
            .filter(|st| {
                let st_start = st.plaintext_offset;
                let st_end = st
                    .plaintext_offset
                    .saturating_add(st.plaintext_len.saturating_sub(1) as u64);
                st.plaintext_len > 0 && st_start <= end_inclusive && st_end >= start
            })
            .collect()
    }
}""",
            ),
            p(
                "With `DEFAULT_STRIPE_SIZE = 4,194,304` bytes (4 MiB), the first "
                "four stripes span these exact inclusive plaintext intervals:"
            ),
            bullets(
                [
                    "**Stripe #0:** `[0 ..= 4,194,303]` (0–4 MiB) — `st_end < 9,437,184` → **skipped**",
                    "**Stripe #1:** `[4,194,304 ..= 8,388,607]` (4–8 MiB) — `st_end < 9,437,184` → **skipped**",
                    "**Stripe #2:** `[8,388,608 ..= 12,582,911]` (8–12 MiB) — `8,388,608 <= 11,534,335` AND `12,582,911 >= 9,437,184` → **MATCH!**",
                    "**Stripe #3:** `[12,582,912 ..= 16,777,215]` (12–16 MiB) — `st_start > 11,534,335` → **skipped**",
                ]
            ),
            p(
                "Inside `HiveOrganism::get_object_range_for_viewer`, S3-Hive fetches "
                "and decodes **only Stripe #2**—six `~699 KiB` shards totaling "
                "4.00 MiB of ciphertext (4,194,304 bytes plaintext + 16-byte GCM "
                "authentication tag = 4,194,320 bytes encoded, or 699,054 bytes per "
                "shard). After decrypting Stripe #2, it slices locally at "
                "`local_from = 9,437,184 - 8,388,608 = 1,048,576` through "
                "`local_to = 11,534,335 - 8,388,608 = 3,145,727` and replies with "
                "HTTP `206 Partial Content`, `Content-Range: bytes 9437184-11534335/16777216`, "
                "and observability header `x-hive-stripes-decoded: 1`. On the "
                "16 MiB file in Figure 2-2, decoding 1 of 4 stripes cuts network "
                "and CPU work by **75.0%**. On a 1 GiB 4K movie (256 stripes), "
                "decoding 1 of 256 stripes cuts bandwidth by **99.61%** (4 MiB "
                "instead of 1,024 MiB)—turning sluggish full-object fetches into "
                "instant O(1) seeking!"
            ),
            h2("Walking Through s3-fly-core/src/erasure.rs"),
            p(
                "Let us now inspect the exact production Rust code in "
                "`crates/s3-fly-core/src/erasure.rs` that implements encoding, "
                "Byzantine-safe decoding, and Macrophage healing. Every line here "
                "was shaped by real distributed edge cases."
            ),
            h3("Zero-Inline-Header Shard Framing and the Zero-Byte Object Edge Case"),
            p(
                "Some object stores prepend a custom binary framing header (magic "
                "bytes, stripe length, shard index, checksum) inside every shard "
                "file on disk. S3-Hive deliberately chooses **zero-inline-header "
                "shard framing**: every `.shard` file on disk contains pure, "
                "raw Reed-Solomon output bytes—nothing else. Why? First, pure raw "
                "bytes guarantee deterministic content-addressed deduplication "
                "across identical chunks and allow dumb S3 Cloud Witness buckets "
                "to store opaque blobs without knowing S3-Hive's wire format. "
                "Second, `StripeDescriptor.encoded_len` in the ACID catalog already "
                "records the exact pre-padding length so `decode` can truncate "
                "trailing zero padding cleanly with `out.truncate(original_len)`."
            ),
            code(
                "rust",
                "Listing 2-2: Uniform RS(k,m) encoding with zero-byte safety and BLAKE3 Merkle root (crates/s3-fly-core/src/erasure.rs)",
                r"""pub fn encode(profile: ErasureProfile, data: &[u8]) -> Result<EncodedShards> {
    if profile.data_shards == 0 || profile.parity_shards == 0 {
        return Err(S3FlyError::Erasure(
            "data_shards and parity_shards must both be >= 1".to_string(),
        ));
    }

    let rs = ReedSolomon::new(profile.data_shards, profile.parity_shards)
        .map_err(|e| S3FlyError::Erasure(e.to_string()))?;

    let original_len = data.len();
    // Ensure non-zero shard_size even for 0-byte objects so RS(k, m) stays uniform.
    let shard_size = if original_len == 0 {
        1
    } else {
        original_len.div_ceil(profile.data_shards)
    };

    let mut shards: Vec<Vec<u8>> = Vec::with_capacity(profile.total_shards());
    for i in 0..profile.data_shards {
        let start = i * shard_size;
        let end = ((i + 1) * shard_size).min(original_len);
        let mut buf = vec![0u8; shard_size];
        if start < original_len {
            let slice = &data[start..end];
            buf[..slice.len()].copy_from_slice(slice);
        }
        shards.push(buf);
    }
    for _ in 0..profile.parity_shards {
        shards.push(vec![0u8; shard_size]);
    }

    rs.encode(&mut shards)
        .map_err(|e| S3FlyError::Erasure(e.to_string()))?;

    let shard_hashes: Vec<String> = shards.iter().map(|s| blake3_hex(s)).collect();
    let root = merkle_root(&shard_hashes);

    Ok(EncodedShards {
        profile,
        original_len,
        shard_size,
        shards,
        shard_hashes,
        blake3_root: root,
    })
}""",
            ),
            clever(
                "The 1-Byte Minimum Floor for Zero-Byte S3 Directory Markers",
                "In the S3 ecosystem, tools like the AWS Console, Cyberduck, and "
                "S3-Hive's own folder browser represent empty folders by uploading "
                "a **0-byte object** whose key ends in `/` (for example, "
                "`photos/2026/`). If you compute `0usize.div_ceil(6)`, you get `0`, "
                "and `reed_solomon_erasure::ReedSolomon::encode` rejects zero-length "
                "shard slices with `Error::EmptyShard`!\n\n"
                "Lines 41–45 of `erasure.rs` neutralize this edge case in four "
                "lines: `if original_len == 0 { 1 } else { original_len.div_ceil(k) }`. "
                "An empty unencrypted payload (or 16-byte encrypted GCM tag) thus "
                "always yields ten uniform non-empty shards with valid BLAKE3 "
                "hashes, uniform placement, uniform Macrophage scrubbing, and exact "
                "round-trip recovery via `out.truncate(0)`.",
            ),
            h3("The Byzantine Verify-Evict-Reconstruct-Reverify Decode Loop"),
            p(
                "Here is a truth that trips up many distributed-systems engineers: "
                "**raw Reed-Solomon erasure coding is NOT Byzantine fault tolerant!** "
                "Erasure coding assumes *erasure* failures—you know *which* shards "
                "are missing (`None`), and every shard marked `Some(bytes)` is "
                "assumed honest. If a silent disk bit-flip or a compromised peer "
                "alters a single byte inside shard `D1` and you pass it blindly "
                "into `rs.reconstruct`, the matrix inverse mixes that poisoned byte "
                "into every reconstructed shard and silently corrupts the object!"
            ),
            p(
                "S3-Hive upgrades Reed-Solomon from crash-fault tolerance to full "
                "**Byzantine and bit-rot immunity** by wrapping every decode inside "
                "a four-phase cryptographic verification loop backed by "
                "`DecodeOutcome` (Listing 2-3). First, every present shard slot is "
                "hashed with `blake3_hex(bytes)` and compared against "
                "`expected_hashes[idx]`. Any mismatch is recorded in "
                "`corrupted_indices` and **evicted** (`*slot = None`), turning an "
                "unlabeled silent corruption into a clean erasure! Second, S3-Hive "
                "verifies that at least `k` honest shards survive (otherwise failing "
                "fast with `QuorumUnavailable`). Third, `rs.reconstruct(&mut shards)` "
                "algebraically regenerates every missing and evicted shard in "
                "GF(2⁸). Fourth—and crucially—S3-Hive **re-verifies every "
                "reconstructed shard** against `expected_hashes[idx]` before "
                "assembling the output buffer, catching even double-bit memory "
                "errors during matrix inversion!"
            ),
            code(
                "rust",
                "Listing 2-3: Byzantine verify-evict-reconstruct-reverify decode loop (crates/s3-fly-core/src/erasure.rs)",
                r"""pub fn decode(
    profile: ErasureProfile,
    original_len: usize,
    mut shards: Vec<Option<Vec<u8>>>,
    expected_hashes: Option<&[String]>,
) -> Result<DecodeOutcome> {
    let total = profile.total_shards();
    if shards.len() != total {
        return Err(S3FlyError::Erasure(format!(
            "expected {total} shard slots, got {}",
            shards.len()
        )));
    }

    let mut corrupted_indices = Vec::new();
    let mut reconstructed_indices = Vec::new();

    // Phase 1: Cryptographic BLAKE3 audit -> evict bit-rotted or Byzantine shards!
    if let Some(hashes) = expected_hashes {
        for (idx, slot) in shards.iter_mut().enumerate() {
            if let Some(bytes) = slot.as_ref() {
                if blake3_hex(bytes) != hashes[idx] {
                    corrupted_indices.push(idx);
                    *slot = None;
                }
            }
        }
    }

    // Phase 2: Enforce honest k-of-n quorum after evicting bad shards
    let present_count = shards.iter().filter(|s| s.is_some()).count();
    if present_count < profile.data_shards {
        return Err(S3FlyError::QuorumUnavailable(format!(
            "need at least {} valid shards for {}, only {} available ({} corrupted)",
            profile.data_shards, profile.label(), present_count, corrupted_indices.len()
        )));
    }

    for (idx, slot) in shards.iter().enumerate() {
        if slot.is_none() {
            reconstructed_indices.push(idx);
        }
    }

    // Phase 3: GF(2^8) Reed-Solomon algebraic reconstruction
    let rs = ReedSolomon::new(profile.data_shards, profile.parity_shards)
        .map_err(|e| S3FlyError::Erasure(e.to_string()))?;
    if !reconstructed_indices.is_empty() {
        rs.reconstruct(&mut shards)
            .map_err(|e| S3FlyError::Erasure(e.to_string()))?;
    }

    // Phase 4: Re-verify every reconstructed shard against expected BLAKE3 digests
    if let Some(hashes) = expected_hashes {
        for &idx in &reconstructed_indices {
            if let Some(bytes) = shards[idx].as_ref() {
                if blake3_hex(bytes) != hashes[idx] {
                    return Err(S3FlyError::DataCorrupted(format!(
                        "reconstructed shard {idx} failed BLAKE3 verification"
                    )));
                }
            }
        }
    }

    let mut out = Vec::with_capacity(original_len);
    for slot in shards.iter().take(profile.data_shards) {
        if let Some(bytes) = slot {
            out.extend_from_slice(bytes);
        }
    }
    out.truncate(original_len);

    Ok(DecodeOutcome { data: out, corrupted_indices, reconstructed_indices })
}""",
            ),
            p(
                "Look at the unit test `rs_6_4_survives_four_missing_and_corrupted_shards` "
                "at the bottom of `erasure.rs`: it simultaneously destroys two "
                "hosts (`partial[0] = None; partial[3] = None`), flips bits in a "
                "data shard (`partial[1][0] ^= 0xFF`), and tampers with a parity "
                "shard (`partial[7][5] ^= 0xAA`). `decode` catches `[1, 7]` in "
                "`corrupted_indices`, reconstructs `[0, 1, 3, 7]`, re-verifies all "
                "four against their BLAKE3 digests, and returns 100% intact bytes. "
                "The companion function `heal_shards` applies the exact same "
                "verify-evict-reconstruct-reverify discipline for the background "
                "Macrophage scrubber."
            ),
            h3("Two-Level BLAKE3 Binary Merkle Integrity"),
            p(
                "Every shard's content-addressed identity is its 256-bit BLAKE3 "
                "digest (`blake3_hex`), and `merkle_root(&shard_hashes)` in "
                "`crates/s3-fly-core/src/crypto.rs` folds an ordered slice of shard "
                "hashes bottom-up into a single 32-byte binary Merkle root (duplicating "
                "the trailing leaf whenever a level has odd cardinality, just like "
                "Bitcoin's Merkle tree). Multi-stripe objects apply `merkle_root` a "
                "second time across all `stripe_roots`, binding every single bit "
                "of a multi-gigabyte object into one 64-character `ObjectMetadata.blake3_root` "
                "stored in `catalog.redb` and exposed to clients."
            ),
            code(
                "rust",
                "Listing 2-4: Deterministic BLAKE3 binary Merkle root over ordered shard or stripe digests (crates/s3-fly-core/src/crypto.rs)",
                r"""pub fn merkle_root(hashes: &[String]) -> String {
    if hashes.is_empty() {
        return blake3_hex(b"");
    }
    let mut level: Vec<[u8; 32]> = hashes
        .iter()
        .map(|h| *blake3::hash(h.as_bytes()).as_bytes())
        .collect();
    while level.len() > 1 {
        let mut next = Vec::with_capacity(level.len().div_ceil(2));
        for pair in level.chunks(2) {
            let mut hasher = blake3::Hasher::new();
            hasher.update(&pair[0]);
            if pair.len() == 2 {
                hasher.update(&pair[1]);
            } else {
                hasher.update(&pair[0]);
            }
            next.push(*hasher.finalize().as_bytes());
        }
        level = next;
    }
    hex::encode(level[0])
}""",
            ),
            h2("Profile Economics: Overhead Ratio vs. Survival Margin"),
            p(
                "Not every hive has ten storage-eligible peers on day one. A "
                "developer testing locally in Docker might start with 5 containers "
                "(`RS(3, 2)`), a small home office might run 6 machines (`RS(4, 2)` "
                "`compact()`), a full family-and-witness colony runs 10 nodes "
                "(`RS(6, 4)` `eleven_nines()`), and a larger 12–14 node lab can "
                "squeeze storage overhead down to 1.50× or 1.40× using `RS(8, 4)` "
                "(`high_efficiency()`) or `RS(10, 4)`. Figure 2-3 and Table 2-1 "
                "compare all candidate profiles evaluated by S3-Hive's "
                "`recommend_profile` optimizer."
            ),
            fig(
                "assets/charts/chart_05_rs_profiles.png",
                "Figure 2-3: Storage overhead ratio vs. annual Markov durability across S3-Hive candidate erasure profiles.",
                "wide",
            ),
            table(
                "Table 2-1: Storage Overhead, Fault Tolerance, and Theoretical Markov Metrics Across Candidate Erasure Profiles (AFR = 2%, MTTR = 1 h, Host Uptime = 99%)",
                [
                    "Profile",
                    "Min Nodes (k+m)",
                    "Overhead (k+m)/k",
                    "Max Simultaneous Losses (m)",
                    "IID Markov Nines",
                    "Read Avail. Nines",
                ],
                [
                    ["3× Mirror (`RS(1,2)`)", "3", "3.00×", "2", "12.2", "6.00"],
                    ["`RS(2,1)`", "3", "1.50×", "1", "6.6", "3.53"],
                    ["`RS(3,2)` (Docker Lab)", "5", "1.67×", "2", "11.2", "5.01"],
                    ["`RS(4,2)` (`compact`)", "6", "1.50×", "2", "10.9", "4.71"],
                    ["`RS(6,3)`", "9", "1.50×", "3", "15.1", "5.92"],
                    ["**`RS(6,4)` (`eleven_nines` default)**", "**10**", "**1.67×**", "**4**", "**19.8**", "**7.62**"],
                    ["`RS(8,4)` (`high_efficiency`)", "12", "1.50×", "4", "19.3", "7.13"],
                    ["`RS(10,4)`", "14", "1.40×", "4", "18.9", "6.73"],
                ],
            ),
            warning(
                "Do Not Fall in Love With the Right-Hand Column Yet!",
                "Look at those intoxicating numbers in Figure 2-3 and Table 2-1: "
                "19.8 nines for `RS(6, 4)`! Even `RS(3, 2)` claims 11.2 nines! "
                "Before you celebrate, pause and ask a skeptical engineer's "
                "question: if you run all ten `RS(6, 4)` shards on ten mini-PCs "
                "plugged into the same basement surge protector, what is your "
                "*actual* annual probability of losing everything?\n\n"
                "Spoiler: it is nowhere near 10⁻¹⁹. It is closer to 10⁻²—barely "
                "two nines! In Chapter 3, we strip away the comforting fairy tale "
                "of independent failures and build S3-Hive's brutally honest "
                "durability and availability engine.",
            ),
        ],
    }


def _chapter_3() -> dict:
    return {
        "part": 1,
        "part_title": "Foundations of a Living Storage Organism",
        "number": 3,
        "title": "The Honest Math of Eleven Nines",
        "epigraph": (
            "All models are wrong, but some are useful.",
            "George E. P. Box, 1976",
        ),
        "summary": (
            "Eleven-nines durability claims routinely hide correlated outages "
            "and sleeping hardware behind idealized IID Markov equations. This "
            "chapter derives the exact continuous-time birth-death MTTDL formula "
            "and S3-Hive's log10-space floating-point safeguard, exposes the "
            "Sleeping Laptop Problem, walks through the exact Poisson-Binomial "
            "dynamic programming solver for heterogeneous fleets, and explains "
            "how correlated failure ceilings keep S3-Hive's SLA telemetry honest."
        ),
        "blocks": [
            h2("The Dirty Secret Behind Eleven-Nines Marketing"),
            p(
                "In storage engineering, \"eleven nines\" (`99.999999999%` annual "
                "durability) has become a cultural shibboleth. Translated into "
                "human odds, eleven nines means an annual probability of losing an "
                "object of at most 10⁻¹¹—if you store ten million family "
                "photos, you expect to lose at most one photo every ten thousand "
                "years. Almost every distributed filesystem README on the internet "
                "gleefully plugs `k` and `m` into a textbook Markov chain and "
                "prints `99.9999999999999%` on its dashboard."
            ),
            p(
                "There is just one catch: those textbook formulas silently assume "
                "**Independent and Identically Distributed (IID)** failures. They "
                "assume that when Drive A dies at 2:14 AM, Drive B sitting in the "
                "exact same closet has zero elevated probability of dying at 2:14 "
                "AM. In the physical world, failures love company. Drives bought "
                "in the same manufacturing batch share identical firmware bugs and "
                "thermal wear-out curves; machines plugged into the same residential "
                "breaker share lightning surges and house fires; peers sharing the "
                "same home ISP drop offline together when a backhoe slices the "
                "fiber trunk down the street; and laptops owned by the same family "
                "go to sleep together at midnight."
            ),
            p(
                "S3-Hive refuses to lie to its users. Inside "
                "`crates/s3-fly-core/src/durability.rs`, every `DurabilityReport` "
                "computes **two** distinct durability numbers side by side: "
                "`durability_nines` (the theoretical IID Markov upper bound) and "
                "`effective_durability_nines` (the realistic correlated-failure "
                "figure penalized by physical zone count, hardware age, and sleep "
                "churn), accompanied by a blunt `quorum_warning` whenever the "
                "cluster's physical topology cannot back up its algebra. To "
                "understand why the realistic engine matters, let us first derive "
                "the exact Markov model—and uncover a subtle IEEE-754 bug it avoids."
            ),
            h2("Deriving the Continuous-Time Markov Birth-Death MTTDL Model"),
            p(
                "Consider a single stripe encoded with `RS(k, m)` across *n* = *k* + *m* "
                "independent failure domains. At any moment, the stripe occupies "
                "one of *m* + 2 health states labeled by the number of currently "
                "missing shards: State `0` (all *n* shards healthy), State `1` (one "
                "shard lost, *n* − 1 healthy), continuing up to State `m` (*m* "
                "shards lost, barely clinging to the *k*-shard survival threshold), "
                "and finally State `m + 1`—the **absorbing data-loss state** where "
                "fewer than *k* shards remain and reconstruction becomes "
                "mathematically impossible."
            ),
            p(
                "Transitions move rightward when a surviving shard fails and "
                "leftward when S3-Hive's Macrophage self-healer reconstructs a "
                "missing shard onto a healthy peer. If each drive suffers an Annual "
                "Failure Rate AFR (e.g. `0.02` = 2% per year across "
                "8,760 hours), the per-shard hourly failure hazard rate is "
                "λ = AFR / 8760. From State *i*, any of the "
                "*n* − *i* surviving shards can fail next, so the rightward transition "
                "rate is (*n* − *i*)λ. Meanwhile, if the Macrophage repairs a "
                "lost shard in Mean Time To Repair MTTR hours, the "
                "leftward healing rate is μ = 1 / MTTR."
            ),
            p(
                "In any healthy storage swarm, repair is vastly faster than disk "
                "death (μ ≫ *n*λ—roughly five orders of magnitude "
                "faster at 1-hour repair and 2% AFR). Under that standard "
                "birth-death separation of timescales, the Mean Time To Data Loss "
                "(MTTDL) in hours is given by the product of ratios across the "
                "*m* + 1 rightward steps against the *m* intervening repair steps:"
            ),
            eq(
                "MTTDL<sub>hours</sub> &nbsp;&approx;&nbsp; "
                "<em>&mu;</em><sup><em>m</em></sup> &thinsp;/&thinsp; "
                "(&thinsp;<em>&lambda;</em><sup><em>m</em>+1</sup> &middot; "
                "&prod;<sub><em>i</em>=0..<em>m</em></sub> (<em>n</em> &minus; <em>i</em>)&thinsp;)"
                "<br/>"
                "MTTDL<sub>years</sub> = MTTDL<sub>hours</sub> / 8760"
                "&nbsp;&nbsp;,&nbsp;&nbsp;&nbsp;&nbsp;"
                "<em>P</em><sub>loss</sub>(1 yr) = 1 &minus; <em>e</em><sup>&minus;1 / MTTDL<sub>years</sub></sup> "
                "&approx; 1 / MTTDL<sub>years</sub>",
                "Continuous-time Markov birth-death MTTDL equation for RS(k, m) with n = k + m, λ = AFR / 8760, and μ = 1 / MTTR.",
            ),
            p(
                "Look closely at the exponents in that formula—they reveal the "
                "single most important lever in all of storage reliability. "
                "Adding **one extra parity shard** (*m* → *m* + 1) multiplies "
                "MTTDL by roughly μ / (*k*λ) ≈ 70,000×—"
                "adding nearly **4.8 full nines** of durability at a single stroke! "
                "Conversely, letting repair slow down by 10× (raising MTTR from "
                "1 hour to 10 hours) slashes μᵐ by 10ᵐ—wiping out **four "
                "entire nines** (*m* = 4) on `RS(6, 4)` without a single extra disk failing!"
            ),
            h3("The Log10-Space Arithmetic Trick That Defeats IEEE-754 Underflow"),
            p(
                "If you transcribe the MTTDL equation directly into naive "
                "floating-point Rust—computing `mu.powi(m) / (lambda.powi(m + 1) "
                "* falling_factorial)` followed by `1.0 - (-1.0 / mttdl_years).exp()`—"
                "your code will silently produce **infinity (`inf`) or `NaN`** the "
                "moment durability passes roughly 15.9 nines! Listing 3-1 shows "
                "how `compute_durability_report` in "
                "`crates/s3-fly-core/src/durability.rs` eliminates every overflow, "
                "underflow, and catastrophic-cancellation bug by staying in "
                "**base-10 logarithmic space**."
            ),
            code(
                "rust",
                "Listing 3-1: Log10-space Markov MTTDL and binomial availability solver preventing f64 cancellation past 15 nines (crates/s3-fly-core/src/durability.rs)",
                r"""pub fn compute_durability_report(
    profile: ErasureProfile,
    annual_failure_rate: f64,
    mttr_hours: f64,
    single_node_availability: f64,
) -> DurabilityReport {
    let n = profile.total_shards();
    let m = profile.parity_shards;
    let hours_per_year = 8760.0_f64;

    let afr = annual_failure_rate.clamp(1e-6, 0.99);
    let mttr = mttr_hours.clamp(0.01, 720.0);
    let node_avail = single_node_availability.clamp(0.5, 0.999999);

    let lambda = afr / hours_per_year;
    let mu = 1.0 / mttr;

    // Falling factorial: n * (n - 1) * ... * (n - m)
    let mut falling_factorial = 1.0_f64;
    for i in 0..=m {
        falling_factorial *= (n.saturating_sub(i)).max(1) as f64;
    }

    // Compute in log10 space to prevent f64 overflow/underflow at 15+ nines!
    let log10_mttdl_hours = (m as f64) * mu.log10()
        - ((m + 1) as f64) * lambda.log10()
        - falling_factorial.log10();

    let log10_mttdl_years = log10_mttdl_hours - hours_per_year.log10();
    let mttdl_years = 10.0_f64.powf(log10_mttdl_years.min(300.0));

    // P(loss in 1 year) = 1 - exp(-1 / MTTDL_years) ~= 1 / MTTDL_years for large MTTDL
    let annual_loss_probability = if log10_mttdl_years > 6.0 {
        10.0_f64.powf(-log10_mttdl_years)
    } else {
        1.0 - (-1.0 / mttdl_years).exp()
    }
    .clamp(1e-30, 1.0);

    let durability_nines = -annual_loss_probability.log10();
    let durability_percent = (1.0 - annual_loss_probability) * 100.0;

    // Binomial unavailability: P(more than m hosts unavailable simultaneously)
    let q = 1.0 - node_avail;
    let mut unavail_prob = 0.0_f64;
    for failed in (m + 1)..=n {
        unavail_prob +=
            binomial(n, failed) * q.powi(failed as i32) * node_avail.powi((n - failed) as i32);
    }
    let unavail_prob = unavail_prob.clamp(1e-30, 1.0);
    let availability_nines = -unavail_prob.log10();
    // ...
}""",
            ),
            clever(
                "Why 1.0 - exp(-x) Explodes Past 15.95 Nines in IEEE-754 f64",
                "An IEEE-754 64-bit float (`f64`) stores 53 bits of significand—"
                "equivalent to log₁₀(2⁵³) ≈ 15.95 decimal digits of "
                "precision. When MTTDL_years = 6.09 × 10¹⁹ "
                "(as happens for `RS(6, 4)` at 1 h repair!), *x* = 1 / MTTDL "
                "≈ 1.64 × 10⁻²⁰ is ten thousand times smaller than "
                "machine epsilon (2.22 × 10⁻¹⁶).\n\n"
                "Consequently, `(-x).exp()` rounds straight to exact `1.0`, "
                "`1.0 - 1.0` returns `0.0`, and `-0.0_f64.log10()` produces `inf`! "
                "By turning products and powers into log10 additions and switching "
                "to the first-order Taylor identity 1 − e⁻ˣ ≈ *x* = "
                "10^(−log₁₀(MTTDL)) whenever `log10_mttdl_years > 6.0` "
                "(relative error < 5 × 10⁻⁷!), S3-Hive computes accurate "
                "durability nines smoothly all the way to 30 nines without a single "
                "overflow or loss of precision.",
            ),
            h2("Worked Numerical Proof: RS(6, 4) Durability and Read Availability"),
            p(
                "Let us plug S3-Hive's baseline test parameters—`RS(6, 4)` (`n = 10`, "
                "`k = 6`, `m = 4`), `AFR = 0.02` (2%/yr), `MTTR = 1.0 h`, and "
                "`single_node_availability = 0.99`—directly into Listing 3-1 and "
                "verify every single digit by hand:"
            ),
            bullets(
                [
                    "**Step 1 — Failure & Repair Rates:** "
                    "λ = 0.02 / 8760 = 2.2831 × 10⁻⁶ hr⁻¹, "
                    "so log₁₀(λ) = −5.64147. Repair rate μ = 1 / 1.0 = "
                    "1.0 hr⁻¹, so log₁₀(μ) = 0.0.",
                    "**Step 2 — Falling Factorial:** "
                    "∏(10 − *i*) for *i* = 0..4 equals 10 × 9 × 8 × 7 × 6 = "
                    "30,240, so log₁₀(30,240) = 4.48058.",
                    "**Step 3 — Log10 MTTDL in Hours and Years:** "
                    "log₁₀(MTTDL_hours) = 4(0.0) − 5(−5.64147) "
                    "− 4.48058 = 28.20737 − 4.48058 = 23.72679. Subtracting "
                    "log₁₀(8760) = 3.94250 yields "
                    "log₁₀(MTTDL_years) = **19.784**, or "
                    "MTTDL ≈ 6.09 × 10¹⁹ years (**19.8 IID nines** "
                    "at continuous 1-hour repair, matching Figure 2-3!).",
                    "**Step 4 — Sensitivity to Realistic Repair Delay:** "
                    "Notice how rapidly the idealized 1-hour figure moves once consumer "
                    "reality enters. If a sleeping laptop fleet stretches repair MTTR "
                    "to **9.3 hours** (a single night's sleep!), 4 · log₁₀(9.3) "
                    "= 3.87 nines evaporate immediately: 19.78 − 3.87 = **15.9** "
                    "IID nines (the exact same ~15.9-nine benchmark arises at 4% "
                    "consumer AFR with 4-hour repair). Even with that overnight "
                    "penalty, `RS(6, 4)` leaves nearly five full orders of magnitude "
                    "of safety margin above the 11-nines SLA.",
                    "**Step 5 — Binomial Read Availability on 99% Commodity Hosts:** "
                    "A read fails only if *more than* *m* = 4 hosts are down "
                    "simultaneously (*f* ∈ {5, 6, 7, 8, 9, 10}). With *q* = 0.01 "
                    "and *p* = 0.99, the leading term *f* = 5 is "
                    "C(10, 5) · (0.01)⁵ · (0.99)⁵ = 252 × 10⁻¹⁰ × "
                    "0.95099 = 2.3965 × 10⁻⁸. Summing *f* = 6..10 adds "
                    "2.03 × 10⁻¹⁰, giving *P*(unavail) = 2.4168 "
                    "× 10⁻⁸ — an extraordinary **7.62 nines of read "
                    "availability** (`99.99999758%`, or under 0.8 seconds of expected "
                    "unavailability per year) built purely from 99%-uptime machines!",
                ]
            ),
            p(
                "S3-Hive's `recommend_profile` function runs this exact solver "
                "across ten candidate profiles—from `RS(10, 4)` down to `RS(1, 1)`—"
                "filtering out any configuration wider than `cluster_nodes` and "
                "returning the **lowest storage overhead** profile that clears both "
                "the 11-nines durability floor and the 4-nines availability floor."
            ),
            h2("Shattering the Illusion: Sleeping Laptops and Correlated Domains"),
            p(
                "Now let us leave the clean room of identical 99% servers and walk "
                "into a real family's living room. Real personal storage fleets "
                "break the IID Markov assumptions in **three simultaneous ways**:"
            ),
            bullets(
                [
                    "**1. The Sleeping Laptop Problem:** A MacBook Pro does not "
                    "maintain 99% uptime—its owner closes the lid every evening, "
                    "carries it to coffee shops, and puts it in Airplane Mode on "
                    "flights. In `DeviceProfile::preset` (`device.rs`), a `MacLaptop` "
                    "carries a realistic `uptime_score = 0.72` (online ~17.3 hours/day). "
                    "Plug ten sleeping MacBooks (`p = 0.72`) into `RS(6, 4)` and the "
                    "probability that 5 or more laptops are asleep at the same moment "
                    "skyrockets to **11.81%**! Read availability crashes from 7.62 "
                    "nines to **0.93 nines (88.19%)**—meaning more than one in nine "
                    "reads fail with HTTP `503 QuorumUnavailable`!",
                    "**2. Sleep-Stalled Self-Healing:** When peers are asleep for a "
                    "third of the day, the Macrophage cannot immediately fetch missing "
                    "shards or push replacements. `compute_realistic_durability_report` "
                    "therefore inflates repair time inversely with fleet uptime: "
                    "`effective_mttr = (mttr_hours / avg_uptime.max(0.35)).clamp(0.25, 720.0)`.",
                    "**3. Correlated Physical Failure Domains:** Place all ten hosts "
                    "inside one apartment (one `zone` = `distinct_failure_domains == 1`), "
                    "and a single power surge, burst pipe, or burglary destroys all "
                    "ten shards in one synchronized event. No amount of Reed-Solomon "
                    "parity in the universe can rescue ten shards buried under the "
                    "same collapsed roof!",
                ]
            ),
            h3("Exact Poisson-Binomial Dynamic Programming for Heterogeneous Fleets"),
            p(
                "Suppose your family builds a realistic 10-node hive mixing "
                "always-on anchors with laptops: **2 Cloud Witnesses** (`0.999` "
                "uptime each), **2 Mac Studios** (`0.99` each), **2 Home NAS boxes** "
                "(`0.99` each), and **4 MacBook Pros** (`0.72` each). If you take "
                "the lazy shortcut of averaging their uptimes (`avg_uptime = 0.8838`) "
                "and plugging `0.8838` into the homogeneous binomial formula, you "
                "get a completely wrong answer!"
            ),
            p(
                "Why? Because the homogeneous binomial formula spreads the laptops' "
                "28% sleep probability thinly across *all ten* machines—pretending "
                "your always-on Cloud Witness goes to sleep 11.6% of the time! In "
                "reality, even if **all four MacBooks** are closed in backpacks at "
                "3 AM simultaneously, the six always-on anchors (`0.999` and `0.99`) "
                "still form a complete `k = 6` read quorum on their own! To fail "
                "quorum, at least one of those six always-on anchors must *also* go "
                "down while four laptops are asleep."
            ),
            p(
                "S3-Hive computes the **exact** probability distribution of offline "
                "hosts across any arbitrary heterogeneous mix using an elegant "
                "O(*n*²) **Poisson-Binomial dynamic programming** loop. Let "
                "`dp[f]` denote the probability that exactly `f` of the machines "
                "processed so far are offline. Start with `dp[0] = 1.0`. For each "
                "storage-eligible host with uptime probability `up` (and offline "
                "probability `down = 1.0 - up`), update `dp` in reverse index order "
                "(`f = active_n` down to `1`) so every transition happens cleanly "
                "in place with O(*n*) memory:"
            ),
            eq(
                "<em>dp</em>[<em>f</em>] &nbsp;&larr;&nbsp; "
                "<em>dp</em>[<em>f</em>] &middot; <em>p</em><sub><em>i</em></sub> "
                "&nbsp;+&nbsp; "
                "<em>dp</em>[<em>f</em> &minus; 1] &middot; (1 &minus; <em>p</em><sub><em>i</em></sub>)"
                "&nbsp;&nbsp;&nbsp;&nbsp;(for <em>f</em> = <em>n</em>, <em>n</em>&minus;1, &hellip;, 1)"
                "<br/>"
                "<em>P</em>(quorum unavailable) &nbsp;=&nbsp; "
                "&sum;<sub><em>f</em> = (<em>n</em>&minus;<em>k</em>)+1..<em>n</em></sub> <em>dp</em>[<em>f</em>]",
                "Exact in-place Poisson-Binomial DP across heterogeneous device uptimes p₁, …, pₙ. Reverse iteration avoids allocating a second array.",
            ),
            p(
                "Table 3-1 shows the dramatic real-world difference on our 10-node "
                "family hive. Where naive homogeneous averaging pessimistically "
                "claims **2.49 nines** (`99.68%`), exact Poisson-Binomial DP "
                "reveals **3.53 nines** (`99.970%`)—more than an order of "
                "magnitude lower unavailability—and quantitatively proves why "
                "anchoring a laptop swarm with always-on desktops, a NAS, and a "
                "Cloud Witness transforms everyday usability."
            ),
            table(
                "Table 3-1: Homogeneous Binomial vs. Exact Poisson-Binomial Read Availability for RS(6, 4)",
                [
                    "10-Node Fleet Composition",
                    "Mean Uptime",
                    "Naive Homogeneous Binomial",
                    "Exact Poisson-Binomial DP",
                    "Operational Takeaway",
                ],
                [
                    [
                        "10 Always-On Hosts (99% each)",
                        "99.0%",
                        "2.42 × 10⁻⁸ (7.62 nines)",
                        "2.42 × 10⁻⁸ (7.62 nines)",
                        "Identical when fleet is homogeneous; < 1 sec/yr downtime.",
                    ],
                    [
                        "10 Sleeping MacBooks (72% each)",
                        "72.0%",
                        "0.1181 (0.93 nines · 88.2%)",
                        "0.1181 (0.93 nines · 88.2%)",
                        "Unusable 24/7 read quorum; triggers `quorum_warning`!",
                    ],
                    [
                        "Mixed Family Hive: 2 Witnesses (99.9%) + 2 Mac Studios (99%) + 2 NAS (99%) + 4 MacBooks (72%)",
                        "88.4%",
                        "3.22 × 10⁻³ (2.49 nines · 99.68%)",
                        "**2.98 × 10⁻⁴ (3.53 nines · 99.97%)**",
                        "6 always-on anchors mask all 4 sleeping laptops; >10× more accurate than naive averaging!",
                    ],
                ],
            ),
            h3("Correlated Failure Ceilings and Actionable Quorum Warnings"),
            p(
                "Even after solving heterogeneous availability with Poisson-Binomial "
                "DP, S3-Hive still refuses to report 15–19 nines of durability "
                "unless the colony's physical failure domains actually earn it. "
                "Inspired by the Tahoe-LAFS correlated-failure model, "
                "`compute_realistic_durability_report` (Listing 3-2) counts "
                "`distinct_failure_domains`—the cardinality of unique `node.zone` "
                "labels among `storage_eligible` hosts—and imposes an inescapable "
                "`correlated_loss_floor`."
            ),
            code(
                "rust",
                "Listing 3-2: Exact Poisson-Binomial DP, correlated failure-domain floors, and honest quorum warnings (crates/s3-fly-core/src/durability.rs)",
                r"""// Realistic repair time slows down when nodes sleep part of the day
let effective_mttr = (mttr_hours / avg_uptime.max(0.35)).clamp(0.25, 720.0);
let mut base = compute_durability_report(profile, avg_afr, effective_mttr, avg_uptime);

// Exact Poisson-Binomial heterogeneous availability across the top `n = k + m` storage-eligible hosts
let total_needed = profile.total_shards().max(1);
if eligible_count >= profile.data_shards {
    let mut sorted_up: Vec<f64> = eligible
        .iter()
        .map(|n| n.device_profile.uptime_score.clamp(0.25, 0.9999))
        .collect();
    sorted_up.sort_by(|a, b| b.total_cmp(a));
    let active_n = sorted_up.len().min(total_needed);
    let fleet_slice = &sorted_up[..active_n];
    let mut dp = vec![0.0_f64; active_n + 1];
    dp[0] = 1.0;
    for &up in fleet_slice {
        let down = 1.0 - up;
        for f in (1..=active_n).rev() {
            dp[f] = dp[f] * up + dp[f - 1] * down;
        }
        dp[0] *= up;
    }
    let max_tolerable_down = active_n.saturating_sub(profile.data_shards);
    let unavail_prob: f64 = dp
        .iter()
        .skip(max_tolerable_down + 1)
        .sum::<f64>()
        .clamp(1e-30, 1.0);
    base.availability_nines = -unavail_prob.log10();
    base.availability_percent = (1.0 - unavail_prob) * 100.0;
    base.meets_four_nines_availability = base.availability_nines >= 4.0;
}

let domain_coverage = (distinct_domains as f64 / total_needed as f64).clamp(0.15, 1.0);
let correlated_loss_floor = if distinct_domains <= 1 {
    1e-2 // Single site/machine: fire/theft/power failure dominates (~2 nines max!)
} else if distinct_domains == 2 {
    1e-4 // Two sites: ~4 nines realistic ceiling
} else if distinct_domains < profile.data_shards {
    1e-5
} else {
    10.0_f64.powf(-(base.durability_nines * (0.65 + 0.35 * domain_coverage)).min(12.5))
};

let realistic_loss = base.annual_loss_probability.max(correlated_loss_floor);
let effective_nines = (-realistic_loss.log10()).min(base.durability_nines);""",
            ),
            p(
                "Figure 3-1 visualizes this gap between comforting theory and "
                "physical reality across 1 to 10 distinct zones. On a single site "
                "(`distinct_domains == 1`), effective durability hits a hard brick "
                "wall at **2.0 nines** (1% annual catastrophic site risk), no "
                "matter how many parity shards you compute. Adding a second site "
                "(e.g., a parent's house across town or one offsite Cloud Witness) "
                "doubles the ceiling to **4.0 nines**. Once you cross the "
                "quorum-diversity threshold (`distinct_domains >= k = 6`) by "
                "combining multi-site peers with offsite encrypted Cloud Witnesses, "
                "effective durability leaps past the **11-nines SLA target**—while "
                "still capping honestly at **12.5 nines** to acknowledge that "
                "shared software bugs and human operator mistakes can never be "
                "driven to zero by disk parity alone."
            ),
            fig(
                "assets/charts/chart_01_durability_reality.png",
                "Figure 3-1: Theoretical IID Markov durability (15.9 nines) versus S3-Hive's honest correlated-failure effective durability across 1 to 10 failure zones.",
                "wide",
            ),
            table(
                "Table 3-2: Correlated Failure Floors and Actionable Quorum Warnings in compute_realistic_durability_report",
                [
                    "Topology Condition",
                    "Correlated Loss Floor",
                    "Effective Durability Ceiling",
                    "Exact User-Facing `quorum_warning`",
                ],
                [
                    [
                        "`eligible_count < k`",
                        "Quorum broken",
                        "Writes & reads blocked",
                        "\"Only N storage-eligible host(s) online (need k for RS(k,m) quorum) — add a Mac, NAS, or Cloud Witness\"",
                    ],
                    [
                        "`distinct_domains <= 1`",
                        "`1e-2` (1%/yr)",
                        "**2.0 nines**",
                        "\"All shards share 1 failure domain — correlated site/disk loss caps real durability near ~2 nines; add an offsite peer or Cloud Witness\"",
                    ],
                    [
                        "`distinct_domains == 2`",
                        "`1e-4` (0.01%/yr)",
                        "**4.0 nines**",
                        "\"Only 2/10 distinct failure domains — co-located hosts share correlated outage risk\"",
                    ],
                    [
                        "`3 <= distinct_domains < k`",
                        "`1e-5` (0.001%/yr)",
                        "**5.0 nines**",
                        "\"Only Z/10 distinct failure domains — co-located hosts share correlated outage risk\"",
                    ],
                    [
                        "`distinct_domains >= k` & `avg_uptime < 0.85`",
                        "Scaled to `min(12.5)`",
                        "**11.0 – 12.5 nines**",
                        "\"Fleet average uptime is XX% (sleeping laptops) — add an always-on NAS or Cloud Witness for 24/7 read quorum\"",
                    ],
                    [
                        "`distinct_domains >= k + m` & `avg_uptime >= 0.85`",
                        "Scaled to `min(12.5)`",
                        "**12.5 nines (Healthy)**",
                        "`None` — Full multi-zone eleven-nines durability achieved!",
                    ],
                ],
            ),
            warning(
                "Never Trust a Storage System That Hides Its Failure Domains",
                "Notice the unit test `realistic_durability_penalizes_single_failure_domain_and_warns_honestly` "
                "at the bottom of `durability.rs`: five Mac Desktops all placed in "
                "zone `\"same-house\"` are forced down to `effective_durability_nines <= 2.1` "
                "with a mandatory `quorum_warning`, while five nodes spread across "
                "five distinct zones immediately climb above 9 nines (and 10 zones "
                "clear 12.5 nines).\n\n"
                "Honesty in telemetry is a safety feature: a flashing warning that "
                "convinces a user to attach a $2/month Backblaze B2 encrypted "
                "witness saves infinitely more real photos than a dishonest green "
                "badge boasting 19 nines on a single shelf.",
            ),
            p(
                "Up to this point, our math has assumed that once a peer accepts a "
                "shard and acknowledges `200 OK`, those bytes actually survive a "
                "sudden power loss on that peer's own SSD. In real operating "
                "systems, however, `write()` lies constantly—caching dirty pages "
                "in volatile RAM for seconds while promising callers everything is "
                "fine. Chapter 4 descends directly into the local persistence "
                "engine to examine how S3-Hive survives abrupt power loss, scales "
                "ACID metadata in `redb`, streams multi-gigabyte uploads without "
                "OOM, and reclaims dead shards safely."
            ),
        ],
    }


def _chapter_4() -> dict:
    return {
        "part": 1,
        "part_title": "Foundations of a Living Storage Organism",
        "number": 4,
        "title": "Crash-Safe Disks, ACID redb, and Zero-Waste Garbage Collection",
        "epigraph": (
            "A transaction is a transformation of state which has the properties "
            "of atomicity (all or nothing), durability (effects survive failures) "
            "and consistency (a correct transformation).",
            "Jim Gray, The Transaction Concept, 1981",
        ),
        "summary": (
            "Even the strongest Reed-Solomon mathematics collapses if local "
            "disks silently truncate shards on power loss or metadata commits "
            "corrupt on crash. This chapter dissects S3-Hive's local persistence "
            "layer: atomic temp-fsync-rename writes with 65,536-bucket hex "
            "fanout, hard AtomicU64 quotas, embedded ACID redb B-trees, "
            "zero-OOM streaming multipart assembly, Hybrid Logical Clocks with "
            "Merkle delta gossip, the adaptive HotCache, and grace-windowed "
            "mark-and-sweep orphan garbage collection."
        ),
        "blocks": [
            h2("The Silent Killer: Why std::fs::write Destroys Data on Power Loss"),
            p(
                "Ask a junior developer to save a 699 KiB shard to disk in Rust "
                "and they will reach reflexively for `std::fs::write(&target, data)?`. "
                "On a sunny afternoon with a clean exit, it works every single "
                "time. Now pull the power cord out of a Mac mini four milliseconds "
                "after `std::fs::write` returns `Ok(())`."
            ),
            p(
                "Modern filesystems—Apple's APFS, Linux ext4, XFS, and Windows "
                "NTFS—aggressively reorder metadata updates and data-block flushes "
                "inside the OS page cache to maximize throughput. Calling "
                "`std::fs::write` opens the target path with `O_CREAT | O_TRUNC`, "
                "copies bytes into kernel RAM, and closes the file descriptor "
                "*without* forcing the SSD controller to flush volatile DRAM caches "
                "to NAND flash. If power vanishes before writeback finishes, your "
                "rebooted node wakes up to find one of two silent horrors: either "
                "a **0-byte truncated file** (the directory entry and inode were "
                "journaled before the data extents landed) or a **torn half-written "
                "shard** whose trailing sectors contain stale garbage!"
            ),
            p(
                "S3-Hive bans bare `std::fs::write` on every durability-critical "
                "data path. Inside `crates/s3-fly-storage/src/shard_store.rs`, "
                "`DiskShardStore::put_shard` enforces a strict four-stage POSIX "
                "crash-safety protocol: verify cryptographic identity before "
                "allocating a single byte, deduplicate idempotently, enforce hard "
                "disk quotas via lock-free atomics, and commit through "
                "**`temp -> write_all -> sync_all -> atomic rename`**."
            ),
            code(
                "rust",
                "Listing 4-1: Two-level hex prefix fanout, BLAKE3 write verification, hard AtomicU64 quota (HTTP 507), and crash-safe atomic persistence (crates/s3-fly-storage/src/shard_store.rs)",
                r"""fn shard_path(&self, hash: &str) -> Result<PathBuf> {
    if hash.len() < 8 || !hash.chars().all(|c| c.is_ascii_hexdigit()) {
        return Err(S3FlyError::InvalidArgument(format!(
            "invalid shard hash '{hash}'"
        )));
    }
    Ok(self
        .root
        .join("shards")
        .join(&hash[0..2])
        .join(&hash[2..4])
        .join(format!("{hash}.shard")))
}

/// Atomically persist a shard, enforce disk quota, and verify its BLAKE3 hash matches `expected_hash`.
pub fn put_shard(&self, expected_hash: &str, data: &[u8]) -> Result<()> {
    let actual = blake3_hex(data);
    if actual != expected_hash {
        return Err(S3FlyError::DataCorrupted(format!(
            "shard hash mismatch on write: expected {expected_hash}, got {actual}"
        )));
    }

    let target = self.shard_path(expected_hash)?;
    if target.exists() {
        return Ok(());
    }

    let quota = self.quota_bytes.load(Ordering::Relaxed);
    let cur_bytes = self.cached_bytes.load(Ordering::Relaxed);
    if quota > 0 && cur_bytes.saturating_add(data.len() as u64) > quota {
        return Err(S3FlyError::InsufficientStorage(format!(
            "disk quota exceeded ({} + {} > {} bytes)",
            cur_bytes, data.len(), quota
        )));
    }

    if let Some(parent) = target.parent() {
        fs::create_dir_all(parent)?;
    }

    let tmp_path = self.root.join("tmp").join(format!("{}.tmp", Uuid::new_v4()));
    {
        let mut file = File::create(&tmp_path)?;
        file.write_all(data)?;
        file.sync_all()?;
    }
    fs::rename(&tmp_path, &target)?;
    self.cached_bytes.fetch_add(data.len() as u64, Ordering::Relaxed);
    self.cached_shards.fetch_add(1, Ordering::Relaxed);
    Ok(())
}""",
            ),
            warning(
                "Why tmp/ Must Live Inside the Same Mount Point as shards/",
                "On Unix and macOS, `rename(2)` is guaranteed atomic *only* when "
                "source and destination reside on the same filesystem volume. If "
                "you write temporary files to `/tmp` (often a RAM-backed `tmpfs` "
                "or separate root partition) and rename them onto an external USB "
                "or NAS mount, the OS rejects the rename with `EXDEV` (cross-device "
                "link), forcing a non-atomic copy that destroys crash safety!\n\n"
                "`DiskShardStore::open` therefore creates `root/tmp` right beside "
                "`root/shards` on the exact same volume. And calling "
                "`file.sync_all()?` *before* `fs::rename` guarantees the target "
                "path either points to the complete, BLAKE3-verified shard or does "
                "not exist at all—never a torn half-file. Any leftover `.tmp` file "
                "from an abrupt crash is completely invisible to shard lookups.",
            ),
            h2("Content-Addressed Layout, Quotas, and Deliberate Unverified Reads"),
            p(
                "Look closely at four subtle systems-engineering choices packed "
                "into Listing 4-1 and its surrounding methods in `shard_store.rs`:"
            ),
            bullets(
                [
                    "**2-Level Hex Prefix Fanout (65,536 Leaf Directories):** "
                    "Storing two million `.shard` files inside a single flat folder "
                    "turns `open()`, `stat()`, and directory scans into sluggish "
                    "B-tree thrashing on APFS and ext4 (and freezes macOS Finder). "
                    "By sharding along the first four hex characters of the uniformly "
                    "distributed BLAKE3 digest—`shards/<h[0..2]>/<h[2..4]>/<hash>.shard`—"
                    "S3-Hive spreads shards evenly across 256 × 256 = 65,536 "
                    "leaf directories. Even at 2,000,000 shards on one host, each leaf "
                    "directory holds only **~30 files**, preserving crisp O(1) "
                    "filesystem lookups. Simultaneously, validating "
                    "`hash.len() >= 8 && hash.chars().all(|c| c.is_ascii_hexdigit())` "
                    "makes directory-traversal attacks like `../../etc/passwd` "
                    "structurally impossible.",
                    "**Idempotent Content-Addressed Deduplication:** Because every "
                    "shard is named strictly by its 256-bit BLAKE3 content hash, line "
                    "84 (`if target.exists() { return Ok(()); }`) turns duplicate "
                    "writes, network retry storms, and identical zero-padded chunks "
                    "into instant, zero-I/O no-ops.",
                    "**Lock-Free Hard Disk Quota (HTTP 507):** Personal devices cannot "
                    "let a friend's 4K backup fill a MacBook's boot SSD to 100% and "
                    "brick macOS! `DiskShardStore` maintains `quota_bytes`, "
                    "`cached_bytes`, and `cached_shards` as lock-free `AtomicU64` / "
                    "`AtomicUsize` counters initialized once at boot via "
                    "`scan_disk_stats()`. The instant `cur_bytes + data.len() > quota`, "
                    "`put_shard` refuses the write with `S3FlyError::InsufficientStorage`, "
                    "which `s3-fly-core/src/error.rs` maps cleanly to **HTTP `507 "
                    "Insufficient Storage`** (`<Code>QuotaExceeded</Code>`), while "
                    "`NodeInfo::is_storage_eligible()` automatically routes future "
                    "writes away from the full peer.",
                    "**Deliberate Unverified Raw Reads (`get_shard_raw`):** "
                    "This is one of S3-Hive's cleverest design seams—let us inspect "
                    "it closely.",
                ]
            ),
            clever(
                "Why get_shard_raw Deliberately Skips BLAKE3 Verification",
                "Notice that `DiskShardStore` exposes *two* read methods: "
                "`get_shard_verified` (which checks `blake3_hex(&bytes) == hash` "
                "locally) and `get_shard_raw` (which returns the raw on-disk bytes "
                "unchecked—and is the exact method served over `/_peer/shard/{hash}`!).\n\n"
                "Why on earth would a peer serve unverified bytes? Because in a "
                "Byzantine swarm, **a remote peer's own integrity check can never "
                "be trusted—and returning an opaque HTTP 500 hides silent bit-rot "
                "behind the same error code as a transient socket timeout!** By "
                "handing raw bytes back to the requesting `HiveOrganism`, the "
                "caller's BLAKE3 verification catches silent disk rot or malicious "
                "tampering red-handed, deducts `-0.35` trust inside "
                "`ImmuneSystem::record_corrupted_shard`, bypasses the bad shard "
                "via Reed-Solomon quorum, and dispatches Macrophage "
                "`overwrite_healed_shard` (using atomic `.heal` temp-fsync-rename) "
                "to surgically repair the rotting disk! You can even test this "
                "live via `DiskShardStore::inject_bit_rot`, which flips bytes `0` "
                "(`^= 0xFF`) and `len / 2` (`^= 0xA5`) directly on disk.",
            ),
            h2("From catalog.json to ACID redb and Zero-OOM Streaming Multipart"),
            p(
                "Early prototypes of S3-Hive persisted bucket and object metadata "
                "by serializing the entire `CatalogSnapshot` to a single file named "
                "`catalog.json` on every write. That design is charming for fifty "
                "test objects—and completely untenable at fifty thousand objects. "
                "When your catalog holds 100,000 versioned objects across 4 MiB "
                "stripes, rewriting a 60 MiB JSON blob on every `PutObject` causes "
                "massive O(*N*) SSD write amplification, burns CPU inside "
                "`serde_json`, and stalls concurrent writers behind a global file "
                "lock."
            ),
            p(
                "Production S3-Hive replaced `catalog.json` with **`redb`** (`2.4`)—"
                "a pure-Rust, zero-C-dependency, embedded ACID transactional "
                "Copy-on-Write B-tree database stored at `catalog/catalog.redb`. "
                "Because `redb` uses Copy-on-Write B-tree pages with atomic root-"
                "pointer swaps and `fsync`, a mid-commit power outage can never "
                "corrupt the catalog: on reboot, `redb` opens cleanly at the exact "
                "last committed transaction. Better yet, `MetadataStore::open` "
                "includes transparent one-time migration: if `catalog.redb` is "
                "empty and a legacy `catalog.json` exists, it ingests the entire "
                "legacy snapshot inside a single ACID write transaction and renames "
                "the old file to `catalog.json.migrated`."
            ),
            p(
                "Inside `crates/s3-fly-storage/src/metadata.rs`, the database is "
                "structured into three lean, typed tables:"
            ),
            bullets(
                [
                    "**`BUCKETS_TABLE` (`TableDefinition<&str, &[u8]>`):** Maps each "
                    "bucket name to its serialized `BucketConfig` (erasure profile, "
                    "versioning, encryption, lifecycle rules, CORS, ransomware shield, "
                    "and `StorageVisibility` lane).",
                    "**`OBJECTS_TABLE` (`TableDefinition<&str, &[u8]>`):** Maps a "
                    "composite key `\"{bucket}\\0{key}\"` (delimited by an ASCII NUL "
                    "byte `\\0`, which is forbidden in bucket names so bucket/key "
                    "boundaries can never collide regardless of slashes!) to the "
                    "HLC-ordered `Vec<ObjectMetadata>` version stack for that key. "
                    "Mutating one object updates **one B-tree row** in O(log *N*) "
                    "instead of rewriting the entire catalog!",
                    "**`MULTIPART_TABLE` (`TableDefinition<&str, &[u8]>`):** Tracks "
                    "in-progress multipart upload sessions keyed by `upload_id`, "
                    "surviving process restarts while individual `.part` files sit "
                    "atomically persisted inside `catalog/multipart/{upload_id}/{part:05}.part`.",
                ]
            ),
            table(
                "Table 4-1: Architectural Upgrade From Monolithic catalog.json to Embedded ACID redb",
                [
                    "Dimension",
                    "Legacy `catalog.json`",
                    "Embedded ACID `redb` (`catalog.redb`)",
                ],
                [
                    [
                        "Single `PutObject` Write Cost",
                        "O(N) — re-serializes & fsyncs entire catalog every write",
                        "**O(log N)** — single CoW B-tree row update in `OBJECTS_TABLE`",
                    ],
                    [
                        "Crash Atomicity",
                        "Requires full-file temp rewrite; huge write amplification",
                        "**Full ACID CoW B-tree** with MVCC snapshots & atomic root commit",
                    ],
                    [
                        "Read Hot-Path Latency",
                        "In-memory mirror behind `RwLock`",
                        "In-memory `parking_lot::RwLock<CatalogSnapshot>` mirror (~microseconds) + write-through ACID durability",
                    ],
                    [
                        "Native Dependencies",
                        "Pure Rust",
                        "**Pure Rust** (zero SQLite/C FFI, trivial cross-compilation on Apple Silicon & Linux)",
                    ],
                    [
                        "Legacy Upgrade Path",
                        "Manual",
                        "Automatic first-boot migration -> `catalog.json.migrated`",
                    ],
                ],
            ),
            h3("Zero-OOM Streaming Multipart Assembly"),
            p(
                "Multipart uploads are how `aws s3`, `rclone`, and backup tools "
                "push 20 GiB disk images or 4K movies in 5–64 MiB parts. A classic "
                "server-side mistake during `CompleteMultipartUpload` is reading "
                "every `.part` file into one giant `Vec<u8>` before encrypting it "
                "(an instant out-of-memory crash on a laptop or Raspberry Pi!). "
                "Instead, `MetadataStore::prepare_multipart_stream` validates part "
                "existence and computes the standard AWS multipart ETag "
                "`md5(concat(raw_md5_of_parts))-{part_count}` while returning only "
                "the ordered list of on-disk `PathBuf` handles."
            ),
            p(
                "Then `HiveOrganism::complete_multipart_upload` (Listing 4-2) opens "
                "each part file sequentially, streams bytes in bounded **`256 KiB`** "
                "(`256 * 1024`) scratch chunks (`read_scratch`) into a single "
                "reusable **`4 MiB`** (`stripe_len`) accumulation buffer (`buf`), "
                "and—the instant `buf.len() == stripe_len`—swaps it out via "
                "`std::mem::replace` and dispatches `encode_and_scatter_stripe`! "
                "Peak RAM stays flat at **~4.25 MiB** whether the user is "
                "completing a 25 MiB archive or a 250 GiB raw film project."
            ),
            code(
                "rust",
                "Listing 4-2: Constant-memory streaming multipart assembly using 256 KiB scratch chunks into a bounded 4 MiB stripe buffer (crates/s3-fly-swarm/src/organism.rs)",
                r"""let mut buf: Vec<u8> = Vec::with_capacity(stripe_len);
let mut read_scratch = vec![0u8; 256 * 1024];

for path in &part_paths {
    let mut f = std::fs::File::open(path)?;
    loop {
        let n = f.read(&mut read_scratch)?;
        if n == 0 {
            break;
        }
        let mut slice = &read_scratch[..n];
        while !slice.is_empty() {
            let room = stripe_len.saturating_sub(buf.len());
            let take = room.min(slice.len());
            buf.extend_from_slice(&slice[..take]);
            slice = &slice[take..];

            if buf.len() == stripe_len {
                let chunk = std::mem::replace(&mut buf, Vec::with_capacity(stripe_len));
                let offset = total_size;
                total_size += chunk.len() as u64;
                let st = self
                    .encode_and_scatter_stripe(
                        &upload.bucket, &upload.key, &version_id,
                        stripe_idx, offset, chunk, profile, enc_enabled,
                        sse_key.clone(), &all_nodes,
                    )
                    .await?;
                total_encoded_len += st.encoded_len;
                stripe_roots.push(st.blake3_root.clone());
                stripes.push(st);
                stripe_idx += 1;
            }
        }
    }
}""",
            ),
            h2("Hybrid Logical Clocks and O(1) Merkle Delta Gossip"),
            p(
                "Because S3-Hive rejects a centralized metadata leader, two peers "
                "can edit or delete objects while temporarily partitioned (for "
                "instance, editing notes on a MacBook mid-flight while a Mac Studio "
                "at home receives new photos). When the laptop reconnects, how do "
                "both peers deterministically agree on which version is latest—even "
                "if the laptop's CMOS clock drifted five seconds ahead of NTP?"
            ),
            p(
                "Relying on bare wall clocks (`Utc::now()`) causes silent lost "
                "updates whenever a fast clock dominates causally newer writes. "
                "Pure Lamport counters preserve causality but lose correlation with "
                "human time. S3-Hive combines the best of both worlds with a "
                "**Hybrid Logical Clock (`HlcTimestamp`)** in "
                "`crates/s3-fly-core/src/types.rs` (Listing 4-3): a tuple "
                "`(physical_ms, logical, node_id)` that tracks physical wall time "
                "closely while guaranteeing strict monotonic causal progression on "
                "every local `tick` and every remote gossip `observe`."
            ),
            code(
                "rust",
                "Listing 4-3: Hybrid Logical Clock tick and remote causal merge rules (crates/s3-fly-core/src/types.rs)",
                r"""#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize, Default)]
pub struct HlcTimestamp {
    pub physical_ms: u64,
    pub logical: u32,
    pub node_id: String,
}

impl HlcTimestamp {
    /// Advance local HLC on a write/mutation event.
    pub fn tick(prev: Option<&Self>, now_ms: u64, node_id: &str) -> Self {
        match prev {
            Some(p) if now_ms > p.physical_ms => Self {
                physical_ms: now_ms, logical: 0, node_id: node_id.to_string(),
            },
            Some(p) => Self {
                physical_ms: p.physical_ms,
                logical: p.logical.saturating_add(1),
                node_id: node_id.to_string(),
            },
            None => Self {
                physical_ms: now_ms, logical: 0, node_id: node_id.to_string(),
            },
        }
    }

    /// Merge a remote peer's HLC into the local clock on gossip/sync receive.
    pub fn observe(local: &Self, remote: &Self, now_ms: u64, node_id: &str) -> Self {
        let max_phys = now_ms.max(local.physical_ms).max(remote.physical_ms);
        let logical = if max_phys == local.physical_ms && max_phys == remote.physical_ms {
            local.logical.max(remote.logical).saturating_add(1)
        } else if max_phys == local.physical_ms {
            local.logical.saturating_add(1)
        } else if max_phys == remote.physical_ms {
            remote.logical.saturating_add(1)
        } else {
            0
        };
        Self { physical_ms: max_phys, logical, node_id: node_id.to_string() }
    }
}""",
            ),
            p(
                "During gossip reconciliation, `MetadataStore::merge_snapshot` "
                "executes a monotonic **Last-Write-Wins + Tombstone CRDT** merge: "
                "new buckets are unioned, incoming versions (including "
                "`is_delete_marker = true` tombstones!) advance the local HLC via "
                "`observe_hlc`, healed or Youth-Migrated `assigned_nodes` lists on "
                "existing versions merge whenever the remote HLC is newer, and each "
                "key's version stack sorts deterministically on the total order "
                "`(hlc.physical_ms, hlc.logical, created_at, hlc.node_id)` so every "
                "peer in the hive selects the exact same `is_latest` winner—with "
                "zero central coordinator!"
            ),
            p(
                "To prevent periodic gossip heartbeats from wasting megabytes of "
                "bandwidth re-sending unchanged catalogs, `MetadataStore::catalog_digest` "
                "computes a compact **Merkle `CatalogDigest`** containing a 32-hex-"
                "char BLAKE3 `root_hash` and one 32-hex-char digest per bucket "
                "(hashing sorted keys, version IDs, BLAKE3 roots, HLCs, and shard "
                "host assignments). On each gossip tick, peers exchange tiny "
                "digests first and call `export_delta_for_digests(&remote_digests)`: "
                "when two peers match, **zero catalog object bytes** cross the wire; "
                "when one bucket changes, only that single dirty bucket transmits!"
            ),
            h2("Inside HotCache and Safe Mark-and-Sweep Orphan GC"),
            p(
                "Durable disk reads and network shard quorums are measured in "
                "milliseconds; repeated fetches of active assets (thumbnails, "
                "configuration blobs, hot documents) should finish in microseconds. "
                "`HotCache` in `crates/s3-fly-storage/src/cache.rs` delivers an "
                "in-memory L1 cache backed by `parking_lot::RwLock<CacheInner>` "
                "holding a `HashMap<String, CacheEntry>` and a FIFO eviction queue "
                "`VecDeque<String>`, paired with lock-free atomic telemetry "
                "(`hits`, `misses`, `evictions`, `max_bytes`)."
            ),
            p(
                "Two subtle engineering touches make `HotCache` far smarter than "
                "a textbook cache map. First, look at line 76 of Listing 4-4: "
                "**`if data.len() > max_bytes / 2 { return; }`** (complemented by "
                "the `<= 16 MiB` upload warming cap in `organism.rs`). Without this "
                "admission guard, a single 40 MiB video read on a 64 MiB cache "
                "would evict ten thousand tiny hot thumbnails in one brutal sweep—"
                "classic cache thrashing! Second, `HotCache` is **wired directly "
                "into S3-Hive's AI Cortex** via `set_max_bytes` (clamped between "
                "`4 MiB` and `512 MiB`): when the Cortex observes poor hit rates "
                "and high p99 latency, it dynamically expands the cache budget at "
                "runtime without restarting the node, and if it shrinks the budget, "
                "excess entries drain immediately. Meanwhile, `hot_keys(min_hits)` "
                "surfaces frequently accessed objects from the last hour to feed "
                "Viral Mitosis edge cloning."
            ),
            code(
                "rust",
                "Listing 4-4: Anti-thrashing L1 HotCache admission guard and live AI Cortex resizing (crates/s3-fly-storage/src/cache.rs)",
                r"""pub fn insert(&self, cache_key: String, data: Bytes) {
    let max_bytes = self.max_bytes.load(Ordering::Relaxed);
    // Do not let a single giant object flush the entire L1 hot cache
    if data.len() > max_bytes / 2 {
        return;
    }
    let mut guard = self.inner.write();
    if let Some(old) = guard.map.remove(&cache_key) {
        guard.bytes_used = guard.bytes_used.saturating_sub(old.data.len());
    }
    while guard.bytes_used + data.len() > max_bytes {
        let Some(oldest_key) = guard.order.pop_front() else {
            break;
        };
        if let Some(removed) = guard.map.remove(&oldest_key) {
            guard.bytes_used = guard.bytes_used.saturating_sub(removed.data.len());
            self.evictions.fetch_add(1, Ordering::Relaxed);
        }
    }
    guard.bytes_used += data.len();
    guard.order.push_back(cache_key.clone());
    guard.map.insert(
        cache_key,
        CacheEntry { data, hits: 1, inserted_at: Instant::now() },
    );
}

/// Resize L1 cache dynamically (called by the AI Cortex evolutionary loop).
pub fn set_max_bytes(&self, new_max: usize) {
    let new_max = new_max.clamp(4 * 1024 * 1024, 512 * 1024 * 1024);
    self.max_bytes.store(new_max, Ordering::Relaxed);
    let mut guard = self.inner.write();
    while guard.bytes_used > new_max {
        let Some(oldest_key) = guard.order.pop_front() else {
            break;
        };
        if let Some(removed) = guard.map.remove(&oldest_key) {
            guard.bytes_used = guard.bytes_used.saturating_sub(removed.data.len());
            self.evictions.fetch_add(1, Ordering::Relaxed);
        }
    }
}""",
            ),
            h3("Zero-Waste Mark-and-Sweep Orphan Shard Garbage Collection"),
            p(
                "Content-addressed shard stores decouple physical shard files from "
                "logical S3 objects—which enables deduplication and lock-free "
                "healing, but creates a classic reclamation problem. Whenever a "
                "user deletes an object in a non-versioned bucket, overwrites a "
                "key, expires an aged version via `apply_lifecycle_rules`, aborts "
                "an upload, or drains an aging drive via Youth Migration, the old "
                "`.shard` files become **orphans** occupying real disk space and "
                "eating into the node's hard quota."
            ),
            p(
                "Yet deleting unreferenced shards naively harbors one of the most "
                "notorious race conditions in distributed storage!"
            ),
            warning(
                "The Deadly Upload-vs.-GC Race Condition",
                "Trace the exact ordering inside `PutObject`: Stage 4 persists all "
                "ten `.shard` files onto disk *first*, and Stage 5 commits the "
                "referencing `ObjectMetadata` row into `catalog.redb` several "
                "milliseconds *later*.\n\n"
                "Imagine what happens if a naive garbage collector snapshots "
                "`all_referenced_shard_hashes()` during that 5-millisecond window "
                "between Stage 4 and Stage 5: it walks `shards/`, spots the brand-"
                "new `.shard` file, sees it absent from the catalog snapshot, and "
                "unlinks the user's fresh upload right before `200 OK` returns!",
            ),
            p(
                "S3-Hive closes this race cleanly using a **two-phase Mark-and-Sweep "
                "with a mandatory `min_age_secs` grace window**. During the Mark "
                "phase (`HiveOrganism::gc_orphan_shards`), S3-Hive builds a "
                "`HashSet<String>` containing every shard hash referenced by any "
                "live *or retained noncurrent* version across all buckets "
                "(`metadata.all_referenced_shard_hashes()`) **plus** every piece "
                "hash pinned by any active Swarm Group `metadata_torrent`. During "
                "the Sweep phase (`DiskShardStore::gc_orphans`, Listing 4-5), the "
                "collector walks the 2-level hex tree and refuses to delete any "
                "unreferenced shard whose filesystem modification timestamp "
                "(`meta.modified()`) is younger than `min_age_secs`—set to **120 "
                "seconds** in S3-Hive's background reaper loop! Any in-flight "
                "upload finishes committing to `redb` thousands of times faster "
                "than that two-minute grace window, while truly orphaned shards "
                "are cleanly reclaimed and immediately reflected back into "
                "`cached_bytes` and `cached_shards`."
            ),
            code(
                "rust",
                "Listing 4-5: Grace-windowed Mark-and-Sweep orphan shard garbage collector protecting in-flight uploads (crates/s3-fly-storage/src/shard_store.rs)",
                r"""pub fn gc_orphans(
    &self,
    live_hashes: &HashSet<String>,
    min_age_secs: u64,
) -> Result<(usize, usize, u64)> {
    let shards_dir = self.root.join("shards");
    if !shards_dir.exists() {
        return Ok((0, 0, 0));
    }
    let now = SystemTime::now();
    let grace = Duration::from_secs(min_age_secs);
    let (mut scanned, mut deleted, mut reclaimed) = (0usize, 0usize, 0u64);

    for l1 in fs::read_dir(&shards_dir)? {
        let l1 = l1?;
        if !l1.file_type()?.is_dir() { continue; }
        for l2 in fs::read_dir(l1.path())? {
            let l2 = l2?;
            if !l2.file_type()?.is_dir() { continue; }
            for entry in fs::read_dir(l2.path())? {
                let entry = entry?;
                let name = entry.file_name().to_string_lossy().to_string();
                let Some(hash) = name.strip_suffix(".shard") else { continue; };
                scanned += 1;
                if live_hashes.contains(hash) {
                    continue;
                }
                let Ok(meta) = entry.metadata() else { continue; };
                if min_age_secs > 0 {
                    if let Ok(modified) = meta.modified() {
                        if now.duration_since(modified).unwrap_or_default() < grace {
                            continue; // Protect in-flight uploads!
                        }
                    }
                }
                let sz = meta.len();
                if fs::remove_file(entry.path()).is_ok() {
                    deleted += 1;
                    reclaimed = reclaimed.saturating_add(sz);
                }
            }
        }
    }
    if deleted > 0 {
        if let Ok(stats) = self.scan_disk_stats() {
            self.cached_bytes.store(stats.total_bytes, Ordering::Relaxed);
            self.cached_shards.store(stats.shard_count, Ordering::Relaxed);
        }
    }
    Ok((scanned, deleted, reclaimed))
}""",
            ),
            p(
                "Table 4-2 pulls together every local persistence and memory-safety "
                "hazard engineered out of S3-Hive's storage layer."
            ),
            table(
                "Table 4-2: Persistence, Consistency, and Memory-Safety Guarantees in s3-fly-storage",
                ["Failure / Scaling Hazard", "S3-Hive Engineering Defense", "Source Location"],
                [
                    [
                        "Torn or 0-byte shard on power outage",
                        "Same-volume `tmp/{uuid}.tmp -> write_all -> sync_all -> rename`",
                        "`shard_store.rs::put_shard`",
                    ],
                    [
                        "Flat-directory APFS/ext4 slowdown at millions of shards",
                        "2-level hex prefix fanout (`shards/<h[0..2]>/<h[2..4]>/` = 65,536 leaf dirs)",
                        "`shard_store.rs::shard_path`",
                    ],
                    [
                        "Runaway disk exhaustion on personal laptop SSD",
                        "Lock-free `AtomicU64` quota returning HTTP `507 Insufficient Storage`",
                        "`shard_store.rs::put_shard`, `error.rs`",
                    ],
                    [
                        "Silent disk bit-rot masked by remote peer HTTP 500",
                        "Unverified `get_shard_raw` -> caller BLAKE3 check -> immune strike + RS heal",
                        "`shard_store.rs::get_shard_raw`, `organism.rs`",
                    ],
                    [
                        "O(N) catalog write amplification & crash corruption",
                        "Embedded pure-Rust ACID CoW B-tree `redb` (`BUCKETS`, `OBJECTS`, `MULTIPART`)",
                        "`metadata.rs::MetadataStore`",
                    ],
                    [
                        "Multi-GB multipart OOM crash on laptops",
                        "Streaming `256 KiB` scratch reads into bounded `4 MiB` stripe buffer",
                        "`organism.rs::complete_multipart_upload`",
                    ],
                    [
                        "Clock-skew lost updates & redundant gossip floods",
                        "`HlcTimestamp` causal CRDT LWW+tombstone merge + Merkle `CatalogDigest` delta export",
                        "`types.rs::HlcTimestamp`, `metadata.rs`",
                    ],
                    [
                        "Giant video read flushing L1 cache",
                        "`data.len() > max_bytes / 2` admission cap + AI Cortex dynamic resizing",
                        "`cache.rs::HotCache`",
                    ],
                    [
                        "GC deleting an in-flight upload's uncommitted shard",
                        "Union of catalog + group torrent hashes + `min_age_secs = 120` mtime grace window",
                        "`shard_store.rs::gc_orphans`, `organism.rs`",
                    ],
                ],
            ),
            p(
                "With Part I complete, we now possess the entire mathematical and "
                "local-storage bedrock of a living storage organism: leaderless "
                "colony roles, 4 MiB striped Reed-Solomon erasure coding over "
                "GF(2⁸), brutally honest correlated-failure and Poisson-Binomial "
                "durability math, crash-safe hex-sharded disks, ACID `redb` "
                "catalogs, and zero-waste garbage collection. Next, in Part II, we "
                "bring the colony to life across real networks—exploring how "
                "S3-Hive punches through residential NATs with `iroh` QUIC v2, "
                "routes around tail-latency stragglers with pheromone trails and "
                "hedged reads, fights off ransomware and Byzantine peers with its "
                "Adaptive Immune System, and evolves its own hyperparameters via "
                "the Neuro-Endocrine AI Cortex."
            ),
        ],
    }


def get_chapters() -> list[dict]:
    """Return all 4 chapters of Part I: Foundations of a Living Storage Organism."""
    return [
        _chapter_1(),
        _chapter_2(),
        _chapter_3(),
        _chapter_4(),
    ]
