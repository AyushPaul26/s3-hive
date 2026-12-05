"""
Part III — Biological Intelligence, Hardware Empathy & Self-Healing
Chapters 9–12 of "Designing Bio-Distributed Object Storage: Inside S3-Hive".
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


def _chapter_9() -> dict:
    return {
        "part": 3,
        "part_title": "Biological Intelligence, Hardware Empathy & Self-Healing",
        "part_subtitle": (
            "Eliminating tail latency with speculative hedging, sensing real hardware wear, "
            "neutralizing bit-rot and ransomware, and tuning DNA with online bandits."
        ),
        "part_plate": "assets/plate_immune_healing.jpg",
        "number": 9,
        "title": "Waggle Dances, Pheromone Routing & Hedged Quorum Reads",
        "epigraph": (
            "Handle normal and worst cases separately as a rule, because the requirements "
            "for the two are quite different.",
            "Butler Lampson, Hints for Computer System Design (1983)",
        ),
        "summary": (
            "Erasure coding gives a distributed storage cluster extraordinary durability, "
            "but reading k shards in parallel exposes every request to the tyranny of the "
            "slowest peer. This chapter examines how S3-Hive combines device-aware Weighted "
            "Rendezvous (HRW) placement, ant-colony pheromone routing, speculative hedged "
            "quorum reads, and Viral Mitosis edge cloning to crush p99 tail latency by more "
            "than an order of magnitude without central coordination."
        ),
        "blocks": [
            h2("The Waggle Dance and the Tyranny of the Slowest Shard"),
            p(
                "When an application issues an S3 `GET` against a single local SSD, latency is "
                "mostly a physics problem: NVMe queue depth, flash read time, and page-cache "
                "hit rate. The moment you scatter an encrypted 4 MiB stripe across ten machines "
                "with `RS(6, 4)` erasure coding, latency ceases to be a physics problem and "
                "becomes an **order-statistics problem**. To reconstruct the stripe, the gateway "
                "does not need the average peer to finish; it needs the *sixth* fastest peer in "
                "whatever set it queried to finish. If you contact exactly `k = 6` peers, your "
                "object read latency is governed entirely by the **maximum** of six independent "
                "random variables."
            ),
            p(
                "In their landmark 2013 paper *The Tail at Scale*, Jeff Dean and Luiz André "
                "Barroso demonstrated why fan-out systems live and die by their 99th-percentile "
                "stragglers rather than their median response times. In a hyperscale Google "
                "datacenter, stragglers arise from background garbage collection, power-saving "
                "CPU throttling, network microbursts, and shared-queue head-of-line blocking. In "
                "a personal or hybrid S3-Hive cluster—an always-on Mac Studio, a 4-bay Linux NAS, "
                "a couple of laptops drifting in and out of clamshell sleep, and an offsite Cloud "
                "Witness across the wide-area internet—latency variability is dramatically harsher. "
                "A Mac Studio on gigabit Ethernet answers in `1.8 ms`; a lid-closed MacBook waking "
                "from DarkWake or renegotiating a 5 GHz Wi-Fi frame can stall for `420 ms`."
            ),
            eq(
                "<i>P</i>(at least one straggler in <i>k</i> unhedged peers) = 1 &minus; (1 &minus; <i>p</i><sub>slow</sub>)<sup><i>k</i></sup>",
                "Tail amplification under naive k-of-k fan-out: even a modest per-peer spike rate "
                "p_slow = 0.14 produces 1 − 0.86^6 = 59.5% slow reads across k = 6 shards.",
            ),
            p(
                "Plug realistic home-cloud numbers into that equation and the math is sobering. "
                "Suppose only 1% of shard reads on a clean LAN hit a momentary 150 ms stall "
                "(`p_slow = 0.01`). Across `k = 6` unhedged peers, nearly `5.9%` of object reads "
                "now suffer that stall—meaning your **p95** and **p99** latencies have completely "
                "collapsed into straggler territory. Now introduce just two Wi-Fi or waking-disk "
                "peers that stall 14% of the time (`p_slow = 0.14`, the exact workload modeled in "
                "S3-Hive's benchmark suite): any unhedged 6-shard draw that touches even one of "
                "those peers has a steep chance of stalling for hundreds of milliseconds, dragging "
                "cluster p99 close to `400 ms` while the median sits at a deceptively calm `7.5 ms`."
            ),
            analogy(
                "Foraging by Waggle Dance: Decentralized Quality Routing",
                "A honeybee colony of 50,000 foragers faces the exact same distributed routing "
                "problem without a central load balancer. When a scout returns from a rich patch "
                "of clover two hundred meters east, she performs a figure-eight waggle dance on "
                "the vertical comb: the angle relative to gravity encodes direction, the duration "
                "of the waggle run encodes distance (latency), and the vigor of the dance encodes "
                "nectar concentration (reliability and throughput).\n\n"
                "Crucially, the colony never commits every bee to a single patch, nor does it "
                "keep visiting a patch whose flowers have wilted. Positive reinforcement amplifies "
                "fast, productive routes while rapid evaporation drains traffic away from degraded "
                "ones. S3-Hive implements this exact feedback loop in two coupled layers: **Weighted "
                "Rendezvous (HRW) placement** decides where shards should live over days and years, "
                "while **ant-colony pheromone trails** and **hedged quorum races** decide which "
                "peers to trust over the next three milliseconds.",
            ),
            h2("Weighted Rendezvous (HRW) Placement: Steering Shards Without Re-Sharding Storms"),
            p(
                "Before a gateway can race peers to read a shard, it must place shards onto hosts "
                "deterministically—so any node in a decentralized swarm can agree on where a stripe "
                "belongs without querying a single bottleneck metadata master. The naive textbook "
                "solution is modulo hashing: `node_index = hash(object_key) % N`. Modulo hashing "
                "is fast, stateless, and disastrous in a living cluster. The moment a tenth laptop "
                "joins a nine-node hive (`N: 9 → 10`), `hash(key) % 9 ≠ hash(key) % 10` for roughly "
                "`(N − 1) / N = 90%` of all keys. Adding one fresh machine triggers a catastrophic "
                "re-sharding storm that saturates every disk and Wi-Fi link in the building."
            ),
            p(
                "Classic Consistent Hashing (Karger et al., 1997) solved the re-sharding storm by "
                "mapping both keys and nodes onto a unit hash ring, limiting key movement to `1/N`. "
                "Yet ring-based placement still carries awkward operational baggage in heterogeneous "
                "personal clusters: to achieve smooth load balance you must maintain hundreds of "
                "virtual nodes (*vnodes*) per physical host; reflecting live changes in free disk "
                "ratio, immune trust, or hardware wear requires constantly rebuilding ring tokens; "
                "and walking clockwise around a ring to enforce failure-domain anti-affinity creates "
                "subtle load skew on the node immediately following a large zone."
            ),
            p(
                "S3-Hive therefore adopts **Device-Aware Weighted Highest Random Weight (HRW)**, "
                "also known as Weighted Rendezvous Hashing, implemented in "
                "`crates/s3-fly-core/src/placement.rs`. Rather than placing nodes on a ring, every "
                "candidate host independently computes a deterministic score for `(object_key, node.id)` "
                "using BLAKE3, modulated by the host's live health weight, free disk ratio, trust "
                "score, and pheromone quality:"
            ),
            eq(
                "<i>u</i><sub><i>i</i></sub> = (uint64<sub>LE</sub>(BLAKE3(<i>k</i> || \"::\" || <i>id</i><sub><i>i</i></sub>)[0..8]) + 1) / (2<sup>64</sup>) &isin; (0, 1]<br/>"
                "<i>w</i><sub><i>i</i></sub> = clamp(&thinsp;<i>T</i><sub><i>i</i></sub> &middot; (0.3 + 0.7 &middot; <i>f</i><sub><i>i</i></sub>) &middot; (0.5 + 0.5 &middot; <i>P</i><sub><i>i</i></sub>) &middot; <i>H</i><sub><i>i</i></sub><sup>1.45</sup>,&thinsp; 0.01,&thinsp; 2.0&thinsp;)<br/>"
                "<i>S</i>(<i>k</i>, <i>i</i>) = &minus;<i>w</i><sub><i>i</i></sub> / ln(<i>u</i><sub><i>i</i></sub>)",
                "Weighted HRW score in s3-fly-core/src/placement.rs. Here T_i is immune trust, "
                "f_i is free_ratio(), P_i is pheromone_score, and H_i is DeviceProfile::health_weight().",
            ),
            p(
                "Why the strange-looking logarithm `−w_i / ln(u_i)` instead of simply multiplying "
                "`w_i * u_i`? The answer is one of the cleanest results in applied probability: the "
                "**competing-exponentials theorem**. Because `u_i` is uniformly distributed on `(0, 1]`, "
                "the transformed variable `E_i = −ln(u_i)` follows an exact unit exponential "
                "distribution `Exp(1)`. Dividing by weight `w_i` yields `X_i = E_i / w_i ~ Exp(rate = w_i)`, "
                "and maximizing `S_i = w_i / E_i = 1 / X_i` is mathematically identical to finding "
                "the *minimum* of independent exponential clocks with rates `w_1, ..., w_N`. By a "
                "standard property of exponential random variables, the probability that node `i` "
                "achieves the highest score is **exactly** proportional to its weight:"
            ),
            eq(
                "<i>P</i>(&thinsp;<i>S</i>(<i>k</i>, <i>i</i>) = max<sub><i>j</i></sub> <i>S</i>(<i>k</i>, <i>j</i>)&thinsp;) = <i>w</i><sub><i>i</i></sub> / &sum;<sub><i>j</i>=1..<i>N</i></sub> <i>w</i><sub><i>j</i></sub>",
                "Exact proportional placement theorem: unlike naive w_i * u_i (which severely "
                "distorts selection shares), weighted exponential HRW delivers exact weight ratios "
                "while preserving strict 1/N minimal movement on membership changes.",
            ),
            p(
                "By contrast, the naive linear formula `w_i * u_i` fails badly: if Node A has "
                "weight `1.0` and Node B has weight `0.1`, Node B can *never* win whenever Node A "
                "rolls above `0.1`, giving Node B only `5%` of placements instead of `0.1 / 1.1 = 9.1%`—"
                "and across ten nodes, lower-weight nodes collapse almost to zero. With `−w_i / ln(u_i)`, "
                "weights compose cleanly, removing any node never alters the relative order of the "
                "remaining `N − 1` hosts (guaranteeing minimal `1/N` key movement), and raising "
                "`health_weight()` to the superlinear exponent `1.45` intentionally sharpens preference "
                "for prime hardware without starving healthy secondary peers."
            ),
            p(
                "Consider the concrete test case verified directly in `placement.rs` "
                "(`device_aware_hrw_favors_newer_mac_over_aging_node`): pitting a brand-new "
                "`Mac Studio M4` (`0.3 yr`, `MacDesktop`, `base_weight = 1.00`, `uptime = 0.99`, "
                "`health_weight = 0.9900`) against an aging `Old PC 2018` (`7.2 yr`, `WindowsDesktop`, "
                "`base_weight = 0.80`, `age_factor = 0.22`, `uptime = 0.88`, `health_weight = 0.1549`). "
                "Raising both to the `1.45` power yields `device_weight = 0.9855` versus `0.0669`. "
                "With default `trust = 1.0`, `free_ratio = 1.0`, and `pheromone = 0.95`, their "
                "composite HRW weights are `W_mac = 0.9609` and `W_old = 0.0652`, so the Mac Studio "
                "wins `0.9609 / (0.9609 + 0.0652) = 93.64%` of top-1 placements (~375 out of 400 "
                "objects). Even against a mid-life 4.5-year Windows desktop (`health_weight = 0.461`, "
                "`device_weight = 0.325`), the fresh Mac Studio still claims `75.2%` of primary "
                "placements—quietly steering more than three-quarters of newly written shards onto "
                "the cluster's most durable silicon."
            ),
            h3("Two-Pass Failure-Domain Anti-Affinity"),
            p(
                "Pure HRW hashing has one dangerous blind spot: if six of your ten machines live "
                "in `zone-home` on the same circuit breaker and two live in `zone-office` plus two "
                "in `zone-cloud-witness`, unweighted top-`k` selection could inadvertently place "
                "multiple shards in the same rack or apartment before touching an offsite failure "
                "domain. `select_placement_nodes` eliminates this failure mode with a crisp "
                "**two-pass selection filter** over the HRW-sorted candidate list:"
            ),
            bullets([
                "**Pre-filter (`is_storage_eligible`)**: Excludes `Dead`, `Suspect`, and "
                "`Quarantined` nodes, excludes `ClientOnly` mobile phones (`storage_eligible = false`), "
                "and excludes hosts that have exhausted their hard disk quota (`bytes_stored >= storage_quota_bytes`). "
                "Only if zero storage-eligible hosts exist does it fall back to `is_routable()`.",
                "**Pass 1 (Maximum Zone Diversity)**: Walks the HRW-sorted list from highest score "
                "to lowest, selecting a node only if `used_zones.insert(node.zone.clone())` returns "
                "`true`. Every distinct failure domain claims at most one shard first, guaranteeing "
                "that a single power outage, tripped breaker, or ISP cut can destroy at most one "
                "shard whenever `distinct_zones >= k + m`.",
                "**Pass 2 (Strict HRW Fill Across Distinct Hosts)**: If `count` (e.g., `10` shards "
                "for `RS(6, 4)`) exceeds the number of distinct zones, a second pass fills the "
                "remaining slots in strict descending HRW order while enforcing `used_ids.insert(node.id.clone())` "
                "so no single host ever receives two shards of the same stripe.",
            ]),
            code(
                "rust",
                "Listing 9-1: Device-aware weighted HRW placement and two-pass zone anti-affinity in crates/s3-fly-core/src/placement.rs",
                """
pub fn select_placement_nodes(
    object_key: &str,
    nodes: &[NodeInfo],
    count: usize,
) -> Vec<NodeInfo> {
    // Strictly prefer storage-eligible nodes (excludes ClientOnly phones and quota-full hosts);
    // fall back to routable nodes only if zero storage-eligible nodes exist.
    let mut routable: Vec<&NodeInfo> = nodes.iter().filter(|n| n.is_storage_eligible()).collect();
    if routable.is_empty() {
        routable = nodes.iter().filter(|n| n.is_routable()).collect();
    }
    if routable.is_empty() || count == 0 {
        return Vec::new();
    }

    // Score each node using deterministic HRW hash weighted by trust, free capacity & pheromone.
    routable.sort_by(|a, b| {
        let sa = hrw_score(object_key, a);
        let sb = hrw_score(object_key, b);
        sb.total_cmp(&sa)
    });

    // Pass 1: maximize zone diversity (1 shard per failure domain first)
    let mut chosen = Vec::with_capacity(count.min(routable.len()));
    let mut used_ids = HashSet::new();
    let mut used_zones = HashSet::new();

    for node in &routable {
        if chosen.len() >= count {
            break;
        }
        if used_zones.insert(node.zone.clone()) {
            used_ids.insert(node.id.clone());
            chosen.push((*node).clone());
        }
    }

    // Pass 2: fill remaining shard slots in strict HRW order across distinct hosts
    for node in &routable {
        if chosen.len() >= count {
            break;
        }
        if used_ids.insert(node.id.clone()) {
            chosen.push((*node).clone());
        }
    }

    chosen
}

