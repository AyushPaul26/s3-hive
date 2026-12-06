"""
Part I: Foundations of a Living Storage Organism
Chapters 1 to 4 of "Designing Bio-Distributed Object Storage: Inside S3-Hive"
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
            "Personal files today are stuck between endless cloud rent and "
            "fragile single drives. This chapter introduces S3-Hive's "
            "leaderless, bio-distributed design: why real honeybee colonies "
            "survive damage without a central boss, how biological defenses "
            "map cleanly onto seven Rust crates, and what happens millisecond "
            "by millisecond during a PutObject and GetObject request."
        ),
        "blocks": [
            h2("The Cloud Rent Trap and the Fragile USB Drive"),
            p(
                "If you've ever tried to keep ten years of family photos, kids' "
                "videos, or side-project backups safe, you've probably bumped "
                "into the same frustrating trade-off. On one side sit the giant "
                "cloud object stores: Amazon S3, Cloudflare R2, Google Cloud "
                "Storage, plus consumer plans like iCloud and Google One."
            ),
            p(
                "Credit where it's due: those services pull off real engineering "
                "magic. Your files survive dead drives, rack fires, and regional "
                "outages behind a clean HTTP API. The catch is that you never "
                "actually own the shelf your memories sit on. You pay rent "
                "forever, deal with surprise download fees, live with the risk "
                "of an automated account lockout, and hand private photos and "
                "financial records to someone else's data center. Stop paying "
                "the monthly bill, and your digital history vanishes."
            ),
            p(
                "So maybe you swing the other way and buy a sleek 4 TB NVMe USB "
                "drive to sit next to your laptop. You pay once, enjoy blazing "
                "local speed, and keep physical control over every single byte. "
                "Unfortunately, a single drive is one unlucky afternoon away "
                "from silence."
            ),
            p(
                "One knocked-over mug of coffee, one dead NAND controller, one "
                "quiet bit-flip after three winters in a desk drawer, or one "
                "apartment burglary can wipe out an irreplaceable archive. "
                "Buying a second USB drive and promising yourself you'll run "
                "`rsync` every Sunday night isn't a real storage architecture. "
                "It's a chore that quietly gets skipped until the exact day you "
                "wish you hadn't."
            ),
            p(
                "Now pause and look around your home, and the homes of people "
                "you already trust. Between your Mac Studio, your partner's "
                "MacBook Pro, a quiet Linux NAS tucked in a closet, a parent's "
                "desktop across town, and maybe a $4-per-month encrypted bucket "
                "on Backblaze B2 or Hetzner, you already own terabytes of idle "
                "flash storage spread across multiple buildings. Why can't those "
                "everyday machines pool their spare space into a private, "
                "S3-compatible fabric that matches cloud durability without "
                "giving up ownership?"
            ),
            h3("Plain-English Intuition: What Even Is Object Storage?"),
            p(
                "Before we dive under the hood, let's demystify one bit of "
                "jargon. If you're used to folders on a Mac or Windows PC, "
                "\"object storage\" sounds fancier than it really is. Think of "
                "it like a giant coat check with labeled claim tickets."
            ),
            p(
                "Instead of managing raw hard-drive blocks yourself, you hand "
                "the system a file (an **object**) along with a collection name "
                "(a **bucket**, like `family-photos`) and a label (a **key**, "
                "like `2026/kyoto-4k.mp4`). Because Amazon S3 popularized a "
                "simple HTTP language for putting and getting those labeled "
                "items, thousands of tools (`aws s3`, `restic`, `rclone`, photo "
                "apps, and web browsers) already know how to talk to it. Build "
                "a system that speaks S3, and all those tools work right out of "
                "the box without caring how the pieces are scattered behind the "
                "curtain."
            ),
            p(
                "So why didn't classic distributed filesystems like HDFS, Ceph, "
                "or GlusterFS already solve this for home gear? They ran into "
                "three built-in assumptions that fall apart outside a server "
                "room:"
            ),
            bullets(
                [
                    "**They expect identical 24/7 rack servers.** Enterprise "
                    "clusters assume bolted-down machines on backup power and "
                    "static local networks. Real personal fleets mix always-on "
                    "desktops with laptops that sleep in backpacks and phones "
                    "that iOS freezes thirty seconds after you lock the screen.",
                    "**They rely on a central metadata boss.** A NameNode, "
                    "monitor quorum, or Raft leader works great in a wired rack, "
                    "but it stalls writes the moment that designated leader "
                    "sleeps or gets cut off behind a home router.",
                    "**They assume everyone shares one trust perimeter.** "
                    "Friends and family want to pool spare disk space without "
                    "letting each other peek inside private tax folders or "
                    "personal photo vaults.",
                ]
            ),
            h2("The Myth of the Queen Boss"),
            p(
                "When engineers borrow a metaphor from a beehive, they usually "
                "picture a tiny corporate office: a royal Queen issuing orders "
                "from the center while obedient worker bees follow her to-do "
                "list. Biologists have known for decades that this picture is "
                "completely backwards."
            ),
            p(
                "In a real honeybee colony (*Apis mellifera*), the queen is a "
                "reproductive specialist, not a CEO, scheduler, or Raft leader. "
                "She never dispatches foragers to clover fields, never assigns "
                "nurse bees to brood cells, never decides where honey gets "
                "stored, and never breaks ties when the colony picks a new nest."
            ),
            p(
                "A beehive survives freezing winters, predator raids, and "
                "crushed comb for one big reason: **no single bee holds a "
                "monopoly on coordination**. Every worker follows simple local "
                "rules. Bees leave pheromone trails along productive routes, "
                "patch cracked wax cells on sight, quarantine sick brood, and "
                "share discoveries through local peer-to-peer waggle dances. "
                "Remove ten percent of the bees at random and the hive doesn't "
                "freeze for a leader election; it shifts load within minutes "
                "and repairs the comb on its own."
            ),
            analogy(
                "Stigmergy: Coordination Through Shared State, Not a Central Boss",
                "Biologists call this pattern *stigmergy*: indirect coordination "
                "through small changes left in the shared environment rather "
                "than top-down orders from a manager.\n\n"
                "In S3-Hive, every participating machine runs the exact same "
                "Rust binary (`HiveOrganism`). There is no dedicated master "
                "server to baby-sit, patch, or fail over. When a peer heals a "
                "rotted shard, moves data off an aging SSD, or notices a slow "
                "link, it updates local state (pheromone latency scores, trust "
                "scores, and Hybrid Logical Clock catalog records) and gossips "
                "tiny Merkle deltas to its neighbors. Order grows out of math "
                "and local feedback loops instead of a fragile throne.",
            ),
            p(
                "Even S3-Hive's internal role enum spells this leaderless design "
                "out in plain sight. In `crates/s3-fly-core/src/types.rs`, the "
                "variant `HiveRole::QueenOwner` is explicitly documented as a "
                "*local* perspective (meaning \"the human sitting at this "
                "keyboard right now\"), never a global boss of the cluster."
            ),
            p(
                "Every trusted member's machine sees itself locally as `Colony "
                "Bee (This Device)` and its peers as `Colony Bee (Peer Member)`. "
                "Meanwhile, invited guests receive revocable `Pollinator` passes "
                "that can touch shared `Common` spaces only, keeping private "
                "vaults and local-only files completely invisible. Listing 1-1 "
                "shows the exact Rust code enforcing those three privacy lanes."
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
                "Consensus protocols like Raft and Paxos shine inside a wired "
                "data center where three or five dedicated servers maintain "
                "99.99% uptime over sub-millisecond links. Put a 3-node Raft "
                "metadata cluster across a Mac Studio, a MacBook Pro, and a "
                "friend's Linux box over home broadband, though, and you walk "
                "straight into a miserable trap: the second two nodes go to "
                "sleep or a home router reboots, the whole filesystem freezes "
                "and refuses even local writes to your own SSD!\n\n"
                "S3-Hive deliberately picks an AP-leaning, causally ordered "
                "CRDT catalog (Hybrid Logical Clocks plus Merkle delta gossip "
                "backed by `redb`) paired with immutable, content-addressed "
                "BLAKE3 shards. Any healthy peer can accept local updates, "
                "check shard integrity cryptographically without asking a "
                "boss, and sync up cleanly once sleeping peers wake back up.",
            ),
            h2("From Biology to Rust: Anatomy of a Seven-Crate Organism"),
            p(
                "Nature makes a great teacher, but metaphors alone don't rescue "
                "corrupted vacation videos. Real reliability takes finite-field "
                "math, authenticated encryption, crash-safe filesystem renames, "
                "and tight memory limits."
            ),
            p(
                "Figure 1-1 lays out the whole S3-Hive hardware mesh from top "
                "to bottom. Standard S3 clients (`aws s3`, `restic`, `rclone`, "
                "and web browsers) and the native 60fps Metal GPUI desktop app "
                "talk to the local organism engine, which spreads encrypted "
                "shards across personal Macs, Linux NAS boxes, and offsite "
                "encrypted Cloud Witnesses."
            ),
            fig(
                "../diagrams/01-system-architecture.svg",
                "Figure 1-1: The S3-Hive bio-distributed hardware mesh showing real multi-zone devices, stateless S3 gateway, and RS(6,4) shard scatter.",
                "wide",
            ),
            p(
                "Take a close look at the devices in Figure 1-1: S3-Hive never "
                "pretends every gadget is an identical rack server. The Mac "
                "Studio in Zone A sits on continuous wall power with a 100% "
                "hardware weight (`DeviceClass::MacDesktop`), while the Home "
                "Linux NAS in Zone B carries a 96% weight over fast NVMe drives."
            ),
            p(
                "Meanwhile, the fresh MacBook Pro M4 in Zone C serves as a "
                "high-trust `Youth Target` even though its lid closes at night. "
                "The offsite Cloud Witness stores strictly opaque `.shard` "
                "blobs over standard AWS SigV4 without ever seeing plaintext "
                "keys or filenames. And the iPhone PWA joins as `ClientOnly` "
                "(`storage_eligible = false`), so you can browse and upload "
                "from your pocket without trusting a phone with durability-critical "
                "shards."
            ),
            clever(
                "Why Phones Are Explicitly Excluded From Holding Erasure Shards",
                "Mobile operating systems aggressively freeze background "
                "sockets and processes about 30 seconds after you lock the "
                "screen. If a storage swarm assigns Reed-Solomon shards to an "
                "iPhone or Android phone, the cluster suffers endless false "
                "alarms, wasted repair traffic, and broken reads every time "
                "someone slips their phone into a pocket.\n\n"
                "In `crates/s3-fly-core/src/device.rs`, `DeviceClass::Phone` "
                "therefore sets `default_storage_eligible() -> false` and "
                "`uptime_score = 0.35`. Both `select_placement_nodes` and "
                "`compute_realistic_durability_report` filter strictly on "
                "`NodeInfo::is_storage_eligible()`, giving mobile devices "
                "first-class client access without poisoning the cluster's "
                "durability math.",
            ),
            p(
                "Every biological idea in S3-Hive maps one-to-one onto a "
                "concrete, testable algorithm in Rust. Table 1-1 serves as your "
                "decoder ring for the rest of the book so you always know where "
                "the biology ends and the code begins."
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
                "To keep builds snappy, unit tests deterministic, and security "
                "boundaries easy to audit, S3-Hive splits cleanly into a Cargo "
                "workspace of seven layered Rust crates (Rust 2021 edition, "
                "resolver v2). Pure math and cryptography sit at the base with "
                "zero disk or network side effects, while persistence, "
                "networking, S3 XML translation, and GPU rendering stack neatly "
                "on top. Table 1-2 lists all seven crates in dependency order."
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
                "is the heart that wires the lower four crates together. Look at "
                "Listing 1-2 and notice how carefully it avoids lock bottlenecks: "
                "the peer directory and Merkle digest cache live inside sharded "
                "`DashMap`s, hot operational counters (`stripe_size`, "
                "`repair_budget_bytes_per_sec`, `total_heals`, "
                "`total_gc_reclaimed_bytes`) use lock-free `AtomicU64` and "
                "`AtomicUsize` values, and rarely edited settings "
                "(`personal_vault`, `pollinator_passes`, `s3_witnesses`) sit "
                "behind fast `parking_lot::RwLock`s."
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
                "Architecture boxes always look calm on a whiteboard. You only "
                "really know how a storage system behaves when you follow one "
                "real request from the network socket down to NAND flash, and "
                "ask what breaks if a peer crashes right in the middle."
            ),
            p(
                "Let's trace both a `PutObject` upload and a `GetObject` "
                "download across a live 10-peer `RS(6, 4)` hive. If terms like "
                "\"stripe\" or \"Reed-Solomon\" still feel a little hazy right "
                "now, don't worry: just think of slicing a big video into 4 MiB "
                "chunks and turning each chunk into 10 coded puzzle pieces where "
                "any 6 pieces rebuild the chunk. We'll unpack all of the math "
                "in Chapter 2."
            ),
            h3("Tracing PutObject: From HTTP Socket to Durable Multi-Zone Quorum"),
            p(
                "Say a photographer runs `aws s3 cp kyoto-4k.mp4 "
                "s3://family-photos/2026/kyoto-4k.mp4` against their local "
                "S3-Hive node on port `9000`. The video is 16 MiB. Here's "
                "exactly what happens inside the organism, stage by stage:"
            ),
            bullets(
                [
                    "**Stage 1: Ingress, T-Cell Rate Limiting, and SigV4 Auth (~0.1 to 0.3 ms).** "
                    "`s3-fly-server`'s Axum router (`s3_object_dispatch`) checks "
                    "`ImmuneSystem::check_rate_limit(&client)` against that "
                    "client's token bucket (returning HTTP `429 SlowDown` if "
                    "someone floods the node) and verifies AWS Signature V4 "
                    "(`verify_sigv4_header`) or presigned query signatures in "
                    "constant time (`ct_eq_str`).",
                    "**Stage 2: Lane Isolation and Key Selection (~0.05 ms).** "
                    "`HiveOrganism::put_object_scoped` reads `BucketConfig` from "
                    "the in-memory `MetadataStore` read lock, enforces "
                    "`Pollinator` write limits (guests can never write into "
                    "`PrivateVault` or `LocalOnly`), assigns a `version_id` "
                    "(`Uuid::new_v4()` if versioning is on, otherwise `\"null\"`), "
                    "and picks the right `SseKey` for the bucket's privacy lane "
                    "and rotation `key_epoch`. For `PrivateVault` files, even "
                    "the filename gets encrypted via `PersonalVaultKey::encrypt_key` "
                    "so peers never learn what the file is called.",
                    "**Stage 3: 4 MiB Striping, AEAD, and RS(6,4) Encoding (~3 to 8 ms/stripe).** "
                    "The 16 MiB video gets sliced into four 4 MiB stripes "
                    "(`DEFAULT_STRIPE_SIZE = 4 * 1024 * 1024`). Each stripe "
                    "hops onto Tokio's blocking thread pool "
                    "(`tokio::task::spawn_blocking`) so heavy crypto never "
                    "stalls async network I/O. Inside that worker thread, "
                    "`sse_key.encrypt` seals the stripe with AES-256-GCM using "
                    "a fresh CSPRNG 96-bit nonce and stripe-specific AAD "
                    "`{bucket}/{key}/{version_id}#s={stripe_index}`. Then "
                    "`erasure::encode` splits the ciphertext into 6 data shards "
                    "and 4 parity shards (`~699 KiB` each), computing ten "
                    "BLAKE3-256 shard digests and a stripe Merkle root.",
                    "**Stage 4: Zone-Diverse HRW Placement and Parallel Scatter (~4 to 45 ms).** "
                    "`select_placement_nodes` hashes the stripe key "
                    "`{bucket}/{key}#{version_id}#s={stripe_index}` using "
                    "weighted Highest Random Weight (HRW) Rendezvous hashing, "
                    "picking separate physical zones first (Pass 1) before "
                    "filling any leftover shard slots (Pass 2). All 10 shards "
                    "fly out concurrently via `FuturesUnordered` across the "
                    "local `DiskShardStore`, authenticated LAN "
                    "`/_peer/shard/{hash}` links, NAT-traversing `iroh` QUIC "
                    "v2 connections, and SigV4 Cloud Witness buckets. Every "
                    "receiving disk checks the BLAKE3 hash on arrival and "
                    "commits safely via `temp -> write_all -> sync_all -> rename`.",
                    "**Stage 5: Write Quorum Boundary and ACID Catalog Commit (~0.5 to 2 ms).** "
                    "Check out the safety gate in Listing 1-3. If all 10 peers "
                    "succeed, awesome. If up to 4 peers time out, fall asleep, "
                    "or return HTTP `507 Insufficient Storage`, the write still "
                    "succeeds as long as `successes >= profile.data_shards` "
                    "(at least 6 shards persisted). S3-Hive simply leaves "
                    "`assigned_nodes` empty on the missing slots so the "
                    "background Macrophage healer can rebuild them onto healthy "
                    "hosts later! If fewer than 6 shards land, "
                    "`encode_and_scatter_stripe` aborts with "
                    "`S3FlyError::QuorumUnavailable` (HTTP `503`) *before* "
                    "touching the catalog, leaving zero half-baked metadata. "
                    "Only after every stripe clears quorum does "
                    "`MetadataStore::put_object_meta` tick the local "
                    "`HlcTimestamp`, commit atomically to `catalog.redb`, warm "
                    "the L1 `HotCache` (if `<= 16 MiB`), and trigger async "
                    "group replication for `Common` and `PrivateVault` lanes.",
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
                "Now let's flip it around and watch what happens when a client "
                "runs `GET /family-photos/2026/kyoto-4k.mp4`, whether it's a "
                "full download or an HTTP `Range: bytes=9437184-11534335` video "
                "scrub:"
            ),
            bullets(
                [
                    "**Step 1: Metadata Lookup and Read Boundary (~0.02 ms).** "
                    "`get_object_for_viewer` (or `get_object_range_for_viewer`) "
                    "fetches `ObjectMetadata` from `MetadataStore` and calls "
                    "`enforce_viewer_read_boundary`. Unauthorized Pollinators "
                    "or mismatched `vault_owner_id` fingerprints get rejected "
                    "right away with HTTP `403 AccessDenied` before a single "
                    "shard is touched.",
                    "**Step 2: L1 HotCache Fast Path (~0.05 to 0.2 ms).** "
                    "If `{bucket}/{key}#{version_id}` is already sitting warm "
                    "in RAM inside `HotCache`, S3-Hive clones a zero-copy "
                    "`bytes::Bytes` handle (or slices the requested byte range "
                    "in O(1)), records the read latency, checks Viral Mitosis, "
                    "and replies immediately without hitting disk or network!",
                    "**Step 3: Stripe Selection and Pheromone-Ranked Hedged Fan-Out (~2 to 15 ms).** "
                    "On a cache miss, range reads filter strictly to the stripes "
                    "that overlap the requested bytes via "
                    "`meta.stripes_for_range(start, clamped_end)`. For each "
                    "needed stripe, `decode_single_stripe` ranks every healthy, "
                    "non-quarantined holder of each shard using "
                    "`trust / (1.0 + ewma_rtt_ms / 10.0) * (0.4 + 0.6 * pheromone_score)`. "
                    "Instead of asking only `k = 6` peers and getting stuck "
                    "waiting on one sleepy laptop or a hiccuping Wi-Fi link, "
                    "S3-Hive fires off "
                    "`desired_fanout = (k + genome.hedged_read_fanout).min(total_shards)` "
                    "speculative requests in parallel (default `6 + 2 = 8`!).",
                    "**Step 4: Streaming BLAKE3 Verification and Early Quorum Exit (~0.5 to 2 ms).** "
                    "As shards stream back from `FuturesUnordered`, each buffer "
                    "gets hashed immediately with `blake3_hex(&bytes)`. Good "
                    "shards boost that peer's trust (`+0.02`) and refresh its "
                    "EWMA RTT pheromone trail. Any corrupted shard gets tossed "
                    "out on the spot, triggering "
                    "`ImmuneSystem::record_corrupted_shard` (`-0.35` trust, "
                    "with automatic quarantine after 3 strikes or trust "
                    "`< 0.25`) while backfilling the next-best candidate from "
                    "`shard_candidates`. The very instant `valid_count >= 6`, "
                    "the loop breaks and ignores any slower stragglers!",
                    "**Step 5: RS Reconstruction, AEAD Decryption, and Background Self-Healing (~2 to 6 ms).** "
                    "Those 6 verified shards jump into `spawn_blocking` for "
                    "`erasure::decode` (rebuilding any missing data shards in "
                    "GF(2⁸) and double-checking their BLAKE3 digests) followed "
                    "by `sse_key.decrypt` against the stripe's bound AAD. If "
                    "any shard failed BLAKE3 during the read, S3-Hive still "
                    "hands the verified plaintext straight to the client while "
                    "quietly spawning `org.heal_swarm()` in the background to "
                    "overwrite the bad shard on disk.",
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
                        "0.05 to 0.25 ms",
                        "Zero disk, zero network; O(1) `Bytes::clone`",
                        "Pure in-memory read; immune to peer outages once warmed.",
                    ],
                    [
                        "`GetObject` / `206 Range` (LAN Hedged Quorum)",
                        "3 to 12 ms",
                        "8 speculative shard reads; stops at first 6 valid BLAKE3 hits",
                        "Tolerates up to 4 dead, slow, bit-rotted, or Byzantine peers transparently.",
                    ],
                    [
                        "`GetObject` (WAN `iroh` QUIC + Cloud Witness)",
                        "25 to 95 ms",
                        "Fast LAN peers win first; offsite witness fills gap if laptops sleep",
                        "Returns HTTP `503 QuorumUnavailable` only if `< k` healthy shards exist across entire colony.",
                    ],
                    [
                        "`PutObject` (16 MiB / 4 Stripes, RS(6,4))",
                        "25 to 140 ms",
                        "4 stripes × (AES-GCM + RS(6,4) + 10 parallel atomic shard writes) + 1 `redb` commit",
                        "Commits if `>= 6/10` shards persist per stripe (Macrophages heal remainder); aborts cleanly with zero orphan catalog entry if `< 6`.",
                    ],
                ],
            ),
            h3("Quick Recap: What Just Happened?"),
            p(
                "Before we zoom into the math, here's the short version of "
                "everything we just put on the table:"
            ),
            bullets(
                [
                    "**No boss means no single point of stalling.** Every "
                    "S3-Hive node runs the same `HiveOrganism` binary and "
                    "coordinates through local signals (stigmergy) and HLC "
                    "gossip instead of a fragile Raft leader.",
                    "**Every device plays to its strengths.** Always-on Macs, "
                    "NAS boxes, and encrypted Cloud Witnesses hold shards, "
                    "while phones join as `ClientOnly` browsers so pocket "
                    "sleep never triggers false alarms.",
                    "**Writes protect the catalog.** A `PutObject` only commits "
                    "to `catalog.redb` once at least `k` shards survive per "
                    "stripe; reads fan out speculatively (`6 + 2 = 8`) and "
                    "stop the moment 6 BLAKE3-verified shards arrive.",
                    "**Corrupted shards trigger instant self-defense.** Bad "
                    "bytes get dropped before reconstruction, dock the "
                    "offending peer's trust by `-0.35`, and kick off "
                    "background Macrophage healing.",
                ]
            ),
            p(
                "Pause for a second on that last point: S3-Hive can lose four "
                "entire machines (or lose two drives and suffer two silently "
                "corrupted disks at the exact same moment) and still hand back "
                "every byte of your 4K video in milliseconds while using only "
                "1.67× raw disk space. How does that algebraic trick pull off "
                "bit-exact recovery without floating-point rounding bugs or "
                "multi-gigabyte RAM spikes? Grab a fresh coffee, and let's step "
                "into Chapter 2."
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
            "Mirroring buys safety with brute-force storage overhead, whereas "
            "Reed-Solomon erasure coding turns clean algebra into fault "
            "tolerance. This chapter builds plain-English intuition for "
            "GF(2^8) byte arithmetic before walking through worked examples, "
            "shows why 4 MiB stripes make HTTP 206 video seeking instant, and "
            "traces the Byzantine verify-evict-reconstruct-reverify loop "
            "inside s3-fly-core/src/erasure.rs."
        ),
        "blocks": [
            h2("The Stained-Glass Window and the High Cost of 3× Mirroring"),
            p(
                "Every distributed storage system has to face an annoying fact "
                "of physics: disks die, laptops disappear, and stray radiation "
                "occasionally flips bits in RAM or flash memory. The oldest "
                "answer in computing is simple mirroring: save three identical "
                "copies of every file on three separate machines."
            ),
            p(
                "Three-way mirroring is wonderfully easy to explain, which is "
                "why systems like HDFS and early Ceph leaned on it so heavily. "
                "The trouble starts the moment you want cloud-grade safety "
                "without paying a triple hardware bill on personal gear."
            ),
            p(
                "Look at the grocery-bill math. Under 3× mirroring (which is "
                "really a tiny erasure code, `RS(1, 2)`), storing 10 TB of "
                "family videos and project archives eats **30 TB** of physical "
                "disk space (a 3.00× multiplier), yet your cluster only "
                "survives **2 simultaneous failures**. Lose a third machine "
                "before repair finishes, and your files are gone."
            ),
            p(
                "Now compare that with S3-Hive's default profile, `RS(6, 4)` "
                "(`ErasureProfile::eleven_nines()`). Those exact same 10 TB of "
                "files take only **16.67 TB** of raw disk space (a 1.67× "
                "overhead ratio, nearly half the hardware cost of 3× "
                "mirroring!), while surviving up to **4 simultaneous device "
                "failures** (twice the safety margin!)."
            ),
            analogy(
                "The Shattered Stained-Glass Window and Polynomial Magic",
                "Picture a priceless cathedral stained-glass window. With 3× "
                "mirroring, you commission three identical copies and lock them "
                "in three warehouses. You pay triple for the glass, and if two "
                "warehouses burn down while a hailstorm smashes the third, the "
                "artwork is lost forever.\n\n"
                "Reed-Solomon erasure coding works like an algebraic "
                "stained-glass window. Imagine packing six equal chunks of your "
                "file into the six coefficients of a degree-5 polynomial: "
                "P(x) = d₀ + d₁x + d₂x² + d₃x³ + d₄x⁴ + d₅x⁵. Remember a neat "
                "rule from school algebra: any two points lock down a straight "
                "line (degree 1), any three points lock down a parabola "
                "(degree 2), and any six distinct points lock down a degree-5 "
                "curve. Evaluate P(x) at ten different coordinates and hand one "
                "pane of glass to each of ten peers. Now smash any four panes "
                "(data panes, parity panes, or any mix of both), and the six "
                "surviving pieces still lock down the exact curve and restore "
                "every single pixel of the original window.",
            ),
            p(
                "In S3-Hive, that algebraic dispersion never swallows a huge "
                "multi-gigabyte file in one gulp. As Figure 2-1 shows, every "
                "object first gets sliced into fixed 4 MiB slabs, each slab "
                "gets its own encryption wrap, and only then does each slab "
                "split into six data shards and four parity shards across "
                "separate failure zones."
            ),
            fig(
                "assets/plate_reed_solomon.jpg",
                "Figure 2-1: Striped Reed-Solomon dispersion, slicing a 4K media object into 4 MiB slabs before dispersing each slab into 6 data and 4 parity shards.",
                "plate",
            ),
            h2("Arithmetic Without Overflow: Inside the Galois Field GF(2⁸)"),
            h3("Plain-English Intuition: Math on a Wrap-Around Clock"),
            p(
                "Before a single Greek symbol shows up, let's build a clear "
                "mental picture of *why* Reed-Solomon needs its own special "
                "arithmetic. Imagine tearing a treasured family recipe book "
                "into six equal note cards, then writing four extra coded "
                "\"hint\" cards by mixing numbers from the first six cards so "
                "that any six cards out of the ten can rebuild the whole recipe."
            ),
            p(
                "If you try doing that mixing with regular numbers, two "
                "annoying problems wreck everything right away. First, regular "
                "multiplication blows numbers up: multiplying an 8-bit byte "
                "(0 to 255) by a big number produces a giant result that no "
                "longer fits on a single-byte card, so your parity shards swell "
                "bigger than your data shards. Second, regular division creates "
                "messy decimals like `1 / 3 = 0.333333...`. Computers round "
                "those decimals off, and a single tiny rounding error turns an "
                "encrypted 4K video frame into unrecoverable static!"
            ),
            p(
                "Think of a 12-hour wall clock instead. On a clock, `10 + 5` "
                "doesn't overflow off the dial; it wraps neatly back around to "
                "`3`. Mathematicians built a similar 256-value wrap-around "
                "universe specifically for bytes, where adding, subtracting, "
                "multiplying, and dividing **always** land cleanly inside "
                "exactly one byte (`0x00` to `0xFF`) with **zero rounding "
                "errors**, and every nonzero byte can be cleanly divided back "
                "out."
            ),
            p(
                "Why does ordinary math fail here specifically? With plain "
                "integers, evaluating *d*₅*x*⁵ at *x* = 10 multiplies an 8-bit "
                "byte by 100,000, blowing straight past 8 bits. With IEEE-754 "
                "floating-point numbers, dividing by matrix pivots during "
                "Gaussian elimination adds tiny rounding dust (around 10⁻¹⁶), "
                "corrupting exact ciphertext bytes. Erasure coding demands a "
                "finite number system where every result fits in **exactly one "
                "byte (`0x00`..`0xFF`)** and every nonzero byte has an exact "
                "multiplicative inverse."
            ),
            p(
                "Évariste Galois gave us that exact structure back in 1830: the "
                "finite field **GF(2⁸)** (also written 𝔽₂₅₆). Instead of "
                "treating a byte as an ordinary count from 0 to 255, GF(2⁸) "
                "treats its eight bits (*b*₇, *b*₆, *b*₅, *b*₄, *b*₃, *b*₂, "
                "*b*₁, *b*₀) as the on/off switches (coefficients) of a tiny "
                "binary polynomial of degree at most 7 whose coefficients live "
                "in GF(2) (arithmetic modulo 2):"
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
                "You might wonder: why can't we just use ordinary clock "
                "arithmetic modulo 256? Because 256 isn't prime (it's 2⁸). In "
                "ordinary mod-256 arithmetic, even numbers like `2` have no "
                "multiplicative inverse at all (`2 · y ≡ 1 mod 256` has zero "
                "solutions!), which makes inverting recovery matrices "
                "impossible."
            ),
            p(
                "Working modulo a degree-8 *irreducible* polynomial (one that "
                "can't be factored into smaller binary polynomials, just like a "
                "prime number) fixes that cleanly and turns all 256 bytes into "
                "a true mathematical field. S3-Hive's erasure crate "
                "(`reed_solomon_erasure::galois_8::ReedSolomon`) uses the "
                "classic primitive polynomial *x*⁸ + *x*⁴ + *x*³ + *x*² + 1 "
                "(`0x11D`), while AES encryption uses *x*⁸ + *x*⁴ + *x*³ + *x* "
                "+ 1 (`0x11B`). Both are degree-8 irreducible polynomials that "
                "build equivalent copies of GF(2⁸)."
            ),
            h3("Worked Byte-Level Example: Addition and Multiplication in GF(2⁸)"),
            p(
                "Here's the delightful surprise: adding and subtracting in "
                "GF(2⁸) is wildly fast because polynomial coefficients add "
                "modulo 2 with **zero carries**. Both addition and subtraction "
                "boil down to a single bitwise **XOR (`^`)**, and every byte "
                "cancels itself out (*a* ⊕ *a* = 0)! Try it with two bytes, "
                "`0x53` (`0101_0011`, which is *x*⁶ + *x*⁴ + *x* + 1) and "
                "`0xCA` (`1100_1010`, which is *x*⁷ + *x*⁶ + *x*³ + *x*):"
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
                "Multiplication is almost as tidy. Multiplying any byte by "
                "`0x02` (the polynomial *x*) shifts all its bits left by one "
                "spot. If the top bit (*x*⁷) was `0`, nothing spilled out and "
                "you're done! If the top bit was `1`, shifting creates an *x*⁸ "
                "term, so we wrap it right back into 8 bits modulo "
                "*x*⁸ + *x*⁴ + *x*³ + *x*² + 1 by dropping *x*⁸ and XORing the "
                "remaining 8 bits with **`0x1D`** (`0001_1101`, meaning "
                "*x*⁴ + *x*³ + *x*² + 1)."
            ),
            p(
                "Let's walk through `0x57` times `0x13` (`0001_0011` = "
                "`0x10 ⊕ 0x02 ⊕ 0x01`) one step at a time:"
            ),
            bullets(
                [
                    "**× 0x01:** `0x57` (`0101_0111`)",
                    "**× 0x02:** `0x57 << 1 = 0xAE` (`1010_1110`; MSB of `0x57` was `0`, so no wrap needed)",
                    "**× 0x04:** `(0xAE << 1) & 0xFF = 0x5C`, and since the MSB of `0xAE` was `1`, wrap with `0x1D`: `0x5C ^ 0x1D = 0x41` (`0100_0001`)",
                    "**× 0x08:** `0x41 << 1 = 0x82` (`1000_0010`; MSB of `0x41` was `0`)",
                    "**× 0x10:** `(0x82 << 1) & 0xFF = 0x04`, and since the MSB of `0x82` was `1`, wrap with `0x1D`: `0x04 ^ 0x1D = 0x19` (`0001_1001`)",
                    "**Combine the terms for `0x13 = 0x10 ⊕ 0x02 ⊕ 0x01`:** `0x19 ^ 0xAE ^ 0x57 = 0xB7 ^ 0x57 =` **`0xE0`**!",
                ]
            ),
            p(
                "Look at what just happened: every single intermediate number "
                "and the final answer stayed comfortably inside 8 bits, nothing "
                "overflowed, and the whole thing is 100% reversible. Because "
                "`0x13` has a unique inverse in GF(2⁸), multiplying `0xE0` by "
                "`inv(0x13)` gives you back the exact byte `0x57` without "
                "losing a single bit."
            ),
            h3("Systematic Vandermonde Matrices and Zero-Overhead Reconstruction"),
            p(
                "To turn *k* = 6 data shards (*D*₀, ..., *D*₅) into *n* = 10 "
                "total shards (*D*₀, ..., *D*₅, *P*₀, ..., *P*₃), S3-Hive uses "
                "a **systematic** Vandermonde-derived generator matrix *G* ∈ "
                "GF(2⁸)¹⁰ˣ⁶. \"Systematic\" simply means the top 6 × 6 block of "
                "*G* is the identity matrix *I*₆, so your six original data "
                "shards stay completely untouched. Only the bottom 4 × 6 parity "
                "rows blend them together in GF(2⁸):"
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
                "Because *G* comes from a Vandermonde construction over "
                "GF(2⁸), **any** *k* = 6 rows left standing after losing 4 "
                "arbitrary shards form an invertible 6 × 6 submatrix *G*'. "
                "When S3-Hive calls `rs.reconstruct(&mut shards)`, it inverts "
                "that tiny 6 × 6 matrix once per stripe (taking only "
                "microseconds) and applies it across all *L* byte positions."
            ),
            p(
                "Better yet, on a normal healthy read where all 6 data shards "
                "`D0..D5` show up first, reconstruction does **zero** matrix "
                "math at all. S3-Hive just stitches the six verified slices "
                "straight together!"
            ),
            clever(
                "Multi-Gigabyte-Per-Second GF(2⁸) via SIMD Nibble Shuffles",
                "Running eight shift-and-XOR steps per byte in a plain scalar "
                "loop would crawl along at ~80 MB/s. So how does "
                "`reed-solomon-erasure` encode and decode a 4 MiB stripe in "
                "roughly 2 milliseconds on an Apple Silicon Mac or x86 laptop?\n\n"
                "Because GF(2⁸) multiplication distributes over XOR, every byte "
                "`b` splits neatly into a 4-bit low half (`b & 0x0F`, a "
                "\"nibble\") and a 4-bit high half (`b >> 4`). Multiplying an "
                "entire 16-byte or 32-byte SIMD vector by a fixed matrix "
                "coefficient `c` takes just two tiny 16-entry in-register "
                "lookup tables (`vqtbl1q_u8` on Apple Silicon NEON or "
                "`vpshufb` on x86 AVX2) plus one vector XOR. That processes 16 "
                "to 32 bytes in about 3 clock cycles with zero cache misses!",
            ),
            h2("Why Naive Erasure Coding Breaks 4K Video and How 4 MiB Stripes Fix It"),
            p(
                "Imagine picking up a 500-page paperback just to re-read one "
                "funny paragraph on page 312, only to have a grumpy librarian "
                "force you to read pages 1 through 500 out loud first. Sounds "
                "ridiculous, right? Yet that's exactly what happens when "
                "someone wires Reed-Solomon into an S3 server naively by "
                "encoding each whole file as one giant block."
            ),
            p(
                "For a 50 KiB JSON settings file, encoding the whole file at "
                "once works fine. Now drop a 4 GiB 4K ProRes vacation video "
                "into that same bucket and open it in QuickTime or a browser "
                "`<video>` player. Two painful disasters hit immediately:"
            ),
            bullets(
                [
                    "**Memory explosion:** Encrypting and RS-encoding a 4 GiB "
                    "block in one piece forces the server to hold 4 GiB of "
                    "plaintext plus 6.67 GiB of shard buffers in RAM at once, "
                    "crashing a 16 GiB laptop with an instant out-of-memory kill.",
                    "**Broken video scrubbing:** When you drag the playhead to "
                    "minute 28, your browser sends an HTTP `Range: bytes=...` "
                    "request asking for just a 2 MiB slice in the middle of the "
                    "movie. If the whole movie lives inside one AES-256-GCM "
                    "ciphertext and one RS(6,4) block, the server has to fetch "
                    "all 4 GiB of shards over the network, RS-decode 4 GiB, "
                    "verify a single GCM tag sitting at byte 4,294,967,295, and "
                    "throw away 99.95% of the bytes just to play two seconds of "
                    "video!",
                ]
            ),
            p(
                "S3-Hive solves both headaches by slicing every object into "
                "bounded, independently authenticated **4 MiB stripes** "
                "(`DEFAULT_STRIPE_SIZE = 4 * 1024 * 1024` in "
                "`crates/s3-fly-core/src/types.rs`). As shown in Figure 2-2, "
                "each stripe gets its own fresh CSPRNG 96-bit AES-256-GCM nonce "
                "and cryptographically locks its position into the AEAD "
                "Associated Authenticated Data (`AAD = "
                "{bucket}/{key}/{version_id}#s={stripe_index}`)."
            ),
            p(
                "Binding `#s={stripe_index}` into the AAD is a small detail "
                "that prevents a sneaky attack. Without it, a malicious peer "
                "could swap Stripe #2 with Stripe #0 from the exact same file, "
                "and both GCM tags would still pass!"
            ),
            fig(
                "../diagrams/02-striped-reed-solomon.svg",
                "Figure 2-2: End-to-end 4 MiB striped RS(6,4) encryption, Vandermonde encoding, zone-diverse placement, and O(1) HTTP 206 video range seek.",
                "wide",
            ),
            h3("Worked O(1) HTTP 206 Range Seek: Range: bytes=9437184-11534335"),
            p(
                "Let's trace a real video scrub through S3-Hive's range engine. "
                "Suppose a player asks for a 2 MiB slice starting at the 9 MiB "
                "mark (`Range: bytes=9437184-11534335`). Listing 2-1 shows the "
                "exact `StripeDescriptor` struct and the interval filter "
                "`ObjectMetadata::stripes_for_range` in "
                "`crates/s3-fly-core/src/types.rs`."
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
                "With `DEFAULT_STRIPE_SIZE = 4,194,304` bytes (4 MiB), the "
                "first four stripes cover these exact inclusive plaintext byte "
                "ranges:"
            ),
            bullets(
                [
                    "**Stripe #0:** `[0 ..= 4,194,303]` (0 to 4 MiB): `st_end < 9,437,184` -> **skipped**",
                    "**Stripe #1:** `[4,194,304 ..= 8,388,607]` (4 to 8 MiB): `st_end < 9,437,184` -> **skipped**",
                    "**Stripe #2:** `[8,388,608 ..= 12,582,911]` (8 to 12 MiB): `8,388,608 <= 11,534,335` AND `12,582,911 >= 9,437,184` -> **MATCH!**",
                    "**Stripe #3:** `[12,582,912 ..= 16,777,215]` (12 to 16 MiB): `st_start > 11,534,335` -> **skipped**",
                ]
            ),
            p(
                "Inside `HiveOrganism::get_object_range_for_viewer`, S3-Hive "
                "fetches and decodes **only Stripe #2**: six `~699 KiB` shards "
                "totaling 4.00 MiB of ciphertext (4,194,304 bytes of plaintext "
                "plus the 16-byte GCM authentication tag = 4,194,320 encoded "
                "bytes, or 699,054 bytes per shard)."
            ),
            p(
                "Once Stripe #2 is decrypted, S3-Hive slices it locally from "
                "`local_from = 9,437,184 - 8,388,608 = 1,048,576` through "
                "`local_to = 11,534,335 - 8,388,608 = 3,145,727` and sends back "
                "HTTP `206 Partial Content`, "
                "`Content-Range: bytes 9437184-11534335/16777216`, and the "
                "debug header `x-hive-stripes-decoded: 1`. On the 16 MiB file "
                "in Figure 2-2, decoding 1 of 4 stripes cuts network and CPU "
                "work by **75.0%**. On a 1 GiB 4K movie (256 stripes), decoding "
                "1 of 256 stripes saves **99.61%** of the bandwidth (4 MiB "
                "instead of 1,024 MiB), making scrubbing feel instant!"
            ),
            h2("Walking Through s3-fly-core/src/erasure.rs"),
            p(
                "Now let's open `crates/s3-fly-core/src/erasure.rs` and read "
                "the actual production Rust code for encoding, Byzantine-safe "
                "decoding, and Macrophage healing. Almost every guardrail in "
                "this file exists because of a real distributed edge case."
            ),
            h3("Zero-Inline-Header Shard Framing and the Zero-Byte Object Edge Case"),
            p(
                "Many object stores prepend a custom binary header (magic "
                "bytes, stripe length, shard index, checksum) inside every "
                "shard file on disk. S3-Hive takes the opposite route with "
                "**zero-inline-header shard framing**: every `.shard` file "
                "holds pure, raw Reed-Solomon bytes and nothing else."
            ),
            p(
                "That keeps things remarkably clean for two reasons. First, "
                "pure raw bytes give deterministic content-addressed "
                "deduplication and let plain S3 Cloud Witness buckets store "
                "opaque blobs without understanding S3-Hive's internals. "
                "Second, `StripeDescriptor.encoded_len` in the ACID catalog "
                "already remembers the exact pre-padding length so `decode` can "
                "trim trailing zero padding cleanly with "
                "`out.truncate(original_len)`."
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
                "In the S3 world, apps like the AWS Console, Cyberduck, and "
                "S3-Hive's own desktop browser represent empty folders by "
                "uploading a **0-byte object** whose key ends with `/` (for "
                "example, `photos/2026/`). If you run `0usize.div_ceil(6)`, you "
                "get `0`, and `reed_solomon_erasure::ReedSolomon::encode` "
                "promptly rejects zero-length shards with `Error::EmptyShard`!\n\n"
                "Those four lines inside `encode` (`if original_len == 0 { 1 } "
                "else { original_len.div_ceil(k) }`) disarm that trap cleanly. "
                "Even an empty unencrypted payload (or a 16-byte encrypted GCM "
                "tag) always produces ten uniform non-empty shards with valid "
                "BLAKE3 hashes, uniform placement, uniform Macrophage "
                "scrubbing, and an exact round-trip via `out.truncate(0)`.",
            ),
            h3("The Byzantine Verify-Evict-Reconstruct-Reverify Decode Loop"),
            p(
                "Here is a sneaky gotcha that trips up plenty of experienced "
                "engineers: **plain Reed-Solomon erasure coding is NOT "
                "Byzantine fault tolerant!** Erasure coding only handles "
                "*known* absences (erasures), where missing slots are labeled "
                "`None` and every shard marked `Some(bytes)` is assumed honest."
            ),
            p(
                "Think back to our recipe cards. If a friend lost card #2, "
                "you know it's missing and can solve for it cleanly. If a "
                "prankster secretly scribbles over a number on card #1 and "
                "hands it to you with a straight face, the algebra trusts that "
                "lying card and spreads the poison into every rebuilt card!"
            ),
            p(
                "S3-Hive upgrades Reed-Solomon to full **Byzantine and bit-rot "
                "immunity** by wrapping every decode in a four-phase "
                "cryptographic verification loop returning `DecodeOutcome` "
                "(Listing 2-3):"
            ),
            bullets(
                [
                    "**Phase 1 (Verify and Evict):** Hash every present shard "
                    "with `blake3_hex(bytes)` and compare it against "
                    "`expected_hashes[idx]`. Any mismatch gets logged in "
                    "`corrupted_indices` and kicked out (`*slot = None`), "
                    "turning a silent lie into a clean erasure!",
                    "**Phase 2 (Quorum Check):** Confirm at least `k` honest "
                    "shards remain; otherwise fail fast with "
                    "`QuorumUnavailable`.",
                    "**Phase 3 (GF(2⁸) Reconstruction):** Run "
                    "`rs.reconstruct(&mut shards)` to regenerate every missing "
                    "and evicted shard algebraically.",
                    "**Phase 4 (Re-Verify):** Hash every freshly reconstructed "
                    "shard against `expected_hashes[idx]` before assembling the "
                    "output buffer, catching even stray memory flips during "
                    "matrix inversion!",
                ]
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
                "You can see this tested under fire in "
                "`rs_6_4_survives_four_missing_and_corrupted_shards` at the "
                "bottom of `erasure.rs`. That test kills two hosts at once "
                "(`partial[0] = None; partial[3] = None`), flips bits inside a "
                "data shard (`partial[1][0] ^= 0xFF`), and tampers with a "
                "parity shard (`partial[7][5] ^= 0xAA`). `decode` spots `[1, "
                "7]` in `corrupted_indices`, rebuilds `[0, 1, 3, 7]`, "
                "re-verifies all four BLAKE3 hashes, and returns 100% intact "
                "bytes. Its sister function `heal_shards` runs the exact same "
                "four-phase loop for the background Macrophage scrubber."
            ),
            h3("Two-Level BLAKE3 Binary Merkle Integrity"),
            p(
                "Every shard's content-addressed name is its 256-bit BLAKE3 "
                "digest (`blake3_hex`). Next, `merkle_root(&shard_hashes)` in "
                "`crates/s3-fly-core/src/crypto.rs` (Listing 2-4) pairs those "
                "hashes up bottom-to-top into one 32-byte binary Merkle root "
                "(duplicating the last leaf whenever a level has an odd count, "
                "just like Bitcoin's Merkle tree)."
            ),
            p(
                "For multi-stripe files, S3-Hive runs `merkle_root` a second "
                "time across all `stripe_roots`. That folds every single bit of "
                "a multi-gigabyte archive into one compact 64-character "
                "`ObjectMetadata.blake3_root` stored in `catalog.redb` and "
                "shown to clients."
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
                "Of course, not everyone starts out with ten storage-eligible "
                "machines on day one. A developer kicking the tires in Docker "
                "might spin up 5 containers (`RS(3, 2)`), a small home office "
                "might pool 6 boxes (`RS(4, 2)` `compact()`), a full family "
                "plus witness colony runs 10 nodes (`RS(6, 4)` "
                "`eleven_nines()`), and a larger 12 to 14 node lab can push "
                "storage overhead down to 1.50× or 1.40× with `RS(8, 4)` "
                "(`high_efficiency()`) or `RS(10, 4)`."
            ),
            p(
                "Figure 2-3 and Table 2-1 put all of S3-Hive's candidate "
                "profiles side by side, matching what the `recommend_profile` "
                "optimizer evaluates at runtime."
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
                "Hold On: Do Not Fall in Love With That Right-Hand Column Yet!",
                "Look at those dazzling numbers in Figure 2-3 and Table 2-1: "
                "19.8 nines for `RS(6, 4)`! Even tiny `RS(3, 2)` claims 11.2 "
                "nines! Before you break out the champagne, ask a skeptical "
                "engineer's question: if you plug ten mini-PCs into the exact "
                "same basement power strip and scatter `RS(6, 4)` shards across "
                "them, what are your *real* odds of losing everything this year?\n\n"
                "Spoiler: nowhere near 10⁻¹⁹. You're closer to 10⁻² (barely "
                "two nines!). In Chapter 3, we toss out the comforting myth "
                "of independent failures and build S3-Hive's brutally honest "
                "durability and availability engine.",
            ),
            h3("Quick Recap: What Just Happened?"),
            p(
                "Here are the four big takeaways to keep in your back pocket "
                "from Chapter 2:"
            ),
            bullets(
                [
                    "**Erasure coding beats mirroring on both cost and safety.** "
                    "`RS(6, 4)` cuts disk overhead from 3.00× down to 1.67× "
                    "while doubling survival from 2 to 4 simultaneous losses.",
                    "**GF(2⁸) keeps every byte exact.** By working with binary "
                    "polynomials modulo `0x11D`, addition is a single XOR, "
                    "values never overflow 8 bits, and SIMD nibble shuffles "
                    "blast through 4 MiB stripes in ~2 milliseconds.",
                    "**4 MiB stripes save RAM and unlock instant video seeks.** "
                    "Each stripe gets its own AES-256-GCM nonce and position-bound "
                    "AAD, letting a 2 MiB scrub inside a 1 GiB movie skip "
                    "99.61% of the file.",
                    "**BLAKE3 turns Reed-Solomon Byzantine-safe.** Hashing "
                    "shards before and after `rs.reconstruct` turns silent "
                    "bit-rot and lying peers into clean erasures that can't "
                    "poison the output.",
                ]
            ),
            p(
                "Now that we know how the algebra protects every stripe, let's "
                "figure out how safe those shards *actually* are once real "
                "laptops go to sleep and real power strips trip. On to Chapter 3!"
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
            "Eleven-nines durability slogans often hide shared power strips "
            "and sleeping laptops behind clean textbook formulas. This "
            "chapter builds plain-English intuition for the race between "
            "drive failures and self-healing, derives the Markov MTTDL model "
            "and S3-Hive's log10 floating-point safeguard, walks through the "
            "exact Poisson-Binomial DP solver for mixed fleets, and shows how "
            "correlated failure floors keep telemetry honest."
        ),
        "blocks": [
            h2("The Dirty Secret Behind Eleven-Nines Marketing"),
            p(
                "In storage engineering, \"eleven nines\" (`99.999999999%` "
                "annual durability) gets tossed around like a badge of honor. "
                "In human terms, eleven nines means your annual odds of losing "
                "an object are at most 10⁻¹¹. Put ten million family photos in "
                "that bucket, and you'd expect to lose at most one single photo "
                "every ten thousand years."
            ),
            p(
                "Almost every distributed storage README on the internet gladly "
                "plugs `k` and `m` into a textbook Markov formula and slaps "
                "`99.9999999999999%` onto its status screen. There's just one "
                "giant catch: those formulas quietly assume **Independent and "
                "Identically Distributed (IID)** failures."
            ),
            p(
                "IID math pretends that if Drive A dies at 2:14 AM, Drive B "
                "sitting two inches away in the exact same closet has zero "
                "extra chance of dying at 2:14 AM. Anyone who has owned real "
                "computers knows failures love company! Drives from the same "
                "factory batch share firmware bugs and wear out together; "
                "machines plugged into one home breaker share lightning surges "
                "and house fires; peers on the same ISP go dark together when "
                "a backhoe slices the street fiber; and a family's laptops all "
                "snap shut at midnight."
            ),
            p(
                "S3-Hive refuses to flatter you with fake green checkmarks. "
                "Inside `crates/s3-fly-core/src/durability.rs`, every "
                "`DurabilityReport` reports **two** separate durability figures "
                "side by side: `durability_nines` (the theoretical IID Markov "
                "upper bound) and `effective_durability_nines` (the realistic "
                "figure penalized for zone count, drive age, and sleep churn), "
                "paired with a blunt `quorum_warning` whenever your physical "
                "setup can't back up the algebra. First, let's see where the "
                "classic Markov model comes from, and catch a subtle "
                "floating-point bug along the way."
            ),
            h2("Deriving the Continuous-Time Markov Birth-Death MTTDL Model"),
            h3("Plain-English Intuition: The Race Between Breaking and Fixing"),
            p(
                "Before we bring out the symbols, picture your stored data as a "
                "small fleet of 10 backup drives (`RS(6, 4)`), with an "
                "automated repair crew (S3-Hive's Macrophage) standing by. "
                "Every year, an individual drive has a small chance of dying, "
                "say 2%. When one drive fails, you haven't lost any data yet, "
                "because you still have 9 healthy shards and only need 6."
            ),
            p(
                "Now the clock starts ticking! You only lose data if **four "
                "more drives die before the repair crew can rebuild the missing "
                "ones**. Durability is simply a tug-of-war between two speeds: "
                "how fast drives break, and how fast your healer replaces them."
            ),
            p(
                "That simple race explains almost everything in storage "
                "reliability. Carrying one extra parity shard means one *more* "
                "unlucky failure has to land inside the exact same short repair "
                "window, which boosts your survival odds by tens of thousands "
                "of times! On the flip side, if your repair crew slows down by "
                "10×, bad luck gets 10× more time to strike at *every single "
                "step* of that unlucky streak."
            ),
            p(
                "Now let's write that exact race down mathematically. Take one "
                "stripe encoded with `RS(k, m)` across *n* = *k* + *m* "
                "independent failure domains. At any instant, the stripe sits "
                "in one of *m* + 2 states counting how many shards are "
                "currently missing: State `0` (all *n* shards healthy), State "
                "`1` (one shard gone, *n* − 1 left), up to State `m` (*m* "
                "shards gone, hanging onto the *k*-shard minimum), and finally "
                "State `m + 1`, the **absorbing data-loss state** where fewer "
                "than *k* shards remain and recovery is impossible."
            ),
            p(
                "The stripe steps rightward whenever a healthy shard dies and "
                "steps leftward whenever the Macrophage heals a missing shard "
                "onto a healthy peer. If each drive has an Annual Failure Rate "
                "AFR (say `0.02`, or 2% per year across 8,760 hours), the "
                "hourly failure rate per shard is λ = AFR / 8760. From State "
                "*i*, any of the *n* − *i* healthy shards could fail next, so "
                "the rightward rate is (*n* − *i*)λ. Meanwhile, if the "
                "Macrophage repairs a missing shard in Mean Time To Repair MTTR "
                "hours, the leftward healing rate is μ = 1 / MTTR."
            ),
            p(
                "In any healthy swarm, healing happens way faster than disks "
                "die (μ ≫ *n*λ, roughly five orders of magnitude faster at "
                "1-hour repair and 2% AFR). Under that classic birth-death "
                "timescale split, the Mean Time To Data Loss (MTTDL) in hours "
                "equals the product of the *m* + 1 rightward failure steps "
                "balanced against the *m* leftward healing steps:"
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
                "Check those exponents: they confirm our tug-of-war intuition "
                "to the letter! Adding **one extra parity shard** (*m* -> *m* + "
                "1) multiplies MTTDL by roughly μ / (*k*λ) ≈ 70,000×, adding "
                "nearly **4.8 full nines** in a single move. Conversely, "
                "letting repair slow down by 10× (raising MTTR from 1 hour to "
                "10 hours) shrinks μᵐ by 10ᵐ, erasing **four entire nines** "
                "(*m* = 4) on `RS(6, 4)` without a single extra drive failing!"
            ),
            h3("The Log10-Space Arithmetic Trick That Defeats IEEE-754 Underflow"),
            p(
                "If you type that MTTDL equation straight into naive "
                "floating-point Rust (`mu.powi(m) / (lambda.powi(m + 1) * "
                "falling_factorial)` followed by `1.0 - (-1.0 / "
                "mttdl_years).exp()`), you get an unpleasant surprise: your "
                "code silently spits out **infinity (`inf`) or `NaN`** the "
                "moment durability crosses about 15.9 nines!"
            ),
            p(
                "Listing 3-1 shows how `compute_durability_report` in "
                "`crates/s3-fly-core/src/durability.rs` dodges every overflow, "
                "underflow, and cancellation trap by doing the heavy lifting in "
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
                "A 64-bit IEEE-754 float (`f64`) only carries 53 bits of "
                "precision, which equals log₁₀(2⁵³) ≈ 15.95 decimal digits. "
                "When MTTDL_years hits 6.09 × 10¹⁹ (which happens right away "
                "for `RS(6, 4)` at 1-hour repair!), *x* = 1 / MTTDL ≈ 1.64 × "
                "10⁻²⁰ is ten thousand times smaller than machine epsilon "
                "(2.22 × 10⁻¹⁶).\n\n"
                "So `(-x).exp()` rounds straight to exact `1.0`, `1.0 - 1.0` "
                "turns into `0.0`, and `-0.0_f64.log10()` explodes into `inf`! "
                "By turning products and powers into simple log10 additions "
                "and switching to the first-order Taylor identity 1 − e⁻ˣ ≈ "
                "*x* = 10^(−log₁₀(MTTDL)) whenever `log10_mttdl_years > 6.0` "
                "(relative error under 5 × 10⁻⁷!), S3-Hive calculates "
                "durability nines smoothly all the way to 30 nines without "
                "a single overflow or precision hiccup.",
            ),
            h2("Worked Numerical Proof: RS(6, 4) Durability and Read Availability"),
            p(
                "Let's grab a scratch pad and plug S3-Hive's baseline test "
                "numbers (`RS(6, 4)` with `n = 10`, `k = 6`, `m = 4`, "
                "`AFR = 0.02` or 2%/yr, `MTTR = 1.0 h`, and "
                "`single_node_availability = 0.99`) straight into Listing 3-1 "
                "to check every single digit by hand:"
            ),
            bullets(
                [
                    "**Step 1: Failure and Repair Rates.** "
                    "λ = 0.02 / 8760 = 2.2831 × 10⁻⁶ hr⁻¹, giving "
                    "log₁₀(λ) = −5.64147. Repair rate μ = 1 / 1.0 = 1.0 hr⁻¹, "
                    "giving log₁₀(μ) = 0.0.",
                    "**Step 2: Falling Factorial.** "
                    "∏(10 − *i*) for *i* = 0..4 equals 10 × 9 × 8 × 7 × 6 = "
                    "30,240, so log₁₀(30,240) = 4.48058.",
                    "**Step 3: Log10 MTTDL in Hours and Years.** "
                    "log₁₀(MTTDL_hours) = 4(0.0) − 5(−5.64147) − 4.48058 = "
                    "28.20737 − 4.48058 = 23.72679. Subtracting "
                    "log₁₀(8760) = 3.94250 leaves log₁₀(MTTDL_years) = "
                    "**19.784**, or MTTDL ≈ 6.09 × 10¹⁹ years (**19.8 IID "
                    "nines** at continuous 1-hour repair, matching Figure 2-3!).",
                    "**Step 4: Sensitivity to Realistic Repair Delay.** "
                    "Watch how fast that idealized 1-hour number drops once real "
                    "life walks in. If sleeping laptops stretch MTTR to **9.3 "
                    "hours** (just one night's sleep!), 4 · log₁₀(9.3) = 3.87 "
                    "nines vanish overnight: 19.78 − 3.87 = **15.9** IID nines "
                    "(you land on the exact same ~15.9-nine mark with 4% "
                    "consumer AFR and 4-hour repair). Even with that overnight "
                    "penalty, `RS(6, 4)` still keeps almost five full orders "
                    "of magnitude of headroom above the 11-nines SLA.",
                    "**Step 5: Binomial Read Availability on 99% Commodity Hosts.** "
                    "A read only fails when *more than* *m* = 4 hosts are down "
                    "at once (*f* ∈ {5, 6, 7, 8, 9, 10}). With *q* = 0.01 and "
                    "*p* = 0.99, the biggest term *f* = 5 is "
                    "C(10, 5) · (0.01)⁵ · (0.99)⁵ = 252 × 10⁻¹⁰ × 0.95099 = "
                    "2.3965 × 10⁻⁸. Adding *f* = 6..10 contributes 2.03 × 10⁻¹⁰, "
                    "giving *P*(unavail) = 2.4168 × 10⁻⁸: an eye-popping "
                    "**7.62 nines of read availability** (`99.99999758%`, or "
                    "less than 0.8 seconds of expected downtime a year) built "
                    "out of plain 99%-uptime machines!",
                ]
            ),
            p(
                "S3-Hive's `recommend_profile` runs this exact solver across "
                "ten candidate profiles (from `RS(10, 4)` all the way down to "
                "`RS(1, 1)`). It filters out anything wider than "
                "`cluster_nodes` and picks the **lowest storage overhead** "
                "profile that clears both the 11-nines durability floor and the "
                "4-nines availability floor."
            ),
            h2("Shattering the Illusion: Sleeping Laptops and Correlated Domains"),
            p(
                "Now let's step out of the clean room of identical 99% servers "
                "and walk into an actual living room. Real home fleets break "
                "those tidy IID textbook assumptions in **three ways at once**:"
            ),
            bullets(
                [
                    "**1. The Sleeping Laptop Problem.** A MacBook Pro doesn't "
                    "stay online 99% of the time: its owner shuts the lid every "
                    "evening, lugs it to coffee shops, and flips on Airplane "
                    "Mode on flights. In `DeviceProfile::preset` (`device.rs`), "
                    "a `MacLaptop` carries a realistic `uptime_score = 0.72` "
                    "(awake about 17.3 hours a day). Put ten sleeping MacBooks "
                    "(`p = 0.72`) into `RS(6, 4)`, and the odds that 5 or more "
                    "laptops are asleep at the same time shoot up to "
                    "**11.81%**! Read availability plunges from 7.62 nines down "
                    "to **0.93 nines (88.19%)**, meaning more than one in nine "
                    "reads fail with HTTP `503 QuorumUnavailable`!",
                    "**2. Sleep-Stalled Self-Healing.** When peers nap for a "
                    "third of the day, the Macrophage can't immediately read "
                    "surviving shards or ship replacements. "
                    "`compute_realistic_durability_report` therefore stretches "
                    "repair time inversely with fleet uptime: "
                    "`effective_mttr = (mttr_hours / avg_uptime.max(0.35)).clamp(0.25, 720.0)`.",
                    "**3. Correlated Physical Failure Domains.** Stick all ten "
                    "machines inside one apartment (`distinct_failure_domains "
                    "== 1`), and one power surge, burst pipe, or break-in takes "
                    "out all ten shards in a single blow. No amount of "
                    "Reed-Solomon math on earth can rescue ten shards sitting "
                    "under the same collapsed ceiling!",
                ]
            ),
            h3("Plain-English Intuition: Reliable Anchors vs. Flaky Guests"),
            p(
                "Before we jump into the dynamic programming code for mixed "
                "fleets, try a quick everyday thought experiment. Suppose your "
                "trivia team needs at least **6 players** to compete on Friday "
                "night, and you have 10 people on the roster."
            ),
            p(
                "Six of your teammates are rock-solid locals who show up 99% of "
                "the time. The other four are busy travelers who only make it "
                "72% of the time. Notice what happens on a Friday when *all "
                "four* travelers miss the game at once: your six rock-solid "
                "locals still show up and form a complete team!"
            ),
            p(
                "Now watch what happens if you take a lazy mathematical "
                "shortcut and average everyone into \"ten players who each show "
                "up 88.4% of the time.\" That average smears the travelers' "
                "flakiness onto your rock-solid locals, pretending your "
                "dependable teammates skip 11.6% of the games too! To get the "
                "real answer, you shouldn't average them: you should bring in "
                "one teammate at a time and update a simple running scoreboard "
                "tracking the exact odds that 0, 1, 2, ..., or 10 people are "
                "absent."
            ),
            h3("Exact Poisson-Binomial Dynamic Programming for Heterogeneous Fleets"),
            p(
                "That trivia team is literally a real 10-node family hive: "
                "**2 Cloud Witnesses** (`0.999` uptime each), **2 Mac Studios** "
                "(`0.99` each), **2 Home NAS boxes** (`0.99` each), and **4 "
                "MacBook Pros** (`0.72` each). Even if all four MacBooks are "
                "closed in backpacks at 3 AM, the six always-on anchors "
                "(`0.999` and `0.99`) still form a full `k = 6` read quorum on "
                "their own! A read only stalls if at least one of those six "
                "always-on anchors *also* goes down while four laptops are "
                "asleep."
            ),
            p(
                "S3-Hive computes the **exact** offline probability curve for "
                "any arbitrary mix of machines using a clean O(*n*²) "
                "**Poisson-Binomial dynamic programming** loop. Let `dp[f]` "
                "store the probability that exactly `f` of the hosts counted so "
                "far are offline, starting with `dp[0] = 1.0`. For each "
                "storage-eligible host with uptime `up` (and offline chance "
                "`down = 1.0 - up`), we update `dp` walking backward from "
                "`f = active_n` down to `1` so every update happens right in "
                "place using just O(*n*) memory:"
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
                "Table 3-1 shows how huge that difference is on our 10-node "
                "family hive. Lazy homogeneous averaging pessimistically reports "
                "**2.49 nines** (`99.68%`), while exact Poisson-Binomial DP "
                "uncovers the truth: **3.53 nines** (`99.970%`), over ten times "
                "fewer failed reads! It also proves mathematically why pairing "
                "laptops with always-on desktops, a NAS, and a Cloud Witness "
                "changes everyday reliability completely."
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
                "Even with exact Poisson-Binomial availability solved, S3-Hive "
                "still refuses to print 15 or 19 nines of durability unless "
                "your physical layout genuinely earns it. Borrowing from the "
                "Tahoe-LAFS correlated-failure model, "
                "`compute_realistic_durability_report` (Listing 3-2) counts "
                "`distinct_failure_domains` (the number of unique `node.zone` "
                "labels across `storage_eligible` hosts) and enforces a hard "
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
                "Figure 3-1 plots that gap between comforting theory and "
                "physical reality across 1 to 10 zones. On a single site "
                "(`distinct_domains == 1`), effective durability slams into a "
                "brick wall at **2.0 nines** (a 1% yearly risk of losing the "
                "whole site), no matter how many parity shards you generate."
            ),
            p(
                "Add a second physical location (say a parent's desktop across "
                "town or one offsite Cloud Witness) and the ceiling jumps to "
                "**4.0 nines**. Once you cross the quorum-diversity mark "
                "(`distinct_domains >= k = 6`) by mixing multi-site peers with "
                "offsite encrypted Cloud Witnesses, effective durability leaps "
                "past the **11-nines SLA target**. Even then, S3-Hive caps the "
                "score honestly at **12.5 nines**, admitting that shared "
                "software bugs and human mistakes can never be driven all the "
                "way to zero by disk parity alone."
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
                    "User-Facing `quorum_warning` Guidance",
                ],
                [
                    [
                        "`eligible_count < k`",
                        "Quorum broken",
                        "Writes & reads blocked",
                        "\"Only N storage-eligible host(s) online (need k for RS(k,m) quorum): add a Mac, NAS, or Cloud Witness\"",
                    ],
                    [
                        "`distinct_domains <= 1`",
                        "`1e-2` (1%/yr)",
                        "**2.0 nines**",
                        "\"All shards share 1 failure domain: correlated site/disk loss caps real durability near ~2 nines; add an offsite peer or Cloud Witness\"",
                    ],
                    [
                        "`distinct_domains == 2`",
                        "`1e-4` (0.01%/yr)",
                        "**4.0 nines**",
                        "\"Only 2/10 distinct failure domains: co-located hosts share correlated outage risk\"",
                    ],
                    [
                        "`3 <= distinct_domains < k`",
                        "`1e-5` (0.001%/yr)",
                        "**5.0 nines**",
                        "\"Only Z/10 distinct failure domains: co-located hosts share correlated outage risk\"",
                    ],
                    [
                        "`distinct_domains >= k` & `avg_uptime < 0.85`",
                        "Scaled to `min(12.5)`",
                        "**11.0 to 12.5 nines**",
                        "\"Fleet average uptime is XX% (sleeping laptops): add an always-on NAS or Cloud Witness for 24/7 read quorum\"",
                    ],
                    [
                        "`distinct_domains >= k + m` & `avg_uptime >= 0.85`",
                        "Scaled to `min(12.5)`",
                        "**12.5 nines (Healthy)**",
                        "`None`: Full multi-zone eleven-nines durability achieved!",
                    ],
                ],
            ),
            warning(
                "Never Trust a Storage System That Hides Its Failure Domains",
                "Look at the unit test "
                "`realistic_durability_penalizes_single_failure_domain_and_warns_honestly` "
                "at the bottom of `durability.rs`. Five Mac Desktops sitting in "
                "the same zone `\"same-house\"` are forced down to "
                "`effective_durability_nines <= 2.1` with a mandatory "
                "`quorum_warning`. Spread those five machines across five "
                "separate zones and durability immediately climbs past 9 nines "
                "(and 10 zones clear 12.5 nines).\n\n"
                "Honest telemetry is a real safety feature. A flashing warning "
                "that nudges you to add a $2/month Backblaze B2 encrypted "
                "witness saves far more real photos than a cheerful green badge "
                "bragging about 19 nines on a single closet shelf.",
            ),
            h3("Quick Recap: What Just Happened?"),
            p(
                "Let's lock in the big lessons from Chapter 3 before we head "
                "down to the bare SSD:"
            ),
            bullets(
                [
                    "**Durability is a race between breaking and healing.** "
                    "One extra parity shard adds ~4.8 nines, while letting "
                    "repair time slip by 10× wipes out 4 full nines on "
                    "`RS(6, 4)`.",
                    "**Log10 math keeps `f64` honest past 15.95 nines.** "
                    "Computing MTTDL in log10 space with a Taylor fallback "
                    "stops `1.0 - exp(-x)` from collapsing into `inf`.",
                    "**Exact Poisson-Binomial DP beats lazy averaging.** "
                    "Modeling each host's real uptime proves how 6 always-on "
                    "anchors mask 4 sleeping MacBooks (3.53 nines vs. naive "
                    "2.49 nines).",
                    "**Physical zones beat paper math.** Putting every shard in "
                    "one room caps real durability at ~2 nines, so S3-Hive "
                    "reports `effective_durability_nines` and warns loudly "
                    "until you spread out.",
                ]
            ),
            p(
                "So far, our math has quietly assumed one crucial thing: once a "
                "peer accepts a shard and replies `200 OK`, those bytes will "
                "still be waiting on its SSD if someone trips over the power "
                "cord two milliseconds later. In real operating systems, "
                "though, `write()` fibs constantly, parking dirty data in "
                "volatile RAM while smiling and telling callers everything is "
                "safe. Chapter 4 dives straight into the local disk engine to "
                "see how S3-Hive survives abrupt power loss, scales ACID "
                "metadata in `redb`, streams massive uploads without running "
                "out of RAM, and sweeps away dead shards safely."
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
            "Even airtight Reed-Solomon algebra fails if local drives silently "
            "truncate shards during a blackout or corrupt their metadata on "
            "reboot. This chapter explores S3-Hive's local storage layer: "
            "crash-safe temp-fsync-rename writes across 65,536 hex folders, "
            "lock-free disk quotas, embedded ACID redb B-trees, flat-memory "
            "streaming multipart assembly, Hybrid Logical Clocks with Merkle "
            "delta gossip, the HotCache, and grace-windowed orphan garbage "
            "collection."
        ),
        "blocks": [
            h2("The Silent Killer: Why std::fs::write Destroys Data on Power Loss"),
            h3("Plain-English Intuition: The Bank Teller's Scratch Pad"),
            p(
                "Picture a bank teller updating your account balance on a "
                "single paper ledger during a thunderstorm. If the teller "
                "erases your old balance, writes half of the new number, and "
                "the lights go out, nobody knows what your balance really was "
                "when the generator kicks on!"
            ),
            p(
                "A careful teller never scribbles over the only official page. "
                "Instead, they write the new record onto a fresh scratch sheet, "
                "double-check every digit, wait for the ink to dry, and then "
                "swap the finished page into the binder in one instant motion. "
                "If the lights flicker at any moment before that swap, the "
                "official binder stays untouched; after the swap, the complete "
                "new page is safely in place."
            ),
            p(
                "Ask a developer in a hurry to save a 699 KiB shard in Rust, "
                "and they'll naturally write `std::fs::write(&target, data)?`. "
                "On a sunny afternoon with a polite shutdown, it works every "
                "time. Now yank the power plug out of a Mac mini four "
                "milliseconds after `std::fs::write` returns `Ok(())`."
            ),
            p(
                "Modern filesystems (Apple's APFS, Linux ext4, XFS, and "
                "Windows NTFS) aggressively reorder metadata updates and data "
                "flushes in the OS page cache to go faster. Calling "
                "`std::fs::write` opens the path with `O_CREAT | O_TRUNC`, "
                "copies bytes into kernel RAM, and closes the file *without* "
                "telling the SSD controller to flush its volatile DRAM cache "
                "down to NAND flash. Lose power before that flush finishes, and "
                "your rebooted node wakes up to one of two quiet horrors: a "
                "**0-byte empty file** (the filename landed before the data "
                "blocks did) or a **torn half-written shard** packed with "
                "garbage at the tail!"
            ),
            p(
                "S3-Hive bans bare `std::fs::write` on every durability-critical "
                "path. Inside `crates/s3-fly-storage/src/shard_store.rs`, "
                "`DiskShardStore::put_shard` follows the bank teller's exact "
                "rulebook: verify the BLAKE3 hash before allocating a single "
                "byte on disk, skip duplicates idempotently, enforce hard disk "
                "quotas with lock-free atomics, and commit via "
                "**`temp -> write_all -> sync_all -> atomic rename`** "
                "(Listing 4-1)."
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
                "On Unix and macOS, `rename(2)` is only guaranteed atomic when "
                "both paths live on the exact same filesystem volume. If you "
                "stage temp files in `/tmp` (often a RAM-backed `tmpfs` or "
                "separate root partition) and rename them onto an external USB "
                "or NAS drive, the OS refuses with `EXDEV` (cross-device link), "
                "forcing a slow non-atomic copy that throws crash safety right "
                "out the window!\n\n"
                "`DiskShardStore::open` therefore creates `root/tmp` right next "
                "to `root/shards` on the same volume. Calling `file.sync_all()?` "
                "*before* `fs::rename` guarantees the target path either points "
                "to the finished, BLAKE3-verified shard or doesn't exist at "
                "all, never a half-written stub. Any leftover `.tmp` file from "
                "a sudden crash stays completely invisible to shard lookups.",
            ),
            h2("Content-Addressed Layout, Quotas, and Deliberate Unverified Reads"),
            p(
                "Listing 4-1 looks compact, but it and its neighbors in "
                "`shard_store.rs` pack four smart systems-engineering details "
                "worth calling out:"
            ),
            bullets(
                [
                    "**2-Level Hex Prefix Fanout (65,536 Leaf Directories):** "
                    "Dumping two million `.shard` files into one flat folder "
                    "turns `open()`, `stat()`, and directory scans into slow "
                    "B-tree thrashing on APFS and ext4 (and locks up macOS "
                    "Finder!). By nesting along the first four hex characters "
                    "of the evenly distributed BLAKE3 hash "
                    "(`shards/<h[0..2]>/<h[2..4]>/<hash>.shard`), S3-Hive "
                    "spreads shards across 256 × 256 = 65,536 leaf folders. "
                    "Even with 2,000,000 shards on one machine, each folder "
                    "holds only **~30 files**, keeping lookups crisp and O(1). "
                    "At the same time, checking `hash.len() >= 8 && "
                    "hash.chars().all(|c| c.is_ascii_hexdigit())` makes "
                    "path-traversal tricks like `../../etc/passwd` completely "
                    "impossible.",
                    "**Idempotent Content-Addressed Deduplication:** Because "
                    "every shard is named strictly by its 256-bit BLAKE3 hash, "
                    "the quick check `if target.exists() { return Ok(()); }` "
                    "turns duplicate writes, network retries, and identical "
                    "zero-padded chunks into instant zero-I/O no-ops.",
                    "**Lock-Free Hard Disk Quota (HTTP 507):** You can't let a "
                    "friend's giant 4K backup fill your MacBook's boot SSD to "
                    "100% and freeze macOS! `DiskShardStore` tracks "
                    "`quota_bytes`, `cached_bytes`, and `cached_shards` in "
                    "lock-free `AtomicU64` and `AtomicUsize` counters warmed "
                    "once at boot via `scan_disk_stats()`. The instant "
                    "`cur_bytes + data.len() > quota`, `put_shard` refuses with "
                    "`S3FlyError::InsufficientStorage`, which "
                    "`s3-fly-core/src/error.rs` maps cleanly to **HTTP `507 "
                    "Insufficient Storage`** (`<Code>QuotaExceeded</Code>`), "
                    "while `NodeInfo::is_storage_eligible()` steers new writes "
                    "away from the full peer automatically.",
                    "**Deliberate Unverified Raw Reads (`get_shard_raw`):** "
                    "This one surprises almost everyone on first read, so let's "
                    "unpack why it's so clever.",
                ]
            ),
            clever(
                "Why get_shard_raw Deliberately Skips BLAKE3 Verification",
                "`DiskShardStore` offers *two* read methods: "
                "`get_shard_verified` (which checks `blake3_hex(&bytes) == "
                "hash` locally) and `get_shard_raw` (which returns the raw "
                "on-disk bytes unchecked, and is the exact method served over "
                "`/_peer/shard/{hash}`!).\n\n"
                "Why would a peer intentionally hand back unchecked bytes? "
                "Because in a Byzantine swarm, **you can never trust a remote "
                "peer's self-reported health check anyway, and returning a "
                "vague HTTP 500 hides silent bit-rot behind the same error code "
                "as a flaky Wi-Fi timeout!** By returning raw bytes straight to "
                "the requesting `HiveOrganism`, the caller's BLAKE3 check "
                "catches silent disk rot or tampering red-handed, deducts "
                "`-0.35` trust in `ImmuneSystem::record_corrupted_shard`, "
                "recovers the file cleanly via Reed-Solomon quorum, and sends "
                "a Macrophage `overwrite_healed_shard` (using an atomic "
                "`.heal` temp-fsync-rename) to patch the rotting disk! You can "
                "even trigger this live with `DiskShardStore::inject_bit_rot`, "
                "which flips byte `0` (`^= 0xFF`) and byte `len / 2` (`^= "
                "0xA5`) right on disk.",
            ),
            h2("From catalog.json to ACID redb and Zero-OOM Streaming Multipart"),
            h3("Plain-English Intuition: One Index Card vs. Reprinting the Whole Book"),
            p(
                "Besides the shards themselves, every node keeps a **catalog**: "
                "an index recording which buckets exist, what files live inside "
                "them, and which shards belong to each stripe. Storing that "
                "catalog in one giant JSON file is like reprinting an entire "
                "500-page family photo album index from cover to cover every "
                "time you snap a single new photo!"
            ),
            p(
                "Switching to an embedded database (`redb`) lets S3-Hive swap "
                "out just the one index card that changed, on a fresh page, and "
                "flip the bookmark in a single crash-safe motion. And when "
                "someone uploads a massive 20 GiB movie in pieces, S3-Hive "
                "doesn't try to dump an entire swimming pool into RAM at once: "
                "it pours the file smoothly through one reusable 4 MiB pitcher!"
            ),
            p(
                "Early S3-Hive prototypes really did dump the entire "
                "`CatalogSnapshot` into a single `catalog.json` file on every "
                "write. That feels charming when you have fifty test files, and "
                "falls apart completely at fifty thousand. At 100,000 versioned "
                "objects across 4 MiB stripes, rewriting a 60 MiB JSON file on "
                "every `PutObject` causes brutal O(*N*) SSD wear, burns CPU in "
                "`serde_json`, and stalls concurrent writers behind one global "
                "file lock."
            ),
            p(
                "Production S3-Hive swapped `catalog.json` out for **`redb`** "
                "(`2.4`): a pure-Rust, zero-C-dependency, embedded ACID "
                "Copy-on-Write B-tree database stored at `catalog/catalog.redb`. "
                "Because `redb` writes updated B-tree pages into fresh space "
                "and commits via an atomic root-pointer swap plus `fsync`, a "
                "mid-write blackout can never scramble the database. On reboot, "
                "it simply opens cleanly at the last finished transaction."
            ),
            p(
                "Upgrading old nodes is painless too. `MetadataStore::open` "
                "includes automatic first-boot migration: if `catalog.redb` is "
                "empty and an old `catalog.json` sits next to it, S3-Hive "
                "imports the entire legacy catalog in one ACID write "
                "transaction and renames the old file to "
                "`catalog.json.migrated`."
            ),
            p(
                "Inside `crates/s3-fly-storage/src/metadata.rs`, the database "
                "splits neatly into three typed tables:"
            ),
            bullets(
                [
                    "**`BUCKETS_TABLE` (`TableDefinition<&str, &[u8]>`):** Maps "
                    "each bucket name to its serialized `BucketConfig` (erasure "
                    "profile, versioning, encryption, lifecycle rules, CORS, "
                    "ransomware shield, and `StorageVisibility` lane).",
                    "**`OBJECTS_TABLE` (`TableDefinition<&str, &[u8]>`):** Maps "
                    "a composite key `\"{bucket}\\0{key}\"` (separated by an "
                    "ASCII NUL byte `\\0`, which is forbidden in bucket names "
                    "so bucket and key boundaries can never collide no matter "
                    "how many slashes a filename has!) to the HLC-ordered "
                    "`Vec<ObjectMetadata>` version stack for that key. Updating "
                    "one object writes **one B-tree row** in O(log *N*) instead "
                    "of rewriting the whole catalog!",
                    "**`MULTIPART_TABLE` (`TableDefinition<&str, &[u8]>`):** "
                    "Tracks active multipart upload sessions by `upload_id`, "
                    "surviving restarts while individual `.part` files sit "
                    "safely on disk at "
                    "`catalog/multipart/{upload_id}/{part:05}.part`.",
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
                        "O(N): re-serializes & fsyncs entire catalog every write",
                        "**O(log N)**: single CoW B-tree row update in `OBJECTS_TABLE`",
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
                "Multipart uploads are how tools like `aws s3`, `rclone`, and "
                "backup clients send 20 GiB disk images or 4K movies in 5 to "
                "64 MiB pieces. A classic server-side mistake during "
                "`CompleteMultipartUpload` is slurping every `.part` file into "
                "one giant `Vec<u8>` before encrypting it, which instantly "
                "OOM-kills a laptop or Raspberry Pi!"
            ),
            p(
                "S3-Hive never falls for that. First, "
                "`MetadataStore::prepare_multipart_stream` checks that every "
                "part exists, calculates the standard AWS multipart ETag "
                "`md5(concat(raw_md5_of_parts))-{part_count}`, and hands back "
                "only the ordered list of on-disk `PathBuf` handles."
            ),
            p(
                "Next, `HiveOrganism::complete_multipart_upload` (Listing 4-2) "
                "opens each part file in order, reads small **`256 KiB`** "
                "(`256 * 1024`) gulps (`read_scratch`) into one reusable "
                "**`4 MiB`** (`stripe_len`) buffer (`buf`), and swaps that "
                "buffer out via `std::mem::replace` the instant "
                "`buf.len() == stripe_len` to fire off "
                "`encode_and_scatter_stripe`! Peak RAM stays rock-steady at "
                "**~4.25 MiB** whether you're finishing a 25 MiB archive or a "
                "250 GiB raw film project."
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
            h3("Plain-English Intuition: Two Friends Editing a Shared Notebook Mid-Flight"),
            p(
                "Remember from Chapter 1 that S3-Hive has no central boss. So "
                "suppose you edit a document on your MacBook mid-flight while "
                "your Mac Studio at home receives a batch of new photos. When "
                "your laptop lands and reconnects, how do both devices agree on "
                "which version wins, even if your laptop's internal clock "
                "drifted five seconds fast while offline?"
            ),
            p(
                "Imagine two friends jotting updates into matching notebooks "
                "and stamping each entry with three tiny tags: (1) their "
                "wristwatch time (always nudged forward if they read an entry "
                "from a faster watch so replies never look older than the "
                "message they answered!), (2) a small tie-breaker counter "
                "(`0, 1, 2...`) for events happening in the same millisecond, "
                "and (3) their initials to break exact ties deterministically."
            ),
            p(
                "And how do the two notebooks catch up without mailing ten "
                "thousand unchanged pages back and forth every minute? Each "
                "section (bucket) carries a single short fingerprint summarizing "
                "everything inside it. When the two devices meet, they swap "
                "fingerprints first: if the fingerprints match, they smile, "
                "shake hands, and send **zero** catalog data!"
            ),
            p(
                "In distributed systems, trusting raw wall clocks (`Utc::now()`) "
                "silently drops updates whenever a fast clock overrides a "
                "causally newer edit. Pure Lamport counters preserve cause and "
                "effect, but lose any link to human clock time. S3-Hive gets "
                "both with a **Hybrid Logical Clock (`HlcTimestamp`)** in "
                "`crates/s3-fly-core/src/types.rs` (Listing 4-3): a clean tuple "
                "`(physical_ms, logical, node_id)` that tracks real wall time "
                "while enforcing strict monotonic causal order on every local "
                "`tick` and every remote gossip `observe`."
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
                "When peers sync up, `MetadataStore::merge_snapshot` runs a "
                "monotonic **Last-Write-Wins + Tombstone CRDT** merge. New "
                "buckets union cleanly, incoming versions (including "
                "`is_delete_marker = true` tombstones!) advance the local HLC "
                "via `observe_hlc`, healed or Youth-Migrated `assigned_nodes` "
                "lists merge whenever the remote HLC is newer, and each key's "
                "version stack sorts by the total order "
                "`(hlc.physical_ms, hlc.logical, created_at, hlc.node_id)`. "
                "Every peer in the hive picks the exact same `is_latest` winner "
                "without ever needing a boss!"
            ),
            p(
                "To keep background gossip whisper-quiet on your network, "
                "`MetadataStore::catalog_digest` builds a tiny **Merkle "
                "`CatalogDigest`**: one 32-hex-char BLAKE3 `root_hash` plus one "
                "32-hex-char digest per bucket (hashing sorted keys, version "
                "IDs, BLAKE3 roots, HLCs, and shard host lists). On every "
                "gossip tick, peers compare those tiny digests and call "
                "`export_delta_for_digests(&remote_digests)`. Identical peers "
                "exchange **zero catalog object bytes**, and when one bucket "
                "changes, only that single dirty bucket crosses the wire."
            ),
            h2("Inside HotCache and Safe Mark-and-Sweep Orphan GC"),
            p(
                "Disk reads and network shard quorums take milliseconds, but "
                "repeated fetches of busy files (thumbnails, config JSONs, hot "
                "docs) ought to finish in microseconds. `HotCache` in "
                "`crates/s3-fly-storage/src/cache.rs` provides an in-memory L1 "
                "cache built on `parking_lot::RwLock<CacheInner>` holding a "
                "`HashMap<String, CacheEntry>` and a FIFO eviction queue "
                "`VecDeque<String>`, plus lock-free atomic counters (`hits`, "
                "`misses`, `evictions`, `max_bytes`)."
            ),
            p(
                "Two smart touches lift `HotCache` well above a plain hash map "
                "(Listing 4-4). First, notice the admission guard right at the "
                "top of `insert`: **`if data.len() > max_bytes / 2 { return; "
                "}`** (backed up by the `<= 16 MiB` upload warming cap in "
                "`organism.rs`). Without that bouncer at the door, reading one "
                "40 MiB video on a 64 MiB cache would kick ten thousand tiny "
                "hot thumbnails out of RAM in one sweep (classic cache "
                "thrashing!)."
            ),
            p(
                "Second, `HotCache` plugs straight into S3-Hive's AI Cortex via "
                "`set_max_bytes` (clamped safely between `4 MiB` and `512 MiB`). "
                "If the Cortex spots low hit rates and rising p99 latency, it "
                "grows the cache budget live without restarting the node; if it "
                "shrinks the budget, excess entries drain right away. Meanwhile, "
                "`hot_keys(min_hits)` highlights busy files from the last hour "
                "to trigger Viral Mitosis edge cloning."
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
                "Separating physical `.shard` files from logical S3 objects "
                "gives us instant deduplication and lock-free healing, but it "
                "also leaves behind a cleanup job. Whenever someone deletes a "
                "file in a non-versioned bucket, overwrites a key, expires an "
                "old version via `apply_lifecycle_rules`, cancels an upload, or "
                "evacuates an aging SSD during Youth Migration, the leftover "
                "`.shard` files turn into **orphans** quietly eating up your "
                "disk quota."
            ),
            p(
                "Wait: deleting unreferenced shards sounds trivial, right? "
                "Watch out, because doing it naively hides one of the nastiest "
                "race conditions in distributed storage!"
            ),
            warning(
                "The Deadly Upload-vs.-GC Race Condition",
                "Remember the exact order of steps inside `PutObject`: Stage 4 "
                "writes all ten `.shard` files onto disk *first*, and Stage 5 "
                "commits the pointing `ObjectMetadata` row into `catalog.redb` "
                "a few milliseconds *later*.\n\n"
                "Now picture a naive garbage collector taking a snapshot of "
                "`all_referenced_shard_hashes()` during that tiny 5-millisecond "
                "gap between Stage 4 and Stage 5. It scans `shards/`, spots the "
                "brand-new `.shard` file, notices it isn't in the catalog "
                "snapshot yet, and deletes the user's fresh upload right before "
                "`200 OK` goes back to the client!",
            ),
            p(
                "S3-Hive closes that race cleanly with **two-phase "
                "Mark-and-Sweep plus a mandatory `min_age_secs` grace window**. "
                "In the Mark phase (`HiveOrganism::gc_orphan_shards`), S3-Hive "
                "collects a `HashSet<String>` of every shard hash referenced by "
                "any live *or retained noncurrent* version across every bucket "
                "(`metadata.all_referenced_shard_hashes()`) **plus** every "
                "piece hash pinned by an active Swarm Group `metadata_torrent`."
            ),
            p(
                "In the Sweep phase (`DiskShardStore::gc_orphans`, Listing "
                "4-5), the collector walks the 2-level hex tree and refuses to "
                "touch any unreferenced shard whose file modification time "
                "(`meta.modified()`) is younger than `min_age_secs`, which "
                "S3-Hive's background reaper sets to **120 seconds**. Every "
                "in-flight upload finishes its `redb` commit thousands of times "
                "faster than that two-minute safety window, while genuinely "
                "orphaned shards get swept cleanly and credited straight back "
                "to `cached_bytes` and `cached_shards`."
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
                "Table 4-2 gathers every local persistence, consistency, and "
                "memory-safety hazard engineered out of S3-Hive's storage layer "
                "into one quick reference."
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
            h3("Quick Recap: What Just Happened?"),
            p(
                "You just made it all the way through Part I! Here's what "
                "Chapter 4 locked down on every local machine:"
            ),
            bullets(
                [
                    "**No torn files on blackout.** Every shard lands via "
                    "same-volume `temp -> write_all -> sync_all -> rename` "
                    "inside 65,536 hex folders, guarded by BLAKE3 checks and "
                    "lock-free HTTP `507` disk quotas.",
                    "**Fast ACID metadata and flat-RAM uploads.** Pure-Rust "
                    "`redb` turns O(*N*) JSON rewrites into O(log *N*) CoW "
                    "B-tree commits, while streaming multipart holds peak RAM "
                    "at ~4.25 MiB even for 250 GiB videos.",
                    "**Leaderless sync that survives drifted clocks.** "
                    "`HlcTimestamp` CRDTs pick the same winning version on "
                    "every peer, and Merkle `CatalogDigest` checks skip "
                    "unchanged buckets completely.",
                    "**Smart caching and race-free cleanup.** `HotCache` blocks "
                    "giant videos from evicting tiny hot thumbnails, and a "
                    "120-second grace window prevents orphan GC from ever "
                    "deleting an upload in flight.",
                ]
            ),
            p(
                "With Part I under our belts, we have the full mathematical and "
                "local-storage bedrock of a living storage organism: leaderless "
                "colony roles, 4 MiB striped Reed-Solomon over GF(2⁸), honest "
                "correlated-failure and Poisson-Binomial durability math, "
                "crash-safe hex-sharded disks, ACID `redb` catalogs, and "
                "zero-waste garbage collection. Next, in Part II, we wake the "
                "colony up across real networks: punching through home NAT "
                "routers with `iroh` QUIC v2, dodging slow peers with pheromone "
                "trails and hedged reads, locking out ransomware and Byzantine "
                "nodes with the Adaptive Immune System, and letting the "
                "Neuro-Endocrine AI Cortex tune live parameters on its own."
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