fn hrw_score(object_key: &str, node: &NodeInfo) -> f64 {
    let mut hasher = blake3::Hasher::new();
    hasher.update(object_key.as_bytes());
    hasher.update(b"::");
    hasher.update(node.id.as_bytes());
    let digest = hasher.finalize();
    let raw = u64::from_le_bytes(digest.as_bytes()[0..8].try_into().unwrap());
    // Uniform (0, 1]
    let u = ((raw as f64) + 1.0) / ((u64::MAX as f64) + 1.0);
    // Device-Aware Weighted Replication: reliable Apple Silicon Macs, NAS servers,
    // and newer devices carry significantly higher HRW weightage than aging disks.
    let device_weight = node.device_profile.health_weight().powf(1.45);
    let weight = (node.trust_score
        * (0.3 + 0.7 * node.free_ratio())
        * (0.5 + 0.5 * node.pheromone_score)
        * device_weight)
        .clamp(0.01, 2.0);
    // Weighted HRW formula: -weight / ln(u)
    -weight / u.ln()
}
                """,
            ),
            clever(
                "Two Subtle Numerical Guardrails in hrw_score",
                "Look closely at two tiny lines in Listing 9-1 that prevent rare production crashes. "
                "First, `u = ((raw as f64) + 1.0) / ((u64::MAX as f64) + 1.0)` shifts the domain away "
                "from zero so `0.0_f64.ln()` never evaluates to `-inf` (while `.clamp(0.01, 2.0)` "
                "ensures `weight` is strictly positive, ruling out `NaN`). Second, sorting uses "
                "IEEE-754 `f64::total_cmp` rather than `partial_cmp().unwrap()`, guaranteeing a "
                "panic-free total order even at the extreme top of the 64-bit hash space where "
                "double-precision rounding maps `raw` to `u = 1.0` (`ln(1.0) = 0.0`, producing an "
                "infinite score that `total_cmp` still orders deterministically without panicking).",
            ),
            h2("Pheromone Trails: EWMA RTT Smoothing and Read Affinity Scoring"),
            p(
                "Placement determines which ten machines hold the shards of a stripe, but every "
                "subsequent read faces a dynamic question: *right now*, which `k + h` of those ten "
                "machines will respond fastest and cleanest? Network topology is fluid. A MacBook "
                "Pro that was wired to Thunderbolt Ethernet at 2:00 PM may be sitting on a congested "
                "living-room Wi-Fi repeater at 8:00 PM; a Cloud Witness across the country carries "
                "a constant `48 ms` WAN round-trip time that makes it priceless for durability yet "
                "the last peer you want to wait on for an interactive local read."
            ),
            p(
                "S3-Hive solves dynamic peer selection with **ant-colony pheromone trails** updated "
                "continuously inside `HiveOrganism::update_peer_rtt` (`crates/s3-fly-swarm/src/organism.rs`) "
                "on every successful shard fetch, shard write, SWIM heartbeat ping, and timeout:"
            ),
            eq(
                "RTT<sub>new</sub> = 0.7 &middot; RTT<sub>old</sub> + 0.3 &middot; rtt<sub>sample</sub><br/>"
                "<i>P</i><sub>new</sub> = min(1.0,&thinsp; 0.85 &middot; <i>P</i><sub>old</sub> + 0.15) &nbsp;&nbsp;[on success]<br/>"
                "<i>P</i><sub>new</sub> = max(0.05,&thinsp; 0.75 &middot; <i>P</i><sub>old</sub>) &nbsp;&nbsp;[on failure / timeout]",
                "EWMA latency smoothing (α = 0.3) and asymmetric pheromone reinforcement/evaporation "
                "in crates/s3-fly-swarm/src/organism.rs.",
            ),
            p(
                "Notice the **asymmetry** engineered into those two constants. A single timeout or "
                "failed shard read injects a punitive latency sample (`250.0 ms` on reads, `500.0 ms` "
                "on writes) and slashes `pheromone_score` by **25%** immediately (`× 0.75`). Recovery "
                "on success is steady and damped (`0.85 * old + 0.15`), requiring roughly ten "
                "consecutive clean round-trips to climb back from `0.20` to `0.85`. Just like real "
                "ant trails that evaporate quickly once a food source runs dry, flaky peers are "
                "demoted within one or two stalls rather than lingering at the top of the read queue "
                "while stale averages slowly drift down."
            ),
            p(
                "To rank peers cleanly across both latency and trust, `s3-fly-core/src/placement.rs` "
                "defines `read_affinity_score(node)`, while `decode_single_stripe` in `organism.rs` "
                "evaluates the tight inner-loop variant over each shard's alive, non-quarantined "
                "holders:"
            ),
            eq(
                "read_affinity(<i>i</i>) = <i>T</i><sub><i>i</i></sub> &middot; [1 / (1 + max(RTT<sub><i>i</i></sub>, 0.05) / 10.0)] &middot; (0.4 + 0.6 &middot; <i>P</i><sub><i>i</i></sub>) &middot; (0.65 + 0.35 &middot; <i>H</i><sub><i>i</i></sub>)",
                "Full peer read affinity in placement.rs (used by rank_peers_for_read and Viral Mitosis). "
                "Inside decode_single_stripe, the inner race uses the first three factors so any "
                "fast healthy holder can win the microsecond race regardless of chassis age.",
            ),
            p(
                "The latency kernel `1 / (1 + RTT / 10.0)` uses a `10 ms` half-life knee: peers "
                "under `3 ms` on a local LAN score between `0.77` and `0.85`, whereas a `48 ms` "
                "offsite Cloud Witness drops cleanly to `0.172` and a stalled `185 ms` waking laptop "
                "collapses to `0.051`. Meanwhile, multiplying by `trust` ensures a peer that recently "
                "served a bit-rotted shard (dropping `trust` from `1.00` to `0.65`) immediately "
                "loses tie-breakers even before it crosses the Byzantine quarantine line."
            ),
            table(
                "Table 9-1: Live Pheromone Read Affinity Ranking Across a Heterogeneous Home Cluster",
                [
                    "Peer Node",
                    "EWMA RTT",
                    "Pheromone",
                    "Trust",
                    "Health Wt",
                    "Latency Factor",
                    "Stripe Score",
                    "Full Read Affinity",
                ],
                [
                    ["`mac-studio-m4`", "1.8 ms", "0.99", "1.00", "0.990", "0.8475", "0.8424", "0.8394 (Rank #1)"],
                    ["`nas-4bay`", "2.4 ms", "0.96", "1.00", "0.950", "0.8065", "0.7871", "0.7734 (Rank #2)"],
                    ["`macbook-m4`", "2.9 ms", "0.92", "1.00", "0.662", "0.7752", "0.7380", "0.6508 (Rank #3)"],
                    ["`cloud-witness`", "48.0 ms", "0.94", "1.00", "0.989", "0.1724", "0.1662", "0.1656 (Rank #4)"],
                    ["`old-laptop`", "185.0 ms", "0.42", "0.65", "0.211", "0.0513", "0.0217", "0.0161 (Rank #5)"],
                ],
            ),
            p(
                "Look at the separation in Table 9-1: the local Mac Studio outscores the waking "
                "laptop by more than **50×** (`0.8394` vs `0.0161`) and outscores the offsite Cloud "
                "Witness by **5×** (`0.8394` vs `0.1656`). Without a single static routing rule or "
                "manually configured region preference, local LAN peers naturally dominate every "
                "read while the Cloud Witness silently waits in reserve as a durability anchor."
            ),
            h2("Speculative Hedged Quorum Reads: Racing FuturesUnordered and Canceling Stragglers"),
            p(
                "Pheromone scores eliminate *chronically* slow peers, because their EWMA RTT stays "
                "high and they sink to the bottom of the candidate list. But what about a *normally "
                "fast* peer that suffers an unpredictable one-off glitch—a macOS Time Machine snapshot "
                "flushing APFS, a Linux RAID scrub spike, or a sudden 2.4 GHz microwave interference "
                "burst? Its historical EWMA RTT is still `2.4 ms`, so pheromone routing picks it in "
                "good faith. If the gateway only queried `k = 6` shards, that single surprise stall "
                "would stall the entire HTTP response."
            ),
            p(
                "S3-Hive defeats unpredictable transient stragglers with **Speculative Hedged Quorum "
                "Reads**. Because Reed-Solomon is a Maximum Distance Separable (MDS) code, *any* `k` "
                "valid shards out of `k + m` reconstruct the original stripe identically—parity shards "
                "are mathematically interchangeable with data shards during recovery! When an object "
                "misses the L1 `HotCache` (Fast Path 1, serving hot keys from RAM in microseconds), "
                "`decode_single_stripe` reads `genome.hedged_read_fanout` (default `h = 2`, dynamically "
                "evolved in `1..=4` by the AI Cortex) and computes:"
            ),
            eq(
                "<i>desired_fanout</i> = min(&thinsp;<i>k</i> + <i>h</i>,&thinsp; <i>k</i> + <i>m</i>&thinsp;)",
                "For RS(6, 4) with default h = 2, S3-Hive launches 8 concurrent shard fetches to "
                "satisfy a quorum of 6, keeping 2 standby shards in reserve for mid-flight failover.",
            ),
            p(
                "The execution mechanics inside `decode_single_stripe` (`crates/s3-fly-swarm/src/organism.rs`) "
                "demonstrate why Rust's async concurrency primitives shine for tail-latency engineering. "
                "After ranking every shard's best alive, non-quarantined holder and sorting the "
                "candidates in descending score order, S3-Hive launches up to `desired_fanout` tasks "
                "into a `futures::stream::FuturesUnordered` pool. As each future completes out of "
                "order:"
            ),
            bullets([
                "**Inline Cryptographic Verification**: The returned payload is immediately hashed "
                "with `blake3_hex(&bytes)` and compared against `expected_hash` from the signed "
                "stripe manifest. A peer cannot poison reconstruction with bit-rotted or Byzantine "
                "bytes.",
                "**Immediate Quorum Short-Circuit**: On a match, the gateway reinforces the peer's "
                "immune trust (`+0.02`) and EWMA/pheromone score, stores the shard in `collected[idx]`, "
                "and increments `valid_count`. The exact microsecond `valid_count >= profile.data_shards` "
                "(`k = 6`), the `while` loop executes `break`, abandoning the remaining in-flight "
                "stragglers without waiting another microsecond!",
                "**Sliding-Window Standby Replenishment**: If a peer returns an error, times out, "
                "or fails BLAKE3 verification, the gateway penalizes its RTT/trust and immediately "
                "advances `cursor` to launch the next standby parity shard (`#9` or `#10`) into "
                "`in_flight`—so corruption or a dead peer never reduces active parallelism below the "
                "quorum threshold.",
                "**Off-Executor Reconstruction & AEAD Decryption**: Once `k` verified shards are in "
                "hand, Galois-field `erasure::decode` and `AES-256-GCM` decryption (with AAD bound to "
                "`{bucket}/{key}/{version_id}#s={stripe_index}`) run inside `tokio::task::spawn_blocking`, "
                "keeping the async I/O worker threads completely free to serve other clients.",
            ]),
            code(
                "rust",
                "Listing 9-2: Speculative hedged quorum read loop with inline BLAKE3 verification in crates/s3-fly-swarm/src/organism.rs",
                """
let desired_fanout = (profile.data_shards + genome.hedged_read_fanout).min(total_shards);

let mut shard_candidates: Vec<(usize, String, PeerHandle, f64)> = Vec::new();
for shard in &stripe.shards {
    let mut best_peer: Option<(PeerHandle, f64)> = None;
    for nid in &shard.assigned_nodes {
        if let Some(p) = self.peers.get(nid) {
            let info = &p.info;
            let trust = self.immune.trust_of(&info.id);
            if info.state == NodeState::Alive && !self.immune.is_quarantined(&info.id) {
                let score = trust / (1.0 + info.ewma_rtt_ms / 10.0)
                    * (0.4 + 0.6 * info.pheromone_score);
                if best_peer.as_ref().map(|(_, s)| score > *s).unwrap_or(true) {
                    best_peer = Some((p.value().clone(), score));
                }
            }
        }
    }
    if let Some((peer, score)) = best_peer {
        shard_candidates.push((shard.index, shard.blake3_hash.clone(), peer, score));
    }
}
shard_candidates.sort_by(|a, b| b.3.total_cmp(&a.3));

let mut collected: Vec<Option<Vec<u8>>> = vec![None; total_shards];
let mut valid_count = 0usize;
let mut cursor = 0usize;
let mut in_flight = FuturesUnordered::new();

while cursor < shard_candidates.len() && in_flight.len() < desired_fanout {
    let (idx, hash, peer, _) = shard_candidates[cursor].clone();
    cursor += 1;
    in_flight.push(tokio::spawn(async move {
        let res = peer.get_shard_raw(&hash).await;
        (idx, hash, peer.info.id.clone(), res)
    }));
}

let mut detected_corruption = false;
while let Some(joined) = in_flight.next().await {
    if let Ok((idx, expected_hash, node_id, Ok((Some(bytes), rtt_ms)))) = joined {
        if blake3_hex(&bytes) == expected_hash {
            self.immune.record_valid_shard(&node_id);
            self.update_peer_rtt(&node_id, rtt_ms, true);
            if collected[idx].is_none() {
                collected[idx] = Some(bytes);
                valid_count += 1;
            }
            if valid_count >= profile.data_shards {
                break; // 6th valid shard arrived — abandon stragglers immediately!
            }
        } else {
            detected_corruption = true;
            let (new_trust, quarantined) =
                self.immune.record_corrupted_shard(&node_id, &expected_hash);
            self.update_peer_trust(&node_id, new_trust, quarantined);
        }
    } else if let Ok((_, _, node_id, _)) = joined {
        self.update_peer_rtt(&node_id, 250.0, false);
    }

    if valid_count < profile.data_shards && cursor < shard_candidates.len() {
        let (idx, hash, peer, _) = shard_candidates[cursor].clone();
        cursor += 1;
        in_flight.push(tokio::spawn(async move {
            let res = peer.get_shard_raw(&hash).await;
            (idx, hash, peer.info.id.clone(), res)
        }));
    }
}
                """,
            ),
            fig(
                "../diagrams/05-hedged-reads-and-cortex.svg",
                "Figure 9-1: Speculative hedged quorum read race canceling slow stragglers at 3.4 ms, feeding telemetry back to the UCB1 AI Cortex.",
                "wide",
            ),
            p(
                "Trace the race in Figure 9-1 millisecond by millisecond. The gateway launches 8 "
                "parallel fetches (`k = 6, h = +2`). The Mac Studio answers at `1.8 ms`, the 4-Bay "
                "NAS at `2.4 ms`, the MacBook M4 at `2.9 ms`, and peers #4, #5, and #6 by `3.4 ms`. "
                "At `t = 3.4 ms`, `valid_count == 6` hits quorum: the stripe reconstructs, decrypts, "
                "and streams to the S3 client while both the `48 ms` offsite Cloud Witness and the "
                "`420 ms` lid-closed laptop are abandoned mid-flight—eliminating **99.2%** of the "
                "tail stall that an unhedged read would have endured."
            ),
            fig(
                "assets/charts/chart_03_hedged_tail_latency.png",
                "Figure 9-2: Cumulative latency distribution (CDF) showing hedged fanout h=+2 slashing p99 tail latency by over an order of magnitude.",
                "wide",
            ),
            p(
                "Figure 9-2 quantifies this effect across 4,000 simulated `RS(6, 4)` quorum draws "
                "in a 10-node cluster where eight LAN nodes follow a `2.8–4.6 ms` lognormal "
                "distribution and two nodes experience a 14% straggler spike (`80–420 ms`):"
            ),
            table(
                "Table 9-2: Hedged Quorum Read Latency Distribution Across Fan-Out Settings (RS(6,4), 4,000 Trials)",
                ["Fan-Out Mode", "Shards Queried", "Extra Read Overhead", "p50 Latency", "p95 Latency", "p99 Latency", "p99 Speedup vs h=0"],
                [
                    ["No Hedge (`h = 0`)", "6 of 10", "0%", "7.5 ms", "312.0 ms", "399.3 ms", "1.0× (baseline)"],
                    ["Light Hedge (`h = +1`)", "7 of 10", "+16.7%", "5.6 ms", "8.9 ms", "12.6 ms", "31.8× faster"],
                    ["Default Hedge (`h = +2`)", "8 of 10", "+33.3%", "4.9 ms", "7.0 ms", "8.2 ms", "48.6× faster"],
                    ["Max Hedge (`h = +3`)", "9 of 10", "+50.0%", "4.5 ms", "6.1 ms", "6.8 ms", "58.5× faster"],
                ],
            ),
            p(
                "Look at the dramatic knee in Table 9-2. Adding just **one** speculative parity "
                "shard (`h = +1`, +16.7% network fan-out) collapses p99 from `399.3 ms` down to "
                "`12.6 ms`—a **31.8×** reduction—because a single straggler can no longer block "
                "quorum. Adding a second hedged shard (`h = +2`, S3-Hive's default) protects against "
                "*two* simultaneous stragglers, dropping p99 further to `8.2 ms` (**48.6×** faster "
                "than unhedged!). Going from `h = +2` to `h = +3` buys only another `1.4 ms` while "
                "costing an extra 16.7% peer read load—classic diminishing marginal returns."
            ),
            warning(
                "The Hedge Amplification Trap Under Global Saturation",
                "Speculative hedging is magic against *independent* stragglers (one waking laptop, "
                "one busy disk), but it carries a well-known distributed-systems hazard: if *every* "
                "peer in the cluster is simultaneously CPU- or bandwidth-saturated, raising `h` from "
                "`0` to `+4` adds 67% extra load onto already drowning servers, making tail latency "
                "worse rather than better. That is why S3-Hive caps `hedged_read_fanout` at `4`, "
                "imposes an explicit `hedge_cost = 0.015 * fanout` term inside `AiCortex::evaluate_fitness`, "
                "and gives the UCB1 bandit both `IncreaseHedgeFanout` and `DecreaseHedgeFanout` "
                "arms—plus automatic rollback if a fan-out bump ever hurts p99 (Chapter 12).",
            ),
            h2("Viral Mitosis: Organic Edge Cloning for Hot Objects"),
            p(
                "Hedged reads protect against slow peers, and the gateway's L1 `HotCache` (default "
                "`64 MiB`, up to `256 MiB`, caching objects `≤ 16 MiB`) absorbs repeated reads hitting "
                "the *same* gateway. Yet in a multi-device swarm—say, five family members browsing "
                "a newly uploaded vacation album from different laptops, or a CI farm pulling the "
                "same container layer from multiple nodes—different gateways can still hammer the "
                "single primary host assigned to shard `#0`."
            ),
            p(
                "S3-Hive borrows one more biological trick to dissolve hot-key bottlenecks: "
                "**Viral Mitosis** (`HiveOrganism::maybe_trigger_viral_mitosis`). Whenever an "
                "object's recorded access count crosses a multiple of `genome.mitosis_access_threshold` "
                "(default `5` reads, tightened down to `3` by the AI Cortex when cache hit rate dips), "
                "the organism inspects shard `#0` of the object. As long as shard `#0` currently has "
                "fewer than `3` holders (`shard.assigned_nodes.len() < 3`—preventing runaway "
                "replication storms), S3-Hive filters all cluster peers not yet holding shard `#0`, "
                "ranks them with `placement::rank_peers_for_read` (which fuses EWMA RTT, pheromone, "
                "trust, *and* hardware `health_weight`), fetches and BLAKE3-verifies shard `#0` from "
                "an existing healthy holder, writes the clone onto the top-ranked edge peer, and "
                "appends that peer to `shard.assigned_nodes`."
            ),
            code(
                "rust",
                "Listing 9-3: Viral Mitosis cloning hot shard #0 to low-RTT edge peers in crates/s3-fly-swarm/src/organism.rs",
                """
async fn maybe_trigger_viral_mitosis(&self, meta: &ObjectMetadata, hits: u64) {
    let threshold = self.cortex.genome().mitosis_access_threshold;
    if hits == 0 || hits % threshold != 0 {
        return;
    }
    // Check if first data shard can be cloned to an additional fastest peer not yet holding it
    let Some(shard) = meta.shards.first() else {
        return;
    };
    if shard.assigned_nodes.len() >= 3 {
        return;
    }

    let nodes = self.list_nodes();
    let node_refs: Vec<&NodeInfo> = nodes
        .iter()
        .filter(|n| !shard.assigned_nodes.contains(&n.id))
        .collect();
    let ranked = rank_peers_for_read(&node_refs);
    let Some(target) = ranked.first() else {
        return;
    };

    // Read shard from an existing healthy holder and clone it onto `target`
    let mut shard_bytes = None;
    for holder in &shard.assigned_nodes {
        let Some(p) = self.peers.get(holder).map(|e| e.value().clone()) else {
            continue;
        };
        if let Ok((Some(bytes), _)) = p.get_shard_raw(&shard.blake3_hash).await {
            if blake3_hex(&bytes) == shard.blake3_hash {
                shard_bytes = Some(bytes);
                break;
            }
        }
    }
    if let Some(bytes) = shard_bytes {
        if let Some(target_peer) = self.peers.get(&target.id).map(|e| e.value().clone()) {
            if target_peer.put_shard(&shard.blake3_hash, &bytes).await.is_ok() {
                let mut new_holders = shard.assigned_nodes.clone();
                new_holders.push(target.id.clone());
                let _ = self.metadata.update_object_shards(
                    &meta.bucket, &meta.key, &meta.version_id, shard.index, new_holders,
                );
                self.viral_mitosis_clones.fetch_add(1, Ordering::Relaxed);
                self.emit_event(
                    OrganismEventKind::ViralMitosis,
                    &target.id,
                    format!(
                        "Hot object {}/{} ({hits} reads) underwent mitosis -> cloned shard #0 to edge host {}",
                        meta.bucket, meta.key, target.id
                    ),
                );
            }
        }
    }
}
                """,
            ),
            p(
                "Notice how Viral Mitosis and hedged reads amplify one another cleanly. The very "
                "next time any gateway executes `decode_single_stripe`, the inner loop iterates "
                "over *all* `nid in &shard.assigned_nodes` and picks whichever holder of shard `#0` "
                "currently has the highest pheromone affinity score. Without changing a single byte "
                "of the Reed-Solomon matrix or touching cold archive objects, viral content "
                "organically spreads to the fastest, healthiest edge peers in the colony—and cold "
                "archival backups pay zero extra storage overhead."
            ),
            note(
                "From Fast Routing to Hardware Empathy",
                "Everything in this chapter relied on a single hidden variable: `device_profile.health_weight()`. "
                "Weighted HRW raises it to the `1.45` power; `read_affinity_score` blends it into "
                "Viral Mitosis target choice; and `is_storage_eligible()` filters out devices that "
                "should never carry shards at all. In Chapter 10, we open up `crates/s3-fly-core/src/device.rs` "
                "to see how S3-Hive probes live OS telemetry, models silicon mortality along a "
                "bathtub wear-out curve, and proactively evacuates shards off aging drives before "
                "they die.",
            ),
        ],
    }


def _chapter_10() -> dict:
    return {
        "part": 3,
        "part_title": "Biological Intelligence, Hardware Empathy & Self-Healing",
        "part_subtitle": (
            "Eliminating tail latency with speculative hedging, sensing real hardware wear, "
            "neutralizing bit-rot and ransomware, and tuning DNA with online bandits."
        ),
        "number": 10,
        "title": "Hardware Empathy: Live OS Telemetry & Youth Migration",
        "epigraph": (
            "The network is reliable. Latency is zero. Bandwidth is infinite. "
            "The topology does not change.",
            "Peter Deutsch, Eight Fallacies of Distributed Computing (1994)",
        ),
        "summary": (
            "Enterprise storage engines assume every server in a rack is an identical, always-on "
            "commodity box—an assumption that breaks catastrophically when a cluster mixes Apple "
            "Silicon desktops, 4-bay NAS boxes, aging laptops, iPhones, and offsite cloud witnesses. "
            "This chapter dissects S3-Hive's seven DeviceClass tiers, bathtub wear-out curve, "
            "pure-std OS hardware probes, and autonomous Youth Migration engine."
        ),
        "blocks": [
            h2("The Uniform-Node Fallacy in Personal and Hybrid Clouds"),
            p(
                "Classic distributed storage papers—Google GFS, Amazon Dynamo, Ceph RADOS, and "
                "MinIO—share an unspoken architectural luxury: **hardware homogeneity**. Inside a "
                "managed datacenter, a storage pool consists of hundreds of identical 2U rackmount "
                "servers, all bolted to dual-redundant PDUs, wired to 25 GbE top-of-rack switches, "
                "and retired together on a synchronized 4-year depreciation schedule. In that world, "
                "treating every node as an interchangeable unit of equal weight is not merely "
                "convenient; it is approximately true."
            ),
            p(
                "Step outside the hyperscale datacenter into a real household, independent film "
                "studio, research lab, or hybrid edge deployment, and the uniform-node assumption "
                "turns into an active distributed-systems bug. Look at a typical S3-Hive colony: "
                "an always-on M4 Mac Studio plugged into a UPS (`99%` uptime, `0.8%` AFR); a 4-bay "
                "Linux NAS in a closet (`99%` uptime); a $5/month offsite S3 Cloud Witness holding "
                "encrypted parity in another city (`99.9%` uptime, `0.5%` AFR); a MacBook Pro whose "
                "lid closes every evening at 11 PM (`72%` uptime); an aging 2018 laptop with 82% "
                "NVMe flash wear and a 93%-full disk; and three family iPhones whose operating "
                "system freezes background sockets thirty seconds after the screen dims."
            ),
            p(
                "If your placement engine treats those seven devices identically, three quiet "
                "disasters unfold within the first week:"
            ),
            bullets([
                "**Mobile Repair Storms**: Placing Reed-Solomon shards on iPhones or Android "
                "phones guarantees constant false-dead SWIM alerts every time a phone locks its "
                "screen, triggering endless background Macrophage rebuilds, draining mobile "
                "batteries, and thrashing flash cells.",
                "**Mortality Concentration**: A 7-year-old drive whose Annual Failure Rate has "
                "climbed 4.5× above baseline continues receiving the exact same share of new "
                "writes as a 3-month-old Mac Studio—maximizing the chance that an unhealed failure "
                "strikes a heavily loaded stripe.",
                "**Dishonest Durability Math**: Reporting \"15.9 nines of durability\" from a "
                "textbook IID Markov formula while five of your nodes sit on the same apartment "
                "power strip—or sleep eight hours a night—lulls users into a false sense of "
                "invincibility right before a single surge or laptop theft wipes out quorum.",
            ]),
            analogy(
                "Biological Triage: Protecting Fragile Limbs While Trusting the Spine",
                "Warm-blooded organisms never treat every appendage as interchangeable tissue. "
                "When temperatures drop, vasoconstriction pulls blood flow away from exposed "
                "fingers and toes to keep the heart, lungs, and brain continuously supplied. "
                "And as cells age and accumulate DNA wear, tissues proactively cycle fresh cells "
                "into service long before an organ suffers necrotic failure.\n\n"
                "S3-Hive calls this principle **Hardware Empathy**: every node continuously senses "
                "its own physical reality—chassis class, chronological age, NVMe SMART flash wear, "
                "free filesystem capacity, AC vs. battery power, and observed heartbeat duty cycle—"
                "and encodes that reality directly into placement weights, quorum eligibility, and "
                "proactive shard evacuation.",
            ),
            fig(
                "assets/plate_cortex_migration.jpg",
                "Figure 10-1: Hardware Youth Migration — proactively evacuating luminous shards from a weathered aging laptop onto gleaming new hardware guided by telemetry.",
                "plate",
            ),
            h2("The Seven DeviceClass Tiers and Why Phones Are ClientOnly"),
            p(
                "Hardware Empathy begins in `crates/s3-fly-core/src/device.rs` with the `DeviceClass` "
                "enum. Rather than forcing users to hand-tune cryptic numeric weights, S3-Hive "
                "models seven real-world hardware archetypes, each anchored to empirical baseline "
                "reliability (`base_weight`), new-hardware Annual Failure Rate (`base_afr`), "
                "realistic sleep/availability duty cycle (`uptime_score`), and default shard "
                "eligibility (`default_storage_eligible`):"
            ),
            table(
                "Table 10-1: S3-Hive DeviceClass Hardware Reliability Tiers, Default Uptime, and Wear-Adjusted AFR",
                [
                    "DeviceClass",
                    "base_weight",
                    "base_afr (<1.5y)",
                    "Preset Uptime",
                    "Storage Eligible",
                    "health_weight (0.5y)",
                    "health_weight (5.0y)",
                    "Effective AFR (5.0y / 7.5y)",
                ],
                [
                    ["`MacDesktop`", "1.00", "0.8%", "0.990", "Yes", "0.990", "0.564", "1.40% / 3.64%"],
                    ["`CloudWitness`", "0.99", "0.5%", "0.999", "Yes", "0.989", "0.564", "0.88% / 2.27%"],
                    ["`LinuxServerNas`", "0.96", "1.4%", "0.990", "Yes", "0.950", "0.542", "2.46% / 6.36%"],
                    ["`MacLaptop`", "0.92", "1.1%", "0.720", "Yes", "0.662", "0.378", "1.93% / 5.00%"],
                    ["`WindowsDesktop`", "0.80", "2.2%", "0.880", "Yes", "0.704", "0.401", "3.86% / 10.00%"],
                    ["`Phone`", "0.72", "2.6%", "0.350", "No (`ClientOnly`)", "0.214", "0.122", "4.56% / 11.82%"],
                    ["`EdgeVirtual`", "0.60", "3.8%", "0.900", "Yes", "0.540", "0.308", "6.67% / 17.27%"],
                ],
            ),
            h3("Why Mobile Devices Default to StorageRole::ClientOnly"),
            p(
                "Look closely at the `Phone` row in Table 10-1. Modern iPhones and flagship Android "
                "phones actually contain fast, reliable flash storage (`base_weight = 0.72`), so "
                "naive designers are tempted to recruit them as full storage nodes. In practice, "
                "mobile operating systems aggressively suspend background network daemons roughly "
                "30 seconds after the user locks the screen to preserve battery life—yielding a "
                "realistic continuous server availability near `0.35` (and killing background TCP/QUIC "
                "listeners unpredictably when switching between Wi-Fi and 5G)."
            ),
            p(
                "S3-Hive therefore assigns `DeviceClass::Phone` to the **`StorageRole::ClientOnly`** "
                "architectural tier—enforced directly in Rust via `DeviceClass::default_storage_eligible()` "
                "returning `false` (`!matches!(self, Self::Phone)`), persisted on `DeviceProfile.storage_eligible`, "
                "and surfaced in `lifecycle_badge()` as `\"Client Only\"`. Inside `NodeInfo::is_storage_eligible()` "
                "(`crates/s3-fly-core/src/types.rs`), every placement, Macrophage healing, and Youth "
                "Migration pass enforces two hard invariants simultaneously:"
            ),
            bullets([
                "**Zero Shard Churn on Mobile**: Because `device_profile.storage_eligible == false`, "
                "`select_placement_nodes` and `heal_swarm` place **zero** durability-critical "
                "Reed-Solomon shards on phones. Mobile devices still enjoy full upload, browse, "
                "Common Space collaboration, and zero-knowledge Private Vault decryption—with zero "
                "background repair drain and zero false-dead quorum churn.",
                "**Hard Quota Protection**: Even on a storage-eligible desktop or NAS, if the user "
                "configured `--storage-quota-mb` (`storage_quota_bytes > 0`) and `bytes_stored >= storage_quota_bytes`, "
                "`is_storage_eligible()` flips to `false` automatically (while `DiskShardStore::put_shard` "
                "independently guards the disk with HTTP `507 InsufficientStorage`).",
            ]),
            fig(
                "../diagrams/07-cloud-witness-and-youth-migration.svg",
                "Figure 10-2: Live OS hardware probing, device weight scoring, Youth Migration flow, and offsite Cloud Witness quorum.",
                "wide",
            ),
            h2("The Bathtub Wear-Out Curve: Modeling Age, SMART Wear, Power, and Disk Pressure"),
            p(
                "In reliability engineering, physical hardware lifetimes follow the classic **bathtub "
                "curve**: early infant mortality (usually caught during burn-in or warranty), a long "
                "flat prime period of low constant failure rate, and a steep wear-out climb as NAND "
                "write-erase cycles deplete, thermal paste dries, capacitors age, and mechanical "
                "bearings wear. Backblaze's multi-year drive-fleet studies and Google's datacenter "
                "SSD reliability papers confirm the same sharp inflection around years 3–5—and show "
                "that uncorrectable flash errors correlate even more tightly with NVMe SMART wear-level "
                "percentage than with calendar age alone."
            ),
            p(
                "S3-Hive encodes this physical mortality directly inside `DeviceProfile::age_factor()` "
                "as a continuous piecewise-linear decay curve multiplied by a live NVMe SMART wear "
                "derating factor, clamped to `[0.15, 1.0]`:"
            ),
            eq(
                "<i>base</i>(<i>a</i>) = "
                "1.00 &nbsp;(<i>a</i> &le; 1.5); &nbsp;&nbsp;"
                "1.00 &minus; 0.06(<i>a</i> &minus; 1.5) &nbsp;(1.5 &lt; <i>a</i> &le; 3.0); &nbsp;&nbsp;"
                "0.91 &minus; 0.17(<i>a</i> &minus; 3.0) &nbsp;(3.0 &lt; <i>a</i> &le; 5.0); &nbsp;&nbsp;"
                "0.57 &minus; 0.14(<i>a</i> &minus; 5.0) &nbsp;(5.0 &lt; <i>a</i> &le; 7.0); &nbsp;&nbsp;"
                "0.22 &nbsp;(<i>a</i> &gt; 7.0)<br/>"
                "<i>age_factor</i> = clamp(&thinsp;<i>base</i>(<i>a</i>) &middot; <i>wear_mult</i>(SMART),&thinsp; 0.15,&thinsp; 1.0&thinsp;)<br/>"
                "<i>health_weight</i> = clamp(&thinsp;<i>W</i><sub>base</sub> &middot; <i>age_factor</i> &middot; clamp(<i>U</i>, 0.3, 1.0) &middot; <i>M</i><sub>power</sub> &middot; <i>M</i><sub>disk</sub>,&thinsp; 0.05,&thinsp; 1.0&thinsp;)<br/>"
                "<i>AFR</i><sub>eff</sub> = clamp(&thinsp;<i>AFR</i><sub>base</sub> / max(<i>age_factor</i>, 0.22),&thinsp; 0.004,&thinsp; 0.35&thinsp;)",
                "Exact bathtub decay, SMART wear derating (≥50% → 0.78, ≥75% → 0.45, ≥90% → 0.25), "
                "battery multiplier (M_power = 0.85 unplugged), and disk-full multiplier "
                "(M_disk = 0.70 at ≥85%, 0.35 at ≥92%) in crates/s3-fly-core/src/device.rs.",
            ),
            fig(
                "assets/charts/chart_02_hardware_wear_curve.png",
                "Figure 10-3: Exact S3-Hive hardware age_factor() decay curve and escalating effective AFR across 0–8.5 years.",
                "wide",
            ),
            p(
                "Figure 10-3 visualizes both sides of the curve. During the first `1.5 years`, a "
                "healthy drive carries a full `1.00` multiplier (`Prime` tier). Between years `1.5` "
                "and `3.0`, weight eases gently at `-6%/yr` down to `0.91`. Crossing year `3.0`, "
                "the slope steepens nearly threefold to `-17%/yr`, hitting `0.74` at year `4.0` "
                "(the shaded **Youth Migration Zone**) and `0.57` at year `5.0`, before continuing "
                "down at `-14%/yr` to `0.29` at year `7.0` and flooring at `0.22` beyond year `7.0`. "
                "Look at the dashed crimson curve in the left panel: if a drive reports `SMART ≥ 75%` "
                "wear—even on a 1-year-old machine pounded by heavy video-editing scratch writes—"
                "`wear_mult = 0.45` slashes its placement weight immediately, pushing it straight "
                "into Youth Migration before catastrophic NAND block failure arrives."
            ),
            table(
                "Table 10-2: Exact DeviceProfile::age_factor() Across Chronological Age and NVMe SMART Wear",
                ["Hardware Age", "Healthy SSD (<50%)", "Moderate Wear (50–74%)", "High Wear (75–89%)", "Critical Wear (≥90%)"],
                [
                    ["0.0 – 1.5 yr", "1.000", "0.780", "0.450 (Migrate)", "0.250 (Migrate)"],
                    ["2.0 yr", "0.970", "0.757", "0.436 (Migrate)", "0.242 (Migrate)"],
                    ["3.0 yr", "0.910", "0.710", "0.410 (Migrate)", "0.228 (Migrate)"],
                    ["4.0 yr (Threshold)", "0.740 (Migrate)", "0.577 (Migrate)", "0.333 (Migrate)", "0.185 (Migrate)"],
                    ["5.0 yr", "0.570 (Migrate)", "0.445 (Migrate)", "0.257 (Migrate)", "0.150 (Floor)"],
                    ["6.0 yr", "0.430 (Migrate)", "0.335 (Migrate)", "0.193 (Migrate)", "0.150 (Floor)"],
                    ["7.0 yr", "0.290 (Migrate)", "0.226 (Migrate)", "0.150 (Floor)", "0.150 (Floor)"],
                    ["8.0+ yr", "0.220 (Migrate)", "0.172 (Migrate)", "0.150 (Floor)", "0.150 (Floor)"],
                ],
            ),
            p(
                "Alongside age and SMART wear, three live operational signals modulate `health_weight()` "
                "continuously in real time: (1) **Power state**, applying a `0.85×` multiplier "
                "whenever a `battery_powered` laptop unplugs from AC power so new writes lean gently "
                "toward plugged-in desktops and NAS boxes; (2) **Disk-full headroom**, applying `0.70×` "
                "once OS filesystem utilization hits `≥ 85%` and a steep `0.35×` brake at `≥ 92%` so "
                "a nearly full drive gracefully sheds write pressure before throwing `ENOSPC`; and "
                "(3) **Rolling heartbeat uptime** (`record_heartbeat`), which after 10+ SWIM probes "
                "organically blends observed availability (`0.8 * old + 0.2 * (heartbeat_ok / heartbeat_total)`, "
                "clamped to `[0.25, 0.999]`) so a laptop that actually stays awake on a desk dock "
                "24/7 automatically earns desktop-class uptime credit!"
            ),
            code(
                "rust",
                "Listing 10-1: Bathtub wear-out decay, composite health_weight(), and Youth Migration predicates in crates/s3-fly-core/src/device.rs",
                """
pub fn age_factor(&self) -> f64 {
    let age = self.age_years.max(0.0);
    let base = if age <= 1.5 {
        1.00
    } else if age <= 3.0 {
        1.00 - (age - 1.5) * 0.06 // 1.00 -> 0.91
    } else if age <= 5.0 {
        0.91 - (age - 3.0) * 0.17 // 0.91 -> 0.57
    } else if age <= 7.0 {
        0.57 - (age - 5.0) * 0.14 // 0.57 -> 0.29
    } else {
        0.22
    };
    // Factor in real NVMe SMART wear percentage when reported!
    let wear_mult = match self.smart_wear_percent {
        Some(w) if w >= 90 => 0.25,
        Some(w) if w >= 75 => 0.45,
        Some(w) if w >= 50 => 0.78,
        _ => 1.0,
    };
    (base * wear_mult).clamp(0.15, 1.0)
}

pub fn health_weight(&self) -> f64 {
    let power_mult = if self.battery_powered && !self.on_ac_power {
        0.85
    } else {
        1.0
    };
    let disk_mult = if self.disk_used_percent() >= 92.0 {
        0.35
    } else if self.disk_used_percent() >= 85.0 {
        0.70
    } else {
        1.0
    };
    (self.device_class.base_weight()
        * self.age_factor()
        * self.uptime_score.clamp(0.3, 1.0)
        * power_mult
        * disk_mult)
        .clamp(0.05, 1.0)
}

pub fn is_aging(&self) -> bool {
    self.age_years >= 4.0
        || self.smart_wear_percent.map(|w| w >= 75).unwrap_or(false)
        || self.disk_used_percent() >= 90.0
        || self.health_weight() < 0.60
}

pub fn is_youth_target(&self) -> bool {
    self.storage_eligible
        && !self.is_aging()
        && self.age_years <= 2.5
        && self.health_weight() >= 0.65
        && self.disk_used_percent() < 85.0
}
                """,
            ),
            h2("Zero-Unsafe, Pure-std OS Hardware Probes"),
            p(
                "A common objection to hardware-aware storage systems is portability: calling "
                "macOS `IOKit` C APIs, Linux `ioctl`/`libudev` bindings, and Windows WMI COM "
                "interfaces pulls in brittle native build dependencies, cross-compilation headaches, "
                "and hundreds of lines of `unsafe` pointer casting. S3-Hive deliberately takes a "
                "radically simpler, **100% pure-`std`, zero-`unsafe`** engineering path inside "
                "`DeviceProfile`—querying stable OS interfaces every 30 seconds (every sixth tick "
                "of the 5-second background telemetry loop) and degrading gracefully to safe "
                "defaults inside minimal Docker containers:"
            ),
            bullets([
                "**Filesystem Capacity (`probe_disk_telemetry`)**: Executes `df -k <data_dir>` on "
                "Unix hosts, parses the 1 KiB total and available columns from line 2, converts to "
                "bytes via `saturating_mul(1024)`, and updates both `DeviceProfile` and `NodeInfo.capacity_bytes`.",
                "**Power & Battery State (`probe_power_state`)**: On macOS, executes `pmset -g batt` "
                "and checks for `\"AC Power\"` vs `\"Battery Power\"` while extracting the live "
                "`%` token. On Linux, walks `/sys/class/power_supply/*`, reading `online` (`0`/`1`) "
                "and `capacity` (`0..=100`) directly from `sysfs` without spawning a subprocess.",
                "**Continuous OS Uptime (`probe_os_uptime_hours`)**: On Linux, reads the leading "
                "float from `/proc/uptime` and divides by `3600.0`. On macOS, runs `sysctl -n kern.boottime`, "
                "parses `{ sec = <epoch>, usec = ... }`, and subtracts `boot_sec` from `Utc::now().timestamp()`.",
                "**Automatic Hardware Identity (`detect_local`)**: At boot on macOS, queries "
                "`sysctl -n hw.model` (e.g., `Mac15,10` or `MacBookPro18,3`), classifying `macbook` "
                "identifiers into `DeviceClass::MacLaptop` and `mac`/`imac` desktops into "
                "`DeviceClass::MacDesktop`, while external NVMe SMART monitors can push live wear "
                "percentages at any time via `HiveOrganism::report_node_smart_wear(node_id, wear_percent)`.",
            ]),
            code(
                "rust",
                "Listing 10-2: Pure-std, zero-unsafe OS telemetry probes in crates/s3-fly-core/src/device.rs",
                """
pub fn probe_disk_telemetry(path: &std::path::Path) -> (u64, u64) {
    #[cfg(unix)]
    {
        if let Ok(out) = std::process::Command::new("df")
            .args(["-k", &path.to_string_lossy()])
            .output()
        {
            if out.status.success() {
                let txt = String::from_utf8_lossy(&out.stdout);
                if let Some(line) = txt.lines().nth(1) {
                    let cols: Vec<&str> = line.split_whitespace().collect();
                    if cols.len() >= 4 {
                        let total_kb = cols[1].parse::<u64>().unwrap_or(0);
                        let avail_kb = cols[3].parse::<u64>().unwrap_or(0);
                        return (total_kb.saturating_mul(1024), avail_kb.saturating_mul(1024));
                    }
                }
            }
        }
    }
    (0, 0)
}

pub fn probe_power_state() -> (bool, Option<u8>) {
    #[cfg(target_os = "macos")]
    {
        if let Ok(out) = std::process::Command::new("pmset").args(["-g", "batt"]).output() {
            if out.status.success() {
                let txt = String::from_utf8_lossy(&out.stdout);
                let on_ac = txt.contains("AC Power") || !txt.contains("Battery Power");
                let pct = txt
                    .split(|c: char| !c.is_ascii_digit() && c != '%')
                    .find_map(|tok| tok.strip_suffix('%').and_then(|n| n.parse::<u8>().ok()))
                    .map(|p| p.min(100));
                return (on_ac, pct);
            }
        }
        (true, None)
    }
    #[cfg(target_os = "linux")]
    {
        let (mut on_ac, mut pct) = (true, None);
        if let Ok(entries) = std::fs::read_dir("/sys/class/power_supply") {
            for entry in entries.flatten() {
                let p = entry.path();
                if let Ok(online) = std::fs::read_to_string(p.join("online")) {
                    if online.trim() == "0" { on_ac = false; }
                    else if online.trim() == "1" { on_ac = true; }
                }
                if let Ok(cap) = std::fs::read_to_string(p.join("capacity")) {
                    if let Ok(v) = cap.trim().parse::<u8>() { pct = Some(v.min(100)); }
                }
            }
        }
        (on_ac, pct)
    }
    #[cfg(not(any(target_os = "macos", target_os = "linux")))]
    { (true, None) }
}
                """,
            ),
            clever(
                "Why Pure-std Probes Beat Native C FFI in Storage Daemons",
                "Storage daemons must compile cleanly across macOS Apple Silicon, Linux x86_64/ARM64 "
                "(including Raspberry Pi and Synology NAS containers), and Windows with minimal "
                "supply-chain surface. Running `df -k` or reading `/proc/uptime` once every 30 "
                "seconds costs well under `0.01%` CPU, adds zero `unsafe` blocks to the audit "
                "boundary, never deadlocks inside a C driver, and fails closed to conservative "
                "defaults (`on_ac_power = true`, `disk_total = 0`) if a container sandbox omits "
                "a proc/sysfs mount.",
            ),
            h2("Autonomous Youth Migration: Evacuating Shards Before Drives Die"),
            p(
                "Weighted HRW prevents *new* writes from piling onto an old or nearly full disk, "
                "but what about the terabytes of archival family photos and project backups that "
                "were written onto your 2019 MacBook three years ago when it was still young? "
                "Traditional storage clusters wait passively until that drive dies—entering an "
                "emergency degraded state where losing one more peer could breach quorum. S3-Hive "
                "refuses to wait for a funeral. Instead, background loop #6 invokes "
                "`HiveOrganism::migrate_from_aging_devices` every `28 seconds` (also triggerable "
                "immediately via `POST /_fly/nodes/migrate-youth`)."
            ),
            p(
                "Youth Migration cleanly separates the fleet into **donors** (`is_aging()`—any "
                "routable node with `age_years >= 4.0`, `smart_wear_percent >= 75`, "
                "`disk_used_percent() >= 90.0`, or `health_weight() < 0.60`) and **youth targets** "
                "(`is_youth_target()`—any `storage_eligible` node that is not aging, `age_years <= 2.5`, "
                "`health_weight() >= 0.65`, and `disk_used_percent() < 85.0`), sorted in descending "
                "order of `health_weight()`."
            ),
            p(
                "The subtlety in migrating erasure-coded shards lies in **stripe anti-colocation**. "
                "Suppose stripe `#4` of a 4K video has its ten `RS(6, 4)` shards spread across ten "
                "hosts, including `old-macbook-2019` (holding shard `#3`) and `mac-studio-m4` "
                "(already holding shard `#0`). If Youth Migration blindly copied shard `#3` onto "
                "the highest-weight youth target (`mac-studio-m4`), the Mac Studio would now hold "
                "*two* shards of stripe `#4`—quietly reducing the stripe's fault tolerance from 4 "
                "hosts down to 3! `migrate_from_aging_devices` prevents this bug explicitly by "
                "tracking `used_in_stripe: HashSet<String>` across every shard of the stripe and "
                "selecting the highest-weight youth target *not yet present in `used_in_stripe`*:"
            ),
            code(
                "rust",
                "Listing 10-3: Autonomous Youth Migration with stripe anti-colocation and LEDBAT pacing in crates/s3-fly-swarm/src/organism.rs",
                """
pub async fn migrate_from_aging_devices(&self) -> Result<YouthMigrationReport> {
    let nodes = self.list_nodes();
    let aging_ids: HashSet<String> = nodes
        .iter()
        .filter(|n| n.is_routable() && n.device_profile.is_aging())
        .map(|n| n.id.clone())
        .collect();

    let mut youth_targets: Vec<NodeInfo> = nodes
        .iter()
        .filter(|n| n.is_storage_eligible() && n.device_profile.is_youth_target())
        .cloned()
        .collect();
    youth_targets.sort_by(|a, b| {
        b.device_profile.health_weight().total_cmp(&a.device_profile.health_weight())
    });

    // ... iterate every live object and every 4 MiB stripe ...
    for (stripe_idx_opt, shard_list) in stripe_sets {
        let mut used_in_stripe: HashSet<String> = shard_list
            .iter()
            .flat_map(|s| s.assigned_nodes.iter().cloned())
            .collect();

        for shard in &shard_list {
            let Some(old_id) = shard.assigned_nodes.iter()
                .find(|nid| aging_ids.contains(*nid)).cloned()
            else { continue; };

            // Never co-locate two shards of the same stripe if a clean youth target exists!
            let candidate = youth_targets
                .iter()
                .find(|n| !used_in_stripe.contains(&n.id))
                .or_else(|| {
                    let len = youth_targets.len();
                    (0..len).find_map(|off| {
                        let n = &youth_targets[(target_rr + off) % len];
                        if !shard.assigned_nodes.contains(&n.id) {
                            target_rr = (target_rr + off + 1) % len;
                            Some(n)
                        } else { None }
                    })
                });
            let Some(dest_node) = candidate else { continue; };

            // Fetch from a healthy holder, verify BLAKE3, write atomically to youth target
            if dest_peer.put_shard(&shard.blake3_hash, &bytes).await.is_ok() {
                let mut next_holders: Vec<String> = shard.assigned_nodes.iter()
                    .filter(|id| *id != &old_id).cloned().collect();
                if !next_holders.contains(&dest_node.id) {
                    next_holders.push(dest_node.id.clone());
                }
                // Atomically commit catalog update (stripe or legacy)
                // ... update_stripe_shards / update_object_shards ...
                used_in_stripe.insert(dest_node.id.clone());
                self.total_youth_migrations.fetch_add(1, Ordering::Relaxed);
                self.pace_repair_bytes(bytes.len()).await; // LEDBAT repair pacing!
            }
        }
    }
    Ok(report)
}
                """,
            ),
            p(
                "Look at the crash-safety ordering in Listing 10-3: **copy first, BLAKE3-verify "
                "second, atomic `put_shard` (`temp → fsync → rename`) third, metadata pointer swap "
                "fourth, and deferred garbage collection last**. S3-Hive never deletes the old shard "
                "inline during migration. Instead, removing `old_id` from `assigned_nodes` leaves "
                "the stale `.shard` file unreferenced on the aging disk until the safe orphan "
                "garbage collector (`gc_orphan_shards(120)`, running every second migration cycle "
                "with a `120 s` grace window) sweeps it away cleanly. If the power cord is yanked "
                "at any microsecond during Youth Migration, zero bytes can ever be lost—and calling "
                "`self.pace_repair_bytes(bytes.len()).await` after each migrated shard guarantees "
                "that evacuating a worn-out laptop never starves foreground S3 reads or writes."
            ),
            warning(
                "Hardware Empathy Cannot Cure a Single Failure Domain Alone",
                "Even if every machine in your living room is a gleaming 2-month-old M4 Mac Studio "
                "with `health_weight = 0.99`, `compute_realistic_durability_report` in "
                "`crates/s3-fly-core/src/durability.rs` refuses to flatter you. When all storage-eligible "
                "nodes share `distinct_failure_domains == 1`, a single house fire, theft, or surge "
                "dominates the Markov chain, capping `effective_durability_nines` near `~2.0 nines` "
                "and surfacing an explicit `quorum_warning`. Attaching a lightweight offsite "
                "`DeviceClass::CloudWitness` (`base_weight = 0.99`, `base_afr = 0.5%`, "
                "`uptime_score = 0.999`, storing only opaque AES-256-GCM ciphertext parity via "
                "`--s3-witness`) plus peers in separate physical locations is what turns fresh "
                "hardware into genuine multi-site durability and 24/7 read quorum.",
            ),
        ],
    }


def _chapter_11() -> dict:
    return {
        "part": 3,
        "part_title": "Biological Intelligence, Hardware Empathy & Self-Healing",
        "part_subtitle": (
            "Eliminating tail latency with speculative hedging, sensing real hardware wear, "
            "neutralizing bit-rot and ransomware, and tuning DNA with online bandits."
        ),
        "number": 11,
        "title": "White Blood Cells for Hard Drives: Adaptive Immunity & LEDBAT Macrophages",
        "epigraph": (
            "Everything fails, all the time.",
            "Werner Vogels, CTO of Amazon (2006)",
        ),
        "summary": (
            "Whole-disk crashes are noisy and easy to spot; silent bit-rot, firmware phantom "
            "writes, misbehaving peers, and ransomware delete storms destroy data quietly. "
            "This chapter dissects S3-Hive's adaptive immune crate (s3-fly-immune), Byzantine "
            "trust decay and quarantine, T-cell token-bucket throttling, real-time ransomware "
            "versioning shields, and LEDBAT-paced Macrophage self-healing."
        ),
        "blocks": [
            h2("The Silent Killer of Archival Data: UBER, Firmware Bugs, and Bit-Rot"),
            p(
                "When a hard drive's spindle motor seizes or an SSD controller bricks itself, the "
                "operating system screams `EIO` immediately. Fail-stop crashes are loud, dramatic, "
                "and—paradoxically—the *easiest* failure mode in distributed storage. Far deadlier "
                "is **silent data corruption**: a drive returns `HTTP 200 OK` and a full 683 KiB "
                "buffer of bytes with zero kernel errors, yet a single bit inside that shard has "
                "flipped due to cosmic-ray DRAM upset, NAND charge leakage on a cold laptop left in "
                "a closet for six months, an unshielded SATA/USB cable glitch, or a storage controller "
                "firmware bug that dropped a write silently."
            ),
            p(
                "Drive manufacturers publish this risk right on the datasheet as the **Uncorrectable "
                "Bit Error Rate (UBER)**—typically `10⁻¹⁴` to `10⁻¹⁵` for consumer HDDs and SSDs. "
                "`10⁻¹⁴` sounds infinitesimally small until you convert bits to terabytes: `10¹⁴` "
                "bits is merely **12.5 TB**. Across a multi-device family archive or studio cluster "
                "scrubbing tens of terabytes over five years, silent bit errors are not a theoretical "
                "edge case—they are a statistical certainty. Worse, in traditional hardware RAID-5 "
                "or filesystems lacking end-to-end cryptographic hashes (like ext4 or NTFS without "
                "application-level integrity), a periodic RAID parity check cannot tell *which* "
                "drive lied. It routinely recomputes parity from the corrupted data block, "
                "permanently baking silent rot into the archive—or worse, lets a single flipped bit "
                "cascade through a compressed archive or encrypted file until the entire asset fails "
                "to open years later."
            ),
            p(
                "In a decentralized multi-person swarm, storage engineers must also confront a "
                "second class of corruption that datacenter RAID never faces: **Byzantine or "
                "compromised peers**. A peer node might suffer a failing RAM stick that corrupts "
                "every shard passing through memory, run an outdated disk driver, or fall under the "
                "control of malware attempting to poison or wipe a shared bucket. Defending archival "
                "data over decades therefore requires treating storage integrity not as a static "
                "checksum check at write time, but as a living **adaptive immune system**."
            ),
            analogy(
                "Innate vs. Adaptive Immunity in Biological Tissue",
                "Vertebrate biology does not rely on a single castle wall around the skin. It "
                "layers four distinct defenses: (1) every cell presents cryptographic surface "
                "antigens (MHC molecules) that distinguish healthy self from mutated or infected "
                "tissue; (2) **T-cells** patrol entry membranes to throttle runaway pathogens "
                "before they overwhelm systemic resources; (3) infected or necrotic cells are "
                "**quarantined and walled off** from healthy circulation; and (4) **Macrophages** "
                "sweep continuously through tissue to digest damaged debris and trigger clean "
                "cellular regeneration—without spiking a destructive fever.\n\n"
                "S3-Hive maps every layer directly to executable Rust in `crates/s3-fly-immune/src/lib.rs` "
                "and `crates/s3-fly-swarm/src/organism.rs`: BLAKE3 content hashes serve as "
                "unforgeable cell antigens, the T-cell token bucket enforces adaptive `HTTP 429` "
                "backpressure, Byzantine trust decay quarantines corrupted peers, the Ransomware "
                "Shield preserves mass-deleted objects as soft `DeleteMarkers`, and LEDBAT-paced "
                "Macrophages regenerate missing or rotted shards atomically.",
            ),
            h2("Inside s3-fly-immune: Cryptographic Trust Decay and Byzantine Quarantine"),
            p(
                "Open `crates/s3-fly-immune/src/lib.rs` and you will find `ImmuneSystem`—a "
                "lock-free, contention-minimal security nucleus built on `DashMap` for concurrent "
                "per-node trust (`node_trust`), strike counters (`node_strikes`), per-client rate "
                "buckets (`rate_buckets`), and per-bucket delete windows (`delete_windows`), paired "
                "with `parking_lot::RwLock` for the `quarantined` peer set and a bounded 50-entry "
                "ring buffer of structured `ImmuneAlert` telemetry events."
            ),
            p(
                "Crucially, `PeerHandle::get_shard_raw` (`crates/s3-fly-swarm/src/peer.rs`) "
                "deliberately returns raw shard bytes from remote peers *without* hiding bit-rot "
                "behind a silent retry. The caller (`decode_single_stripe` during reads, or "
                "`heal_swarm` during Macrophage scrubs) computes `blake3_hex(&bytes)` and compares "
                "it against the expected digest stored in the signed stripe manifest. Every outcome "
                "feeds directly into `ImmuneSystem`'s asymmetric trust model:"
            ),
            eq(
                "<i>T</i><sub>new</sub> = min(1.00,&thinsp; <i>T</i><sub>old</sub> + 0.02) &nbsp;&nbsp;[valid BLAKE3 shard]<br/>"
                "<i>T</i><sub>new</sub> = max(0.00,&thinsp; <i>T</i><sub>old</sub> &minus; 0.35), &nbsp;&nbsp;<i>strikes</i> &larr; <i>strikes</i> + 1 &nbsp;&nbsp;[corrupt / tampered shard]<br/>"
                "Quarantine triggered iff: &nbsp;&nbsp;<i>T</i><sub>new</sub> &lt; 0.25 &nbsp;&or;&nbsp; <i>strikes</i> &ge; 3",
                "Asymmetric Byzantine trust reinforcement (+0.02) vs. decay (−0.35) and dual-condition "
                "quarantine rule in crates/s3-fly-immune/src/lib.rs.",
            ),
            p(
                "Examine why that **dual-condition** quarantine rule (`new_trust < 0.25 || strikes >= 3`) "
                "is far stronger than a simple trust threshold alone. Starting from a pristine "
                "`trust = 1.00`, three consecutive corrupted shards drop trust along `1.00 → 0.65 → 0.30 → 0.00`, "
                "tripping *both* conditions on strike #3. Now imagine a subtler adversary or an "
                "intermittently failing NVMe drive: it serves one corrupt shard (`trust = 0.65`, "
                "`strikes = 1`), then serves twenty valid shards cleanly so trust climbs right back "
                "to `1.00`, then corrupts a second shard (`trust = 0.65`, `strikes = 2`), recovers "
                "again to `1.00`, and finally corrupts a third shard (`trust = 0.65`, `strikes = 3`). "
                "A naive trust-only threshold would *never* quarantine that intermittently rotten "
                "disk! Because `ImmuneSystem` checks `new_trust < 0.25 || strikes >= 3`, the third "
                "corruption locks the node straight into **`BYZANTINE_QUARANTINE`** regardless of "
                "how many innocent shards it served in between."
            ),
            table(
                "Table 11-1: Byzantine Trust Trajectory From Healthy Peer to Quarantine and Rehabilitation",
                ["Event", "Trust Score", "Strikes", "NodeState", "Alert Kind", "Placement / Read Routing"],
                [
                    ["Initial healthy peer", "1.00", "0", "`Alive`", "—", "Full weight in HRW & reads"],
                    ["Corrupt shard #1", "0.65", "1", "`Alive`", "`BIT_ROT_DETECTED`", "Demoted (−35% HRW & read score)"],
                    ["Corrupt shard #2", "0.30", "2", "`Alive`", "`BIT_ROT_DETECTED`", "Severely demoted; avoided on reads"],
                    ["Corrupt shard #3 (consecutive)", "0.00", "3", "`Quarantined`", "`BYZANTINE_QUARANTINE`", "Excluded (`is_routable() == false`)"],
                    ["Corrupt shard #3 (after 20 valid reads)", "0.65", "3", "`Quarantined`", "`BYZANTINE_QUARANTINE`", "Excluded via `strikes >= 3` guard"],
                    ["Operator calls `rehabilitate_node`", "0.85", "0", "`Alive`", "`NODE_REHABILITATED`", "Restored on probation (`0.85`, not `1.00`)"],
                ],
            ),
            p(
                "The instant `record_corrupted_shard` returns `newly_quarantined = true`, "
                "`HiveOrganism::update_peer_trust` flips `NodeInfo.state = NodeState::Quarantined`. "
                "From that microsecond onward, `NodeInfo::is_routable()` (`state == NodeState::Alive && trust_score >= 0.25`) "
                "returns `false`: the quarantined host receives **zero** new shard placements, is "
                "bypassed by every hedged read race, and is rejected as an in-place heal target "
                "during Macrophage reconstruction. Quarantine is strictly sticky until explicit "
                "recovery (`revive_node` → `immune.rehabilitate_node`), which clears the quarantine "
                "flag, zeros `node_strikes`, and restores trust to **`0.85`** rather than `1.00`—"
                "putting the repaired machine on probation so it must prove itself with eight "
                "consecutive BLAKE3-verified reads before regaining top HRW standing."
            ),
            code(
                "rust",
                "Listing 11-1: Byzantine trust decay, dual-condition quarantine, and rehabilitation in crates/s3-fly-immune/src/lib.rs",
                """
/// Reinforce trust score when a peer serves a BLAKE3-verified shard cleanly.
pub fn record_valid_shard(&self, node_id: &str) -> f64 {
    let mut entry = self.node_trust.entry(node_id.to_string()).or_insert(1.0);
    *entry = (*entry + 0.02).min(1.0);
    *entry
}

/// Penalize a peer that served a bit-rotted or Byzantine-tampered shard.
/// Returns `(new_trust, newly_quarantined)`.
pub fn record_corrupted_shard(&self, node_id: &str, shard_hash: &str) -> (f64, bool) {
    self.bit_rot_neutralized.fetch_add(1, Ordering::Relaxed);
    self.byzantine_strikes_total.fetch_add(1, Ordering::Relaxed);

    let strikes = {
        let mut s = self.node_strikes.entry(node_id.to_string()).or_insert(0);
        *s += 1;
        *s
    };

    let new_trust = {
        let mut t = self.node_trust.entry(node_id.to_string()).or_insert(1.0);
        *t = (*t - 0.35).max(0.0);
        *t
    };

    let newly_quarantined = if new_trust < 0.25 || strikes >= 3 {
        self.quarantined.write().insert(node_id.to_string())
    } else {
        false
    };

    self.push_alert(
        if newly_quarantined { "BYZANTINE_QUARANTINE" } else { "BIT_ROT_DETECTED" },
        format!("{node_id} (shard {}..)", &shard_hash[..8.min(shard_hash.len())]),
        if newly_quarantined {
            format!("Quarantined peer (trust={new_trust:.2}, strikes={strikes}) & initiated RS repair")
        } else {
            format!("Rejected corrupt shard (trust={new_trust:.2}), reconstructing from honest quorum")
        },
    );

    (new_trust, newly_quarantined)
}

/// Release a healed/recovered peer from quarantine and restore healthy baseline trust.
pub fn rehabilitate_node(&self, node_id: &str) {
    self.quarantined.write().remove(node_id);
    self.node_strikes.insert(node_id.to_string(), 0);
    self.node_trust.insert(node_id.to_string(), 0.85);
    self.push_alert(
        "NODE_REHABILITATED",
        node_id.to_string(),
        "Cleared quarantine after verification; trust restored to 0.85",
    );
}
                """,
            ),
            h2("Perimeter T-Cells and the Ransomware Mass-Delete Shield"),
            p(
                "Cryptographic shard verification protects data against hardware decay and corrupt "
                "storage peers, yet two of the nastiest outages in real-world S3 deployments arrive "
                "through the *front door* using completely valid credentials: runaway client loops "
                "(retry storms or misconfigured sync bots) and ransomware mass-deletion attacks."
            ),
            h3("T-Cell Adaptive Per-Client Token-Bucket Rate Limiting"),
            p(
                "Every inbound S3 API request entering `crates/s3-fly-server/src/router.rs` passes "
                "through `check_immune_and_presign` before touching storage or crypto. First, it "
                "extracts a per-client identity key (`x-forwarded-for`, `x-fly-client`, or "
                "`default-client`) and invokes `state.hive.immune.check_rate_limit(&client)`. "
                "`ImmuneSystem` maintains a per-client `TokenBucket` inside a lock-free `DashMap`:"
            ),
            bullets([
                "**Dynamic Ceiling Steered by AI Cortex**: Reads `rate_limit_rps` from an "
                "`AtomicU32` (default `500 req/s`, safely clamped to `[20, 10_000]` whenever "
                "`AiCortex` updates live genome parameters in `evolve_cortex`).",
                "**Smooth Burst Absorption (`1.5 × rps`)**: Sets bucket capacity to "
                "`burst = (rps * 1.5).max(20.0)` (so at `500 req/s`, legitimate parallel uploads "
                "can burst up to `750` immediate requests without spurious rejections), refilling "
                "continuously at `elapsed_secs * rps` tokens per second.",
                "**Clean S3 Backpressure (`HTTP 429 SlowDown`)**: If `tokens < 1.0`, increments "
                "`throttled_requests`, records a `T_CELL_THROTTLE` alert, computes exact backoff "
                "`wait_ms = max(50, ceil((1.0 - tokens) / rps * 1000.0))`, and returns "
                "`S3FlyError::SlowDown`—serialized by the router into standard S3 XML with status "
                "**HTTP `429 Too Many Requests`** and error code `<Code>SlowDown</Code>` so AWS "
                "SDKs automatically apply exponential backoff instead of crashing.",
            ]),
            h3("Neutralizing Ransomware Wipe Storms in Real Time"),
            p(
                "Now consider the nightmare every personal-cloud owner dreads: malware lands on a "
                "family laptop that holds valid S3 credentials (or mounts a synced folder) and "
                "starts executing `DELETE` on every object in `photos` and `tax-records`—hoping to "
                "destroy backups before demanding ransom. If the user forgot to enable S3 Bucket "
                "Versioning when creating that bucket, standard object stores faithfully obey every "
                "`DELETE` and wipe out the catalog in seconds."
            ),
            p(
                "S3-Hive deploys a **Ransomware Mass-Delete Shield** wired across three layers: "
                "`ImmuneSystem::evaluate_delete_burst`, `HiveOrganism::delete_object`, and "
                "`MetadataStore::delete_object`. Every `DELETE` stamps `Instant::now()` into a "
                "per-`(bucket, client_key)` `VecDeque<Instant>` sliding window of `Duration::from_secs(10)`, "
                "evicting expired entries from the front. The instant the 10-second delete count "
                "reaches `ransomware_delete_threshold` (default **`12` deletes in 10 seconds**, "
                "configurable down to `3`), `evaluate_delete_burst` returns `true`, logs a "
                "`RANSOMWARE_SHIELD` immune alert, and passes `force_ransomware_protection = true` "
                "down into `MetadataStore::delete_object`."
            ),
            p(
                "What happens inside `MetadataStore::delete_object` (`crates/s3-fly-storage/src/metadata.rs`) "
                "is surgical. Provided `bucket_cfg.ransomware_shield` is enabled (it defaults to "
                "`true` on every new bucket), the store **flips `bucket_cfg.versioning = VersioningState::Enabled` "
                "in real time**, persists that bucket mutation crash-safely to disk, and diverts "
                "the destructive `DELETE` straight into the versioned branch: marking prior "
                "versions `is_latest = false` and appending a zero-byte **`is_delete_marker = true`** "
                "version stamped with a fresh UUID and HLC timestamp. To the ransomware script, the "
                "S3 API returns a normal `204 No Content`—yet **not a single Reed-Solomon shard is "
                "removed**. After evicting the compromised machine, the owner simply deletes the "
                "soft `DeleteMarker` versions and every file snaps back instantaneously."
            ),
            code(
                "rust",
                "Listing 11-2: Sliding-window Ransomware Mass-Delete Shield (s3-fly-immune/src/lib.rs) and real-time versioning flip (s3-fly-storage/src/metadata.rs)",
                """
// --- crates/s3-fly-immune/src/lib.rs ---
pub fn evaluate_delete_burst(&self, bucket: &str, client_key: &str) -> bool {
    let key = format!("{bucket}::{client_key}");
    let now = Instant::now();
    let window = Duration::from_secs(10);
    let threshold = self.ransomware_delete_threshold.load(Ordering::Relaxed) as usize;

    let mut entry = self
        .delete_windows
        .entry(key)
        .or_insert_with(|| DeleteWindow { timestamps: VecDeque::new() });

    while let Some(front) = entry.timestamps.front() {
        if now.duration_since(*front) > window {
            entry.timestamps.pop_front();
        } else {
            break;
        }
    }
    entry.timestamps.push_back(now);

    if entry.timestamps.len() >= threshold {
        self.ransomware_shields_triggered.fetch_add(1, Ordering::Relaxed);
        self.push_alert(
            "RANSOMWARE_SHIELD",
            format!("bucket={bucket} client={client_key}"),
            format!(
                "Mass-delete anomaly ({} deletes/10s) -> forced versioning + soft DeleteMarker preservation",
                entry.timestamps.len()
            ),
        );
        true
    } else {
        false
    }
}

// --- crates/s3-fly-storage/src/metadata.rs (inside MetadataStore::delete_object) ---
let mut bucket_mutated = false;
if force_ransomware_protection && bucket_cfg.ransomware_shield {
    bucket_cfg.versioning = VersioningState::Enabled;
    bucket_mutated = true;
}
// Persist bucket_cfg, then enter the VersioningState::Enabled branch:
// appends a recoverable ObjectMetadata { is_delete_marker: true, is_latest: true, ... }
                """,
            ),
            warning(
                "Honest Threat Modeling: The First 11 Deletes and Explicit Version Purges",
                "Good security engineering never oversells a heuristic. Notice two sharp edge cases "
                "in Listing 11-2: first, if a bucket began with `VersioningState::Disabled`, the "
                "first `threshold − 1` (`11`) deletes before the 10-second burst detector triggers "
                "still drop their metadata references (though S3-Hive's orphan GC honors a `120 s` "
                "grace window before unlinking `.shard` bytes on disk). Second, an attacker holding "
                "full admin credentials who enumerates `ListObjectVersions` and sends explicit "
                "`DELETE ?versionId=<vid>` requests enters the explicit-version-removal branch. "
                "Treat the Ransomware Shield as an automatic seatbelt for unversioned buckets and "
                "naive wipe scripts—never as a substitute for enabling `VersioningState::Enabled` "
                "upfront on irreplaceable vaults, requiring SigV4 authentication (`--require-s3-auth`), "
                "and issuing least-privilege Pollinator Passes to guests.",
            ),
            h2("Macrophage Self-Healing: Scanning, Reconstructing, and Atomic Overwrites"),
            p(
                "Detecting corruption on the read path saves the *current* user request—because "
                "hedged reads bypass the bad shard and reconstruct from the `k` honest peers—but "
                "if you stop there, the stripe remains silently degraded from `m = 4` parity down "
                "to `m = 3`. And what about cold archival files that nobody reads for eighteen "
                "months? Without proactive background scrubbing, silent bit-rot can quietly "
                "accumulate across multiple drives until an innocent read two years later finds "
                "fewer than `k` intact shards."
            ),
            fig(
                "../diagrams/06-immune-and-healing.svg",
                "Figure 11-1: End-to-end silent bit-rot detection, Byzantine peer quarantine, LEDBAT-paced Macrophage healing, and Ransomware Delete Shield.",
                "wide",
            ),
            p(
                "Enter `HiveOrganism::heal_swarm` (`crates/s3-fly-swarm/src/organism.rs`), S3-Hive's "
                "**Macrophage self-healing engine**. It runs in two complementary modes: (1) "
                "**reactive emergency dispatch**, spawned asynchronously the instant `get_object_for_viewer` "
                "or `get_object_range_for_viewer` observes `detected_corruption == true`; and "
                "(2) **continuous autonomous patrolling**, invoked in background loop #2 every "
                "`cortex.genome().scrub_interval_secs` seconds (default `15 s`, dynamically "
                "accelerated down to `5 s` by the AI Cortex whenever degraded shards or bit-rot "
                "events appear!)."
            ),
            p(
                "In a single unified sweep across every live object and every 4 MiB stripe, "
                "`heal_swarm` catches and repairs **three distinct stripe pathologies**:"
            ),
            bullets([
                "**Pathology 1 — Missing, Dead, or Quarantined Holders (`!found_valid`)**: Any "
                "shard whose assigned peers are offline, `Dead`, `Quarantined`, or missing the "
                "`.shard` file is queued in `needs_heal`.",
                "**Pathology 2 — Silent On-Disk Bit-Rot (`blake3_hex(&bytes) != expected_hash`)**: "
                "The Macrophage fetches raw shard bytes via `get_shard_raw`, detects the digest "
                "mismatch, increments `report.bit_rot_found`, calls `immune.record_corrupted_shard` "
                "(updating trust and potentially quarantining the peer), and queues the shard index "
                "for Reed-Solomon regeneration.",
                "**Pathology 3 — Accidental Host Co-Location (`!claimed_hosts.insert(host_id)`)**: "
                "If an earlier write occurred while several hosts were temporarily offline and "
                "placed two shards of the same stripe onto the same physical machine, Macrophages "
                "detect the duplicate `host_id` as soon as `alive_nodes.len() > claimed_hosts.len()` "
                "and proactively migrate the duplicate shard onto a distinct healthy host!",
            ]),
            p(
                "Whenever `needs_heal` is non-empty, `heal_swarm` hands the collected healthy "
                "slots to `erasure::heal_shards(obj.erasure_profile, slots, &expected_hashes)` "
                "(`crates/s3-fly-core/src/erasure.rs`). Inside `heal_shards`, any corrupt slot is "
                "explicitly nulled out, quorum (`healthy >= k`) is verified, Reed-Solomon matrix "
                "inversion (`rs.reconstruct(&mut shards)`) regenerates every missing and rotted "
                "shard identically, and—critically—every regenerated shard is **re-hashed with "
                "BLAKE3 against `expected_hashes[idx]`** before returning! Only mathematically "
                "bit-identical shards are allowed to leave the reconstructor."
            ),
            p(
                "Next comes target host selection and crash-safe persistence. If a shard suffered "
                "bit-rot on a peer that is *still* storage-eligible and *not* quarantined (e.g., "
                "its first isolated bit-flip), Macrophages heal it in place; if the peer is "
                "quarantined, dead, or co-located, Macrophages pick an alive `storage_eligible` "
                "host not present in `used_in_stripe`. The write travels over `PUT /_peer/shard/{hash}?heal=1` "
                "(or `P2pRequest::PutShard { heal: true, ... }` on iroh QUIC) into "
                "`DiskShardStore::overwrite_healed_shard` (`crates/s3-fly-storage/src/shard_store.rs`), "
                "which enforces a strict **`tmp/<uuid>.heal` → `write_all` → `file.sync_all()` (`fsync`) "
                "→ `fs::rename`** sequence. Even a power failure mid-overwrite can never produce a "
                "half-written or zero-byte shard on disk."
            ),
            code(
                "rust",
                "Listing 11-3: Macrophage stripe scanner, co-location detector (organism.rs), and atomic .heal -> fsync -> rename commit (shard_store.rs)",
                """
// --- crates/s3-fly-swarm/src/organism.rs (inside heal_swarm) ---
for shard in &shard_list {
    report.shards_checked += 1;
    let (mut found_valid, mut valid_host, mut bit_rot_host) = (false, None, None);

    for nid in &shard.assigned_nodes {
        let Some(peer) = self.peers.get(nid).map(|p| p.value().clone()) else { continue; };
        if peer.info.state != NodeState::Alive || self.immune.is_quarantined(nid) {
            continue;
        }
        if let Ok((Some(bytes), rtt)) = peer.get_shard_raw(&shard.blake3_hash).await {
            if blake3_hex(&bytes) == shard.blake3_hash {
                self.update_peer_rtt(nid, rtt, true);
                slots[shard.index] = Some(bytes);
                found_valid = true;
                valid_host = Some(nid.clone());
                break;
            } else {
                report.bit_rot_found += 1;
                bit_rot_host = Some(nid.clone());
                let (new_trust, quarantined) =
                    self.immune.record_corrupted_shard(nid, &shard.blake3_hash);
                self.update_peer_trust(nid, new_trust, quarantined);
            }
        }
    }

    if !found_valid {
        needs_heal.push((shard.index, bit_rot_host));
    } else if let Some(host_id) = valid_host {
        // Detect accidental host co-location and spread shards apart once peers recover!
        if !claimed_hosts.insert(host_id) && alive_nodes.len() > claimed_hosts.len() {
            needs_heal.push((shard.index, None));
        }
    }
}

// Reconstruct via Galois-field RS(k, m), verify every BLAKE3 digest, overwrite atomically,
// update metadata, and pace I/O via LEDBAT:
if let Ok((reconstructed, _)) = erasure::heal_shards(obj.erasure_profile, slots, &expected_hashes) {
    // ... select non-quarantined, non-colocated target_peer ...
    if peer.overwrite_healed_shard(shard_hash, bytes).await.is_ok() {
        // ... commit update_stripe_shards / update_object_shards ...
        report.shards_healed += 1;
        self.total_heals.fetch_add(1, Ordering::Relaxed);
        self.pace_repair_bytes(bytes.len()).await;
    }
}

// --- crates/s3-fly-storage/src/shard_store.rs ---
pub fn overwrite_healed_shard(&self, expected_hash: &str, data: &[u8]) -> Result<()> {
    let actual = blake3_hex(data);
    if actual != expected_hash {
        return Err(S3FlyError::DataCorrupted("refusing to heal with invalid shard bytes".into()));
    }
    let target = self.shard_path(expected_hash)?;
    if let Some(parent) = target.parent() {
        fs::create_dir_all(parent)?;
    }
    let tmp_path = self.root.join("tmp").join(format!("{}.heal", Uuid::new_v4()));
    {
        let mut file = File::create(&tmp_path)?;
        file.write_all(data)?;
        file.sync_all()?; // Flush payload to non-volatile media before atomic rename!
    }
    fs::rename(&tmp_path, &target)?;
    Ok(())
}
                """,
            ),
            h2("LEDBAT Background Repair Pacing: Healing Without Causing a Fever"),
            p(
                "Every veteran storage operator has lived through the **rebuild storm**: a single "
                "4 TB drive dies during business hours, the storage engine launches full-line-rate "
                "re-replication across every surviving drive, NVMe queue depths and Wi-Fi links "
                "saturate at 100%, foreground read latency explodes from `3 ms` to `800 ms`, "
                "health-check heartbeats time out, and a second healthy node gets falsely evicted—"
                "turning a routine single-disk failure into a cascading cluster outage. In biology, "
                "that is a *cytokine storm*: an immune response so violent it kills the host."
            ),
            p(
                "Inspired by **LEDBAT** (RFC 6817, *Low Extra Delay Background Transport*—the same "
                "scavenger congestion philosophy used by BitTorrent uTP and macOS background software "
                "updates so bulk transfers yield immediately to interactive traffic), S3-Hive bounds "
                "all background Macrophage healing and Youth Migration traffic with a configurable "
                "bandwidth budget (`--repair-budget-mbps`, environment variable "
                "`S3_HIVE_REPAIR_BUDGET_MBPS`, defaulting to **`16 MiB/s`** = `16 * 1024 * 1024` "
                "bytes/sec inside `HiveOrganism::boot`, or `0` for unthrottled lab benchmarks)."
            ),
            p(
                "After every single healed shard in `heal_swarm` and every migrated shard in "
                "`migrate_from_aging_devices`, S3-Hive calls `self.pace_repair_bytes(bytes.len()).await`:"
            ),
            code(
                "rust",
                "Listing 11-4: Background repair bandwidth pacer in crates/s3-fly-swarm/src/organism.rs",
                """
/// Configure LEDBAT-style background repair bandwidth budget (bytes/sec; `0` = unthrottled).
pub fn set_repair_budget_bps(&self, bytes_per_sec: u64) {
    self.repair_budget_bytes_per_sec
        .store(bytes_per_sec, Ordering::Relaxed);
}

async fn pace_repair_bytes(&self, bytes_len: usize) {
    let budget = self.repair_budget_bytes_per_sec.load(Ordering::Relaxed);
    if budget > 0 && bytes_len > 0 {
        let secs = bytes_len as f64 / budget as f64;
        if secs >= 0.001 {
            tokio::time::sleep(Duration::from_secs_f64(secs.min(0.25))).await;
        }
    }
}
                """,
            ),
            p(
                "Run the concrete throughput arithmetic on Listing 11-4. For a standard `4 MiB` "
                "stripe under `RS(6, 4)`, each shard weighs roughly `683 KiB` (`4,194,304 / 6` plus "
                "16-byte AES-GCM tag and RS alignment). At the default `16 MiB/s` budget, "
                "`pace_repair_bytes` yields the async task for `683 KiB / 16,384 KiB/s ≈ 41.7 ms` "
                "between shards—capping sustained repair at ~`24 shards/sec` (`16 MiB/s`, roughly "
                "13% of a gigabit LAN link or 20% of a real-world Wi-Fi 6 link) while tiny metadata "
                "shards under `16 KiB` (`secs < 0.001`) skip the sleep timer completely. Even a "
                "full `100 GiB` drive rebuild finishes cleanly in ~`1.7 hours` (well within the "
                "MTTR envelope for 11+ nines durability) without pushing foreground p99 latency "
                "out of single-digit milliseconds. And if foreground p99 *does* climb under heavy "
                "user load, the second feedback loop—the **Neuro-Endocrine AI Cortex** we examine "
                "next in Chapter 12—detects the latency dip in composite fitness and automatically "
                "rolls back overly aggressive `scrub_interval_secs` cadences."
            ),
            clever(
                "Chaos Engineering Built Into the Binary: Proving Bit-Rot Immunity Live",
                "Most storage systems claim bit-rot protection in marketing brochures that nobody "
                "ever tests until disaster strikes. S3-Hive ships a built-in chaos tool directly "
                "inside `DiskShardStore::inject_bit_rot` and `HiveOrganism::inject_bit_rot`: it "
                "locates a real live `.shard` file on an alive peer, flips byte `0` with `^= 0xFF` "
                "and the midpoint byte with `^= 0xA5`, and writes the corrupted bytes back to disk. "
                "Operators (and the integration test `ten_host_hive_survives_three_dead_nodes_and_bit_rot_then_self_heals`) "
                "can trigger bit-rot on demand, watch the next `GET` serve 100% bit-exact data "
                "without error while emitting `BitRotDetected`, and watch Macrophages regenerate "
                "the exact original shard bytes seconds later.",
            ),
        ],
    }


def _chapter_12() -> dict:
    return {
        "part": 3,
        "part_title": "Biological Intelligence, Hardware Empathy & Self-Healing",
        "part_subtitle": (
            "Eliminating tail latency with speculative hedging, sensing real hardware wear, "
            "neutralizing bit-rot and ransomware, and tuning DNA with online bandits."
        ),
        "number": 12,
        "title": "The Self-Tuning Nervous System: UCB1 Bandits & Evolutionary DNA",
        "epigraph": (
            "A complex system that works is invariably found to have evolved from "
            "a simple system that worked.",
            "John Gall, Systemantics (1975)",
        ),
        "summary": (
            "Hand-tuned storage configuration files rot the moment your cluster grows, hardware "
            "ages, or access patterns shift. This chapter explores S3-Hive's Neuro-Endocrine AI "
            "Cortex (s3-fly-cortex): its mutable OrganismGenome, multi-objective composite "
            "fitness equation, worked contextual UCB1 multi-armed bandit math, automatic SLA "
            "rollback ratchet, and the seven autonomous background loops that keep the organism alive."
        ),
        "blocks": [
            h2("The Tuning-Knob Graveyard: Why Static Configs Rot"),
            p(
                "Every mature distributed storage system eventually accumulates what operations "
                "teams bleakly call the **tuning-knob graveyard**: hundreds of interdependent "
                "flags controlling read hedging fan-out, RAM cache watermarks, hot-object "
                "replication thresholds, background scrubber cadence, per-client rate ceilings, "
                "and erasure-coding `(k, m)` geometry. During launch week, an engineer benchmarks "
                "three freshly wiped laptops on wired Ethernet, picks a tidy YAML file, and ships "
                "it to production."
            ),
            p(
                "Six months later, reality has moved on while the YAML file sat frozen in amber. "
                "The cluster has grown from three laptops to ten mixed devices including an "
                "offsite Cloud Witness; the workload has shifted from small JSON documents to "
                "bursts of 4K video scrubbing; one NAS drive has begun throwing silent bit-rot "
                "errors that demand faster scrubbing; and a family photo album just went viral "
                "across four browsers simultaneously. No single static configuration is optimal "
                "across all of those regimes—a scrub cadence that protects a failing drive wastes "
                "IOPS on a healthy one, and a hedged fan-out that crushes Wi-Fi stragglers wastes "
                "bandwidth when all peers are responding in `1.5 ms`."
            ),
            analogy(
                "The Neuro-Endocrine System: Homeostasis Without Conscious Micromanagement",
                "You never open a configuration file before going for a sprint to manually raise "
                "your heart rate from 62 to 155 beats per minute, dilate your bronchioles, and "
                "suppress digestion. Your autonomic neuro-endocrine system continuously senses "
                "blood oxygen, CO₂, and arterial pressure, nudges hormonal levers, observes the "
                "physiological response seconds later, and immediately pulls back if blood "
                "pressure overshoots a safe bound.\n\n"
                "S3-Hive's **`s3-fly-cortex`** crate implements this exact homeostatic loop in "
                "less than 450 lines of deterministic, zero-external-dependency Rust. Every `12 seconds`, "
                "`AiCortex::evolve_step` observes live cluster vitals, grades the previous tweak "
                "against a multi-objective fitness function, rolls back automatically if fitness "
                "regressed, updates its UCB1 bandit beliefs, and applies the single highest-value "
                "mutation to the organism's live DNA.",
            ),
            h2("The OrganismGenome: S3-Hive's Mutable Operational DNA"),
            p(
                "Rather than exposing fifty tangled knobs, `crates/s3-fly-cortex/src/lib.rs` "
                "distills S3-Hive's runtime behavior into six orthogonal genes inside "
                "`OrganismGenome`. Every single gene maps directly to a live runtime lever inside "
                "`HiveOrganism`—applied instantaneously with zero restarts and zero dropped "
                "connections:"
            ),
            table(
                "Table 12-1: OrganismGenome Hyperparameters, Defaults, Bounds, and Live Subsystems Controlled",
                ["Genome Field", "Default", "Evolution Step & Bounds", "Live Subsystem Controlled"],
                [
                    ["`hedged_read_fanout`", "`2`", "`+1` up to `4` / `-1` down to `1`", "`decode_single_stripe` speculative `FuturesUnordered` fan-out"],
                    ["`hot_cache_mb`", "`64` MiB", "`+32 MiB` up to `256 MiB` (doc `16..=256`)", "Applied live via `self.cache.set_max_bytes(mb * 1024 * 1024)`"],
                    ["`mitosis_access_threshold`", "`5` reads", "`-1` down to `3` reads", "`maybe_trigger_viral_mitosis` hot shard `#0` edge cloning"],
                    ["`scrub_interval_secs`", "`15` s", "`-3 s` down to `5 s` (clamped `5..=60`)", "Background loop #2 Macrophage `heal_swarm` patrol cadence"],
                    ["`rate_limit_rps`", "`500` req/s", "Steered live (`20..=10_000`)", "Applied live via `self.immune.set_rate_limit_rps(rps)`"],
                    ["`recommended_profile`", "`RS(6, 4)`", "Dynamic via `recommend_profile(alive_nodes, ...)`", "Optimal lowest-overhead `(k, m)` meeting ≥11-9s durability & ≥4-9s avail"],
                ],
            ),
            p(
                "At each 12-second heartbeat, `HiveOrganism::evolve_cortex()` snapshots the "
                "entire cluster into an `OrganismMetrics` struct containing ten concrete signals: "
                "`p50_latency_ms`, `p99_latency_ms`, `cache_hit_rate`, `durability_nines`, "
                "`availability_nines`, `alive_nodes`, `total_nodes`, `degraded_shards`, "
                "`bit_rot_events`, and `total_requests`. Notice also the `llm_advisor_configured` "
                "boolean on `CortexStatus` (set when `S3_FLY_AI_ENDPOINT` is exported for optional "
                "external advisory telemetry): S3-Hive's core closed-loop optimizer *never* blocks "
                "on an external LLM API or risks hallucinated config changes. All online control "
                "decisions run locally in pure Rust in under `10 microseconds`."
            ),
            h2("The Multi-Objective Composite Fitness Equation"),
            p(
                "Before an organism can optimize itself, it needs a crisp, scalar definition of "
                "*better*. Optimizing latency alone would encourage disabling erasure coding and "
                "skipping bit-rot scrubs; optimizing durability alone would encourage `RS(2, 8)` "
                "and nonstop disk thrashing. `AiCortex::evaluate_fitness` resolves this tension "
                "with a bounded **five-term composite fitness score `F ∈ [0.0, 1.0]`**:"
            ),
            eq(
                "<i>F</i> = 0.35&thinsp;<i>D</i> + 0.20&thinsp;<i>A</i> + 0.25&thinsp;<i>L</i> + 0.10&thinsp;<i>C</i> + 0.10&thinsp;<i>H</i><br/>"
                "<i>D</i> = min(1.0,&thinsp; clamp(<i>durability_nines</i> / 11.0,&thinsp; 0.0,&thinsp; 1.15))<br/>"
                "<i>A</i> = min(1.0,&thinsp; clamp(<i>availability_nines</i> / 4.0,&thinsp; 0.0,&thinsp; 1.15))<br/>"
                "<i>L</i> = exp(&minus;max(0.0,&thinsp; <i>p99_ms</i>) / 40.0)<br/>"
                "<i>C</i> = clamp(<i>cache_hit_rate</i>,&thinsp; 0.0,&thinsp; 1.0)<br/>"
                "<i>H</i> = clamp(1.0 &minus; min(0.6,&thinsp; 0.08 &middot; <i>degraded_shards</i>) &minus; min(0.08,&thinsp; 0.015 &middot; <i>hedged_read_fanout</i>),&thinsp; 0.0,&thinsp; 1.0)",
                "Exact five-objective composite fitness equation in crates/s3-fly-cortex/src/lib.rs.",
            ),
            p(
                "Every coefficient and functional shape in `evaluate_fitness` embodies a deliberate "
                "systems engineering trade-off:"
            ),
            bullets([
                "**Durability First, Then Saturate (`0.35 · D`)**: Durability receives the single "
                "largest share (`35%`) because losing user data is irreversible, yet saturating "
                "`D` at `1.0` once `durability_nines >= 11.0` prevents the Cortex from chasing "
                "20 nines of unnecessary parity overhead when latency or cache hit rate needs help.",
                "**Four-Nines Availability Floor (`0.20 · A`)**: Saturates cleanly at `4.0 nines` "
                "(99.99% read quorum availability), rewarding multi-device diversity without "
                "over-replicating.",
                "**Exponential Tail-Latency Sensitivity (`0.25 · L`, `τ = 40 ms`)**: Why use "
                "`exp(−p99 / 40.0)` instead of a linear latency penalty? Look at its curvature: "
                "at `p99 = 2.0 ms`, `L = 0.951`; at `6.5 ms`, `L = 0.850`; at `15 ms`, `L = 0.687`; "
                "at `26 ms`, `L = 0.522`; at `40 ms`, `L = 1/e ≈ 0.368`; and at a `200 ms` stall, "
                "`L = 0.0067`! An exponential kernel stays smoothly differentiable everywhere, "
                "remains strictly bounded in `(0, 1]` without arbitrary cutoffs, and creates its "
                "steepest optimization gradient right in the human-perceptible `4–50 ms` zone.",
                "**L1 Cache Efficiency (`0.10 · C`)**: Rewards expanding `hot_cache_mb` and "
                "tightening Viral Mitosis when working sets miss RAM.",
                "**Swarm Health & Speculative Bandwidth Tax (`0.10 · H`)**: Deducts `0.08` per "
                "degraded shard (up to `0.60`), *plus* an explicit `0.015` tax per speculative "
                "hedged fan-out slot (`hedge_cost`, capped at `0.08`). That subtle `-0.015` tax "
                "is essential: when p99 is already an ultra-low `2.5 ms`, trimming `hedged_read_fanout` "
                "from `3 → 2` barely budges `L` while increasing `H` by `+0.015`, earning a genuine "
                "positive fitness reward for conserving cluster bandwidth!",
            ]),
            code(
                "rust",
                "Listing 12-1: Multi-objective composite fitness evaluation in crates/s3-fly-cortex/src/lib.rs",
                """
pub fn evaluate_fitness(metrics: &OrganismMetrics, genome: &OrganismGenome) -> f64 {
    let durability_score = (metrics.durability_nines / 11.0).clamp(0.0, 1.15).min(1.0);
    let avail_score = (metrics.availability_nines / 4.0).clamp(0.0, 1.15).min(1.0);
    let latency_score = (-metrics.p99_latency_ms.max(0.0) / 40.0).exp().clamp(0.0, 1.0);
    let cache_score = metrics.cache_hit_rate.clamp(0.0, 1.0);
    let health_penalty = (metrics.degraded_shards as f64 * 0.08).min(0.6);
    let hedge_cost = (genome.hedged_read_fanout as f64 * 0.015).min(0.08);
    let health_score = (1.0 - health_penalty - hedge_cost).clamp(0.0, 1.0);

    (0.35 * durability_score
        + 0.20 * avail_score
        + 0.25 * latency_score
        + 0.10 * cache_score
        + 0.10 * health_score)
        .clamp(0.0, 1.0)
}
                """,
            ),
            h2("Contextual UCB1 Multi-Armed Bandit: Exploring Safely Online"),
            p(
                "Given a composite fitness score and six candidate mutation operators—the six "
                "variants of `MutationArm` (`IncreaseHedgeFanout`, `DecreaseHedgeFanout`, "
                "`ExpandHotCache`, `TightenMitosis`, `AccelerateScrubbing`, and "
                "`OptimizeErasureProfile`)—how should the Cortex choose which lever to pull next? "
                "A pure rule-based `if/else` heuristic ignores whether a lever actually *worked* "
                "on this specific hardware and network; a pure greedy learner that always pulls "
                "whichever arm happened to look good on generation #1 gets trapped in local optima "
                "forever."
            ),
            p(
                "S3-Hive solves the exploration–exploitation trade-off with a **Contextual UCB1 "
                "(Upper Confidence Bound) Multi-Armed Bandit** (building on Auer, Cesa-Bianchi, "
                "and Fischer's classic 2002 logarithmic-regret bound, augmented with live domain "
                "context). On every evolutionary tick, `AiCortex::evolve_step` scores every arm `a` "
                "as the sum of three interpretable terms:"
            ),
            eq(
                "UCB<sub>ctx</sub>(<i>a</i>) = <i>r&#772;</i><sub><i>a</i></sub> + <i>E</i>(<i>a</i>) + <i>B</i>(<i>a</i>, <i>m</i>, <i>g</i>)<br/>"
                "<i>E</i>(<i>a</i>) = 1.2 &nbsp;(if <i>n</i><sub><i>a</i></sub> = 0), &nbsp;&nbsp;else &nbsp; 0.35 &middot; &radic;( ln(<i>N</i>) / <i>n</i><sub><i>a</i></sub> )<br/>"
                "<i>reward</i> = clamp(0.5 + 4.0 &middot; (<i>F</i><sub>current</sub> &minus; <i>F</i><sub>prev</sub>),&thinsp; 0.0,&thinsp; 1.0)<br/>"
                "<i>r&#772;</i><sub><i>a</i></sub> &larr; <i>r&#772;</i><sub><i>a</i></sub> + (<i>reward</i> &minus; <i>r&#772;</i><sub><i>a</i></sub>) / <i>n</i><sub><i>a</i></sub>",
                "Contextual UCB1 arm selection and online incremental reward update in "
                "crates/s3-fly-cortex/src/lib.rs. Here N = max(1, ∑ n_a) is total pulls across all 6 arms.",
            ),
            p(
                "Look at how cleanly the three terms collaborate. First, `r̄_a` (initialized to a "
                "neutral prior `0.5`) tracks each arm's empirical mean reward via an exact running "
                "average, where `reward = clamp(0.5 + 4.0 * Δ, 0.0, 1.0)` maps zero change to "
                "`0.5`, a massive `+0.125` fitness jump to `1.0`, and a `-0.125` crash to `0.0`. "
                "Second, the UCB1 exploration bonus `E(a)` grants unpulled arms a generous `1.2` "
                "cold-start bonus so every operator gets tested early, then decays smoothly as "
                "`0.35 · √(ln(N) / n_a)` so rarely tried levers remain eligible whenever workload "
                "patterns drift. Third, `contextual_priority(a, m, g)` injects crisp operational "
                "pressure directly from live telemetry—for example, giving `AccelerateScrubbing` "
                "a `+0.95` urgency boost whenever `degraded_shards > 0 || bit_rot_events > 0 || durability_nines < 11.5`, "
                "`OptimizeErasureProfile` `+0.90` whenever `recommend_profile` disagrees with the "
                "current `(k, m)` (else `+0.15`), `IncreaseHedgeFanout` `+0.85` when `p99 > 18.0 ms` "
                "(else `-0.10`), `ExpandHotCache` `+0.75` when `cache_hit_rate < 0.70`, "
                "`TightenMitosis` `+0.55` when `total_requests > 20 && cache_hit_rate < 0.85`, and "
                "`DecreaseHedgeFanout` `+0.45` only when `p99 < 4.0 ms && fanout > 1` (else `-0.25`)."
            ),
            h3("Worked Numerical Walkthrough: Generation 12 to Generation 13"),
            p(
                "Let us trace a real evolutionary tick by hand with exact numbers so there is zero "
                "black-box mystery. Suppose our 10-node cluster reaches Generation 12 (`N = 12` "
                "total prior pulls, `ln(12) = 2.4849`) with `RS(6, 4)` already optimal (`14.8` "
                "nines durability, `6.2` nines availability, `0` degraded shards, `0` bit-rot "
                "events), `hedged_read_fanout = 2`, `hot_cache_mb = 64`, `mitosis_access_threshold = 5`, "
                "`scrub_interval_secs = 15`, `total_requests = 420`, and `cache_hit_rate = 0.62`. "
                "Suddenly a pair of laptops switches onto busy Wi-Fi, spiking `p99_latency_ms` to "
                "`26.0 ms`."
            ),
            p(
                "First, `evaluate_fitness` scores the current state: `D = 1.000`, `A = 1.000`, "
                "`L = exp(−26.0 / 40.0) = 0.5220`, `C = 0.620`, and `H = 1.0 − 0.0 − (2 × 0.015) = 0.970`. "
                "Combining the five terms gives `F_12 = 0.35(1.0) + 0.20(1.0) + 0.25(0.5220) + 0.10(0.620) + 0.10(0.970) = 0.8395`. "
                "Next, the Cortex evaluates `UCB_ctx(a)` across all six arms:"
            ),
            table(
                "Table 12-2: Worked Contextual UCB1 Evaluation Across All Six MutationArm Actions (N = 12, p99 = 26.0 ms, cache = 62%)",
                [
                    "MutationArm",
                    "Pulls n_a",
                    "Mean r̄_a",
                    "Explore 0.35·√(ln 12 / n_a)",
                    "Context Bias B(a, m, g)",
                    "Total UCB Score",
                ],
                [
                    ["`IncreaseHedgeFanout`", "3", "0.68", "+0.3185", "+0.85 (`p99 > 18 ms`)", "**1.8485 (Winner)**"],
                    ["`ExpandHotCache`", "3", "0.64", "+0.3185", "+0.75 (`hit < 0.70`)", "1.7085"],
                    ["`TightenMitosis`", "2", "0.55", "+0.3901", "+0.55 (`hit < 0.85`)", "1.4901"],
                    ["`OptimizeErasureProfile`", "1", "0.58", "+0.5517", "+0.15 (already optimal)", "1.2817"],
                    ["`AccelerateScrubbing`", "1", "0.52", "+0.5517", "+0.00 (no rot/degraded)", "1.0717"],
                    ["`DecreaseHedgeFanout`", "2", "0.41", "+0.3901", "−0.25 (`p99 ≥ 4 ms`)", "0.5501"],
                ],
            ),
            p(
                "`IncreaseHedgeFanout` wins decisively at `1.8485` and mutates `hedged_read_fanout` "
                "from `2 → 3`. Twelve seconds later at Generation 13, the extra speculative shard "
                "crushes the Wi-Fi stragglers: `p99_latency_ms` plunges from `26.0 ms` to `6.5 ms`! "
                "Re-evaluating fitness: `L` surges from `0.5220` to `exp(−6.5 / 40.0) = 0.8500`, "
                "`H` dips fractionally from `0.970` to `0.955` (paying the `-0.015` extra "
                "hedge tax), and net fitness leaps from `0.8395` to **`0.9200`** (`Δ = +0.0805`). "
                "The Cortex computes `reward = 0.5 + 4.0 × 0.0805 = 0.8220`, updates `IncreaseHedgeFanout`'s "
                "mean reward from `0.68` to `0.68 + (0.8220 − 0.68) / 4 = 0.7155`, promotes the new "
                "DNA to `champion_genome` (`best_fitness = 0.9200`), and moves on to address the "
                "next bottleneck (`ExpandHotCache`) in Generation 14!"
            ),
            code(
                "rust",
                "Listing 12-2: Observe -> Evaluate -> Rollback -> Contextual UCB1 Mutate cycle in crates/s3-fly-cortex/src/lib.rs",
                """
pub fn evolve_step(&self, metrics: &OrganismMetrics) -> CortexDecision {
    let mut guard = self.inner.write();
    let current_fitness = Self::evaluate_fitness(metrics, &guard.active_genome);
    let prev_fitness = guard.last_fitness;
    let mut rolled_back = false;

    // 1. Evaluate previous generation's mutation and update bandit reward
    if let Some(prev_arm) = guard.last_arm {
        let delta = current_fitness - prev_fitness;
        let reward = (0.5 + delta * 4.0).clamp(0.0, 1.0);
        if let Some(arm_stat) = guard.arms.iter_mut().find(|a| a.arm == prev_arm) {
            arm_stat.pulls += 1;
            let n = arm_stat.pulls as f64;
            arm_stat.mean_reward += (reward - arm_stat.mean_reward) / n;
        }

        if current_fitness + 0.015 < guard.best_fitness {
            // Fitness regressed — roll back to champion DNA!
            guard.active_genome = guard.champion_genome.clone();
            guard.rollbacks += 1;
            rolled_back = true;
        } else if current_fitness >= guard.best_fitness {
            guard.best_fitness = current_fitness;
            guard.champion_genome = guard.active_genome.clone();
        }
    } else {
        guard.best_fitness = current_fitness;
    }

    // 2. Contextual UCB1 arm selection weighted by live operational pressure
    let total_pulls: u64 = guard.arms.iter().map(|a| a.pulls).sum::<u64>().max(1);
    let mut best_arm = MutationArm::OptimizeErasureProfile;
    let mut best_ucb = f64::NEG_INFINITY;

    for arm_stat in &guard.arms {
        let exploration = if arm_stat.pulls == 0 {
            1.2
        } else {
            0.35 * ((total_pulls as f64).ln() / arm_stat.pulls as f64).sqrt()
        };
        let contextual_bias = Self::contextual_priority(arm_stat.arm, metrics, &guard.active_genome);
        let score = arm_stat.mean_reward + exploration + contextual_bias;
        if score > best_ucb {
            best_ucb = score;
            best_arm = arm_stat.arm;
        }
    }

    // 3. Apply candidate mutation to active genome
    let rationale = Self::apply_mutation(best_arm, metrics, &mut guard.active_genome);
    guard.generation += 1;
    guard.last_arm = Some(best_arm);
    guard.last_fitness = current_fitness;
    // ... record CortexDecision in 48-entry bounded history ring buffer ...
    decision
}
                """,
            ),
            h2("Automatic SLA Rollback Protection: Never Let an Experiment Hurt Production"),
            p(
                "Ask any seasoned Site Reliability Engineer why they distrust \"autonomous AI "
                "self-tuning\" in production storage, and they will give you one immediate answer: "
                "**blast radius**. Exploration means deliberately trying actions whose payoff is "
                "uncertain. If an online optimizer tests an overly aggressive scrub cadence or "
                "trims hedged fan-out right as a noisy neighbor hits the LAN, a naive controller "
                "might leave production degraded for ten minutes while slowly converging back."
            ),
            p(
                "`AiCortex` neutralizes that risk with a hard **Champion-Genome SLA Ratchet** "
                "(inside `AiCortex::evolve_step`, Listing 12-2). Alongside `active_genome`, the Cortex permanently "
                "retains `champion_genome` and `best_fitness`—the highest-performing DNA verified "
                "in live production so far. At the start of every generation, if:"
            ),
            eq(
                "<i>F</i><sub>current</sub> + 0.015 &lt; <i>F</i><sub>best</sub> &nbsp;&rArr;&nbsp; <i>active_genome</i> &larr; <i>champion_genome</i>",
                "Automatic SLA rollback invariant: any mutation causing a fitness drop exceeding the "
                "0.015 measurement-jitter deadband is reverted immediately on the next 12-second tick.",
            ),
            p(
                "Suppose that in Generation 14 an exploratory trim of `hedged_read_fanout` (or a "
                "sudden scrub burst) causes `p99_latency_ms` to jump to `45.0 ms`: `L` drops to "
                "`0.3247`, dragging `F_current` down to `0.7917`—a `-0.1283` drop from "
                "`best_fitness = 0.9200` (nearly nine times deeper than the `0.015` deadband). "
                "Within one tick, `evolve_step` (1) logs a low reward (`0.00`) against the "
                "offending arm so UCB1 learns from the mistake, (2) restores `active_genome = champion_genome.clone()`, "
                "(3) increments `rollbacks`, and (4) emits `OrganismEventKind::CortexRollback` so "
                "operators can audit the exact before/after trace in the Desktop UI and `/_fly/status`."
            ),
            fig(
                "assets/charts/chart_04_cortex_evolution.png",
                "Figure 12-1: UCB1 Cortex composite fitness progression across 25 evolutionary generations with two automatic SLA rollbacks.",
                "wide",
            ),
            p(
                "Figure 12-1 shows this closed-loop ratchet in action across 25 consecutive "
                "12-second generations (`5 minutes` of live autonomous tuning). Composite fitness "
                "climbs steadily from `0.74` at boot to `0.88` by Generation 6. At **Generation 7**, "
                "an exploratory `DecreaseHedgeFanout` collides with a Wi-Fi microburst, dipping "
                "fitness to `0.82` (`Δ = −0.060 < −0.015`); the ratchet fires instantly and snaps "
                "back to the `0.88` champion on Generation 8. Fitness climbs again to `0.935` by "
                "Generation 14, catches a second regression at **Generation 15** (`0.89`, after an "
                "overly aggressive scrub cadence bumps latency), reverts cleanly to `0.935`, and "
                "converges smoothly onto `0.964` by Generation 24."
            ),
            warning(
                "Non-Stationarity and Credit Assignment in Online Storage Bandits",
                "Online bandits in real systems face a subtle attribution problem: what if an "
                "external event (like someone starting a giant Steam download on the same router) "
                "hits right after Generation 12 applied a *good* mutation, causing a temporary "
                "fitness dip and a false-positive rollback? Notice how S3-Hive's design stays "
                "resilient even under noisy credit assignment: (1) the `0.015` hysteresis deadband "
                "absorbs routine `±1–2 ms` jitter; (2) the champion ratchet guarantees safety first "
                "(worst case, a good mutation is temporarily deferred, never a bad one kept); and "
                "(3) because the UCB1 exploration bonus `0.35 · √(ln N / n_a)` grows with `ln N`, "
                "no arm is ever permanently blacklisted by a single unlucky transient—it will be "
                "re-tested cleanly once network conditions settle.",
            ),
            h2("The Seven Heartbeats: How the Living Organism Breathes Without Human Babysitting"),
            p(
                "Zoom back out across all four chapters of Part III. Weighted HRW placement and "
                "hedged quorum reads (Chapter 9), live OS telemetry and Youth Migration (Chapter 10), "
                "Byzantine immunity and LEDBAT-paced Macrophages (Chapter 11), and the UCB1 AI "
                "Cortex (Chapter 12) do not operate as isolated batch scripts waiting for a human "
                "cron job. The moment `s3-fly-node` boots, `HiveOrganism::spawn_background_loops` "
                "(`crates/s3-fly-swarm/src/organism.rs`) starts **seven lightweight asynchronous "
                "Tokio tasks**—the seven autonomic heartbeats that keep the entire storage organism "
                "alive, self-healing, and self-tuning indefinitely:"
            ),
            table(
                "Table 12-3: S3-Hive's Seven Autonomous Background Loops (HiveOrganism::spawn_background_loops)",
                ["#", "Loop Name", "Cadence", "Core Method(s) Invoked", "Failure Mode / Goal Handled"],
                [
                    ["1", "SWIM Gossip & Group PEX/LPD Sync", "Every `2 s`", "`gossip_tick()`, `sync_all_groups()`", "Fast peer liveness (`Alive → Suspect → Dead`), EWMA RTT, Merkle-delta catalog sync"],
                    ["2", "Macrophage Bit-Rot Scrubber & Healer", "Dynamic `5–60 s` (`scrub_interval_secs`)", "`heal_swarm()`", "Silent BLAKE3 bit-rot neutralization, RS regeneration, co-location repair, LEDBAT pacing"],
                    ["3", "AI Cortex UCB1 Evolution", "Every `12 s` (skips `t = 0`)", "`evolve_cortex()`", "Online fitness evaluation, UCB1 mutation, live cache/rate-limit update, SLA rollback"],
                    ["4", "S3 Bucket Lifecycle Reaper", "Every `30 s`", "`metadata.apply_lifecycle_rules(Utc::now())`", "Automated S3 expiration of aged current and non-current object versions"],
                    ["5", "BEP-14 LAN UDP Multicast Listener", "Event-driven (`recv_from`)", "`lpd::bind_lpd_listener()`, `sync_group()`", "Zero-config same-Wi-Fi/LAN auto-discovery of Swarm Group peers"],
                    ["6", "Youth Migration & Orphan Shard GC", "Every `28 s` (GC every 2nd tick = `56 s`)", "`migrate_from_aging_devices()`, `gc_orphan_shards(120)`", "Proactive shard evacuation off aging/worn/full drives + safe 120 s-grace disk reclamation"],
                    ["7", "Folder Sync & OS Telemetry Refresh", "Every `5 s` (telemetry every 6th tick = `30 s`)", "`folder_sync.sync_all_enabled()`, `refresh_local_telemetry()`", "Bidirectional OS folder sync + live `df -k`, power/battery, and kernel uptime probes"],
                ],
            ),
            code(
                "rust",
                "Listing 12-3: Spawning S3-Hive's seven autonomic background loops in crates/s3-fly-swarm/src/organism.rs",
                """
pub fn spawn_background_loops(self: &Arc<Self>) -> Vec<JoinHandle<()>> {
    let mut handles = Vec::new();

    // 1. SWIM Gossip, Heartbeats & BitTorrent Group PEX / LPD Sync loop (2s fast failover!)
    let org1 = Arc::clone(self);
    handles.push(tokio::spawn(async move {
        let mut interval = tokio::time::interval(Duration::from_secs(2));
        loop {
            interval.tick().await;
            org1.gossip_tick().await;
            org1.sync_all_groups().await;
        }
    }));

    // 2. Macrophage Self-Healing & Bit-Rot Scrubber loop (cadence tuned by AI Cortex!)
    let org2 = Arc::clone(self);
    handles.push(tokio::spawn(async move {
        loop {
            let secs = org2.cortex.genome().scrub_interval_secs.clamp(5, 60);
            tokio::time::sleep(Duration::from_secs(secs)).await;
            let _ = org2.heal_swarm().await;
        }
    }));

    // 3. AI Cortex Evolutionary Optimization loop (12s cadence, skips t=0)
    let org3 = Arc::clone(self);
    handles.push(tokio::spawn(async move {
        let mut interval = tokio::time::interval(Duration::from_secs(12));
        interval.tick().await;
        loop {
            interval.tick().await;
            org3.evolve_cortex();
        }
    }));

    // 4. S3 Bucket Lifecycle Reaper (30s)
    // 5. BEP-14 LAN UDP Multicast Auto-Discovery Listener (event-driven recv_from)

    // 6. Autonomous Youth Migration (28s) + Safe Orphan Shard GC (56s, 120s grace window)
    let org6 = Arc::clone(self);
    handles.push(tokio::spawn(async move {
        let mut interval = tokio::time::interval(Duration::from_secs(28));
        interval.tick().await;
        let mut tick = 0u64;
        loop {
            interval.tick().await;
            let _ = org6.migrate_from_aging_devices().await;
            tick += 1;
            if tick % 2 == 0 {
                let _ = org6.gc_orphan_shards(120);
            }
        }
    }));

    // 7. Bidirectional Local OS Folder Sync (5s) + Live Hardware Telemetry Refresh (30s)
    let org7 = Arc::clone(self);
    handles.push(tokio::spawn(async move {
        let mut interval = tokio::time::interval(Duration::from_secs(5));
        let mut tick = 0u64;
        loop {
            interval.tick().await;
            let _ = org7.folder_sync.sync_all_enabled(&org7).await;
            tick += 1;
            if tick % 6 == 0 {
                org7.refresh_local_telemetry();
            }
        }
    }));

    handles
}
                """,
            ),
            p(
                "Pause and appreciate the closed feedback architecture woven across those seven "
                "loops. Loop #7 detects that a 4.2-year-old MacBook's disk just crossed `91%` "
                "full (or its SMART wear hit `78%`) → `health_weight()` drops → weighted HRW "
                "immediately diverts new writes onto the M4 Mac Studio and NAS → Loop #6 "
                "proactively migrates existing shards off the aging laptop under LEDBAT pacing → "
                "Loop #1 updates peer EWMA RTT and pheromone scores every 2 seconds so hedged "
                "reads sail past any sleeping machine in `3.4 ms` → Loop #2 catches and "
                "regenerates any silent bit-rot before a second failure can compound it → and "
                "Loop #3 continuously tunes fan-out, cache memory, mitosis threshold, scrub "
                "cadence, and erasure geometry while guarding every experiment with an automatic "
                "SLA rollback ratchet."
            ),
            note(
                "Looking Ahead to Part IV: Crossing NATs, Syncing Folders, and Operating in the Wild",
                "With the organism's placement brain, hardware empathy, immune defenses, and "
                "self-tuning cortex fully mapped, one practical question remains: how do real "
                "devices scattered across apartments, coffee-shop Wi-Fi networks, and restrictive "
                "home routers discover each other, punch through NATs, sync everyday local folders "
                "without losing edits, and expose a native desktop & S3-compatible experience? "
                "Part IV leaves the single-LAN laboratory behind and takes S3-Hive across the "
                "open internet.",
            ),
        ],
    }


def get_chapters() -> list[dict]:
    return [
        _chapter_9(),
        _chapter_10(),
        _chapter_11(),
        _chapter_12(),
    ]
