"""
Part III: Biological Intelligence, Hardware Empathy & Self-Healing
Chapters 9 to 12 of "Designing Bio-Distributed Object Storage: Inside S3-Hive".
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
            "but reading k shards in parallel puts every request at the mercy of whichever "
            "peer happens to be slowest right now. In this chapter, we'll look at how S3-Hive "
            "combines device-aware Weighted Rendezvous (HRW) placement, ant-colony pheromone "
            "routing, speculative hedged quorum reads, and Viral Mitosis edge cloning to slash "
            "p99 tail latency by more than an order of magnitude without any central boss."
        ),
        "blocks": [
            h2("The Waggle Dance and the Slowest-Friend Problem"),
            p(
                "When your app reads a file off a single local SSD, speed is mostly a hardware "
                "question: how fast the NVMe drive can pull bytes from flash and whether the file "
                "is already sitting in RAM. Everything changes the moment you chop an encrypted "
                "4 MiB stripe into ten shards with `RS(6, 4)` erasure coding and spread them "
                "across ten machines."
            ),
            p(
                "Now speed stops being about the *average* machine and becomes a game of waiting "
                "for stragglers. To rebuild your file, the gateway doesn't care how fast the "
                "fastest peer is. If you only ask `k = 6` peers for their shards, you can't "
                "finish until the **sixth** and slowest one answers. In statistics terms, your "
                "read time is ruled by the **maximum** of six independent random delays."
            ),
            p(
                "In their classic 2013 paper *The Tail at Scale*, Jeff Dean and Luiz André "
                "Barroso explained why large distributed systems live and die by those rare "
                "99th-percentile stalls (p99) rather than typical median speed. Even inside a "
                "spotless Google datacenter, random pauses happen all the time: background "
                "garbage collection, power-saving CPU dips, brief network bursts, and busy disk "
                "queues."
            ),
            p(
                "In a personal or hybrid S3-Hive cluster, those speed gaps are way bigger. You "
                "might have an always-on Mac Studio on gigabit Ethernet, a 4-bay Linux NAS in a "
                "closet, a couple of laptops drifting in and out of clamshell sleep, and an "
                "offsite Cloud Witness across the internet. The Mac Studio answers in `1.8 ms`, "
                "while a lid-closed MacBook waking from DarkWake or renegotiating a 5 GHz Wi-Fi "
                "frame can freeze for `420 ms`."
            ),
            eq(
                "<i>P</i>(at least one straggler in <i>k</i> unhedged peers) = 1 &minus; (1 &minus; <i>p</i><sub>slow</sub>)<sup><i>k</i></sup>",
                "Tail amplification under naive k-of-k fan-out: even a modest per-peer spike rate "
                "p_slow = 0.14 produces 1 − 0.86^6 = 59.5% slow reads across k = 6 shards.",
            ),
            p(
                "Try plugging everyday home-network numbers into that formula and you'll see why "
                "naive reads feel sluggish. Imagine a clean wired LAN where each peer only hits a "
                "brief 150 ms hiccup 1% of the time (`p_slow = 0.01`). Ask `k = 6` peers with no "
                "backups, and almost `5.9%` of your reads get stuck waiting on a hiccup. That "
                "means both your **p95** and **p99** latencies have completely fallen into "
                "straggler territory."
            ),
            p(
                "Now throw in just two Wi-Fi laptops or waking drives that stall 14% of the time "
                "(`p_slow = 0.14`, the exact setup modeled in S3-Hive's benchmark suite). Any "
                "unhedged 6-shard read that touches even one of them has a huge chance of stalling "
                "for hundreds of milliseconds. Your median read still looks calm at `7.5 ms`, yet "
                "your p99 spikes all the way toward `400 ms`."
            ),
            analogy(
                "Foraging by Waggle Dance: Decentralized Quality Routing",
                "A honeybee colony of 50,000 foragers runs into this exact routing problem every "
                "morning without a central traffic controller. When a scout finds a rich patch of "
                "clover two hundred meters east, she comes home and performs a figure-eight "
                "waggle dance on the vertical comb. The angle relative to gravity gives direction, "
                "the length of the waggle run tells distance (latency), and the energy of the "
                "dance signals nectar quality (reliability and throughput).\n\n"
                "Best of all, the colony never bets everything on a single patch, and it doesn't "
                "keep flying back to flowers that have already wilted. Good routes attract more "
                "bees quickly, while slow or dried-up routes fade out fast. S3-Hive builds this "
                "same two-speed feedback loop: **Weighted Rendezvous (HRW) placement** chooses "
                "where shards live over days and years, while **ant-colony pheromone trails** and "
                "**hedged quorum races** pick which peers to trust over the next three milliseconds.",
            ),
            h2("Weighted Rendezvous (HRW) Placement: Steering Shards Without Re-Sharding Storms"),
            h3("Plain-English Intuition: Dividing Up Chores Without a Master Spreadsheet"),
            p(
                "Before we touch a single logarithm, picture ten roommates splitting up a thousand "
                "household chores without keeping a central clipboard. Everyone needs a simple "
                "rule so that if someone shouts \"Who handles chore #42?\", all ten roommates "
                "point to the exact same person immediately."
            ),
            p(
                "The obvious shortcut is numbering the roommates 0 through 9 and using the "
                "remainder (`chore_number % 10`). That works great until an eleventh roommate "
                "moves in. Suddenly `chore_number % 11` gives a different answer for almost every "
                "single chore, so nearly the whole apartment has to swap jobs overnight."
            ),
            p(
                "Now add one more real-world wrinkle: your roommates aren't equally available. "
                "One roommate is a rock-solid night owl with tons of free time (your brand-new "
                "Mac Studio), while another is buried in finals week (an aging 2018 PC). You want "
                "the sturdy roommate to take way more chores, you want everyone to agree on who "
                "owns each chore without holding a meeting, and you want adding a new roommate to "
                "move only a tiny fraction of chores."
            ),
            p(
                "Here's the clever trick S3-Hive uses. For every chore, each roommate starts a "
                "deterministic secret countdown timer generated from the chore's name plus their "
                "own name. Roommates with higher weight get faster clocks. Whoever's timer hits "
                "zero first wins the chore! If a roommate moves out, their timer disappears, and "
                "only the chores they actually held fall to whoever finished second. Nobody else's "
                "chores budge an inch."
            ),
            h3("From Modulo Storms to Weighted Exponential HRW"),
            p(
                "In storage terms, that remainder trick is modulo hashing: `node_index = "
                "hash(object_key) % N`. It's fast and stateless, yet brutal in a living cluster. "
                "The instant a tenth laptop joins a nine-node hive (`N: 9 → 10`), `hash(key) % 9 "
                "≠ hash(key) % 10` for roughly `(N − 1) / N = 90%` of all keys. Plugging in one "
                "fresh machine kicks off a giant re-sharding storm that floods every disk and "
                "Wi-Fi router in the building."
            ),
            p(
                "Classic Consistent Hashing (Karger et al., 1997) cured the storm by putting keys "
                "and nodes on a shared hash ring, keeping movement down to `1/N`. On a mixed "
                "personal cluster, though, hash rings come with annoying housekeeping. You have "
                "to juggle hundreds of virtual nodes (*vnodes*) per machine to stay balanced, "
                "rebuild ring tokens whenever free disk space or hardware wear changes, and deal "
                "with subtle hot spots whenever you walk clockwise around the ring to skip nodes "
                "in the same failure zone."
            ),
            p(
                "That's why S3-Hive uses **Device-Aware Weighted Highest Random Weight (HRW)**, "
                "also called Weighted Rendezvous Hashing, in `crates/s3-fly-core/src/placement.rs`. "
                "There's no ring to maintain at all. Every candidate host computes a deterministic "
                "score for `(object_key, node.id)` with BLAKE3, weighted by its immune trust, free "
                "disk ratio, pheromone quality, and hardware health:"
            ),
            eq(
                "<i>u</i><sub><i>i</i></sub> = (uint64<sub>LE</sub>(BLAKE3(<i>k</i> || \"::\" || <i>id</i><sub><i>i</i></sub>)[0..8]) + 1) / (2<sup>64</sup>) &isin; (0, 1]<br/>"
                "<i>w</i><sub><i>i</i></sub> = clamp(&thinsp;<i>T</i><sub><i>i</i></sub> &middot; (0.3 + 0.7 &middot; <i>f</i><sub><i>i</i></sub>) &middot; (0.5 + 0.5 &middot; <i>P</i><sub><i>i</i></sub>) &middot; <i>H</i><sub><i>i</i></sub><sup>1.45</sup>,&thinsp; 0.01,&thinsp; 2.0&thinsp;)<br/>"
                "<i>S</i>(<i>k</i>, <i>i</i>) = &minus;<i>w</i><sub><i>i</i></sub> / ln(<i>u</i><sub><i>i</i></sub>)",
                "Weighted HRW score in s3-fly-core/src/placement.rs. Here T_i is immune trust, "
                "f_i is free_ratio(), P_i is pheromone_score, and H_i is DeviceProfile::health_weight().",
            ),
            p(
                "Why write `−w_i / ln(u_i)` instead of just multiplying `w_i * u_i`? Don't let "
                "the logarithm scare you; this is literally the roommate countdown timer written "
                "in math, powered by the **competing-exponentials theorem**. Because `u_i` is a "
                "uniform number on `(0, 1]`, taking `E_i = −ln(u_i)` turns it into a standard "
                "exponential timer `Exp(1)`."
            ),
            p(
                "Dividing that timer by the node's weight `w_i` speeds up the clock to `X_i = "
                "E_i / w_i ~ Exp(rate = w_i)`. Picking the highest score `S_i = w_i / E_i = 1 / X_i` "
                "is the exact same thing as picking the timer `X_i` that rings *first*. And a "
                "lovely property of exponential clocks guarantees that each node's win rate is "
                "**exactly** proportional to its weight:"
            ),
            eq(
                "<i>P</i>(&thinsp;<i>S</i>(<i>k</i>, <i>i</i>) = max<sub><i>j</i></sub> <i>S</i>(<i>k</i>, <i>j</i>)&thinsp;) = <i>w</i><sub><i>i</i></sub> / &sum;<sub><i>j</i>=1..<i>N</i></sub> <i>w</i><sub><i>j</i></sub>",
                "Exact proportional placement theorem: unlike naive w_i * u_i (which severely "
                "distorts selection shares), weighted exponential HRW delivers exact weight ratios "
                "while preserving strict 1/N minimal movement on membership changes.",
            ),
            p(
                "Compare that with the tempting shortcut `w_i * u_i`. If Node A has weight `1.0` "
                "and Node B has weight `0.1`, Node B can *never* win whenever Node A rolls above "
                "`0.1`, leaving Node B with only `5%` of keys instead of the fair `0.1 / 1.1 = "
                "9.1%`. Across ten nodes, lighter hosts get starved down near zero."
            ),
            p(
                "With `−w_i / ln(u_i)`, the weights behave cleanly and predictably. Removing any "
                "machine never changes the relative order of the remaining `N − 1` hosts (so key "
                "movement stays at the strict `1/N` minimum). Raising `health_weight()` to the "
                "`1.45` exponent intentionally tilts new writes toward your freshest silicon without "
                "starving healthy secondary machines."
            ),
            p(
                "You can see those exact numbers in the unit test "
                "`device_aware_hrw_favors_newer_mac_over_aging_node` inside `placement.rs`. Pit a "
                "fresh `Mac Studio M4` (`0.3 yr`, `MacDesktop`, `base_weight = 1.00`, `uptime = "
                "0.99`, `health_weight = 0.9900`) against an aging `Old PC 2018` (`7.2 yr`, "
                "`WindowsDesktop`, `base_weight = 0.80`, `age_factor = 0.22`, `uptime = 0.88`, "
                "`health_weight = 0.1549`). Raising both to the `1.45` power produces "
                "`device_weight = 0.9855` versus `0.0669`."
            ),
            p(
                "Plug in default `trust = 1.0`, `free_ratio = 1.0`, and `pheromone = 0.95`, and "
                "you get composite HRW weights `W_mac = 0.9609` and `W_old = 0.0652`. The Mac "
                "Studio wins `0.9609 / (0.9609 + 0.0652) = 93.64%` of top-1 placements (about 375 "
                "out of 400 objects). Even against a mid-life 4.5-year Windows desktop "
                "(`health_weight = 0.461`, `device_weight = 0.325`), the fresh Mac Studio still "
                "claims `75.2%` of primary placements, quietly steering more than three-quarters "
                "of new shards onto your most dependable hardware."
            ),
            h3("Two-Pass Failure-Domain Anti-Affinity"),
            p(
                "Weighted HRW alone still has one blind spot. Suppose six of your ten machines "
                "sit in `zone-home` on the same circuit breaker, two sit in `zone-office`, and two "
                "live in `zone-cloud-witness`. If you simply grab the top `k` HRW winners, you "
                "could accidentally put too many shards in your apartment before touching an "
                "offsite machine."
            ),
            p(
                "`select_placement_nodes` fixes that with a tidy **two-pass filter** over the "
                "HRW-sorted list:"
            ),
            bullets([
                "**Pre-filter (`is_storage_eligible`)**: Skips `Dead`, `Suspect`, and "
                "`Quarantined` nodes, skips `ClientOnly` mobile phones (`storage_eligible = false`), "
                "and skips hosts that have hit their hard disk quota (`bytes_stored >= "
                "storage_quota_bytes`). It only falls back to `is_routable()` if zero "
                "storage-eligible hosts exist.",
                "**Pass 1 (Maximum Zone Diversity)**: Walks the HRW-sorted list from top to "
                "bottom, picking a node only when `used_zones.insert(node.zone.clone())` returns "
                "`true`. Every failure domain gets at most one shard first, so a single power "
                "outage, tripped breaker, or cut ISP cable can knock out at most one shard "
                "whenever `distinct_zones >= k + m`.",
                "**Pass 2 (Strict HRW Fill Across Distinct Hosts)**: Once every available zone "
                "has a shard, if `count` (like `10` shards for `RS(6, 4)`) still needs more "
                "slots, a second pass fills the rest in strict HRW order while checking "
                "`used_ids.insert(node.id.clone())`. That guarantees no single machine ever gets "
                "two shards from the same stripe.",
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
                "Look closely at two small lines in Listing 9-1 that quietly prevent nasty "
                "production panics. First, `u = ((raw as f64) + 1.0) / ((u64::MAX as f64) + 1.0)` "
                "nudges `u` strictly above zero so `0.0_f64.ln()` never turns into `-inf`, while "
                "`.clamp(0.01, 2.0)` keeps `weight` strictly positive so `NaN` can never creep in.\n\n"
                "Second, sorting uses IEEE-754 `f64::total_cmp` instead of `partial_cmp().unwrap()`. "
                "At the very top edge of the 64-bit hash space, double-precision rounding can map "
                "`raw` all the way to `u = 1.0`, making `ln(1.0) = 0.0` and yielding an infinite "
                "score. With `total_cmp`, even infinity sorts cleanly and deterministically "
                "without ever panicking.",
            ),
            h2("Pheromone Trails: EWMA RTT Smoothing and Read Affinity Scoring"),
            p(
                "HRW decides which ten machines store your shards over the long haul. Every read, "
                "however, asks a much more immediate question: *right this second*, which `k + h` "
                "of those ten machines will respond fastest?"
            ),
            p(
                "Home networks shift constantly. A MacBook Pro plugged into Thunderbolt Ethernet "
                "at 2:00 PM might be sitting on a crowded living-room Wi-Fi repeater at 8:00 PM. "
                "Meanwhile, an offsite Cloud Witness across the country has a steady `48 ms` WAN "
                "round-trip time: priceless for disaster survival, yet the last peer you want to "
                "wait on for an interactive local read."
            ),
            p(
                "Think of how you pick a morning coffee shop. If your usual café pulls a great "
                "latte in two minutes, your confidence in it builds steadily. If the espresso "
                "machine breaks and leaves you waiting twenty minutes, you immediately switch "
                "shops tomorrow and make them earn your trust back over several good mornings."
            ),
            p(
                "S3-Hive works the same way with **ant-colony pheromone trails**, updated inside "
                "`HiveOrganism::update_peer_rtt` (`crates/s3-fly-swarm/src/organism.rs`) after "
                "every shard read, shard write, SWIM heartbeat ping, and timeout:"
            ),
            eq(
                "RTT<sub>new</sub> = 0.7 &middot; RTT<sub>old</sub> + 0.3 &middot; rtt<sub>sample</sub><br/>"
                "<i>P</i><sub>new</sub> = min(1.0,&thinsp; 0.85 &middot; <i>P</i><sub>old</sub> + 0.15) &nbsp;&nbsp;[on success]<br/>"
                "<i>P</i><sub>new</sub> = max(0.05,&thinsp; 0.75 &middot; <i>P</i><sub>old</sub>) &nbsp;&nbsp;[on failure / timeout]",
                "EWMA latency smoothing (α = 0.3) and asymmetric pheromone reinforcement/evaporation "
                "in crates/s3-fly-swarm/src/organism.rs.",
            ),
            p(
                "Notice the deliberate **asymmetry** in those two rules. One timeout or failed "
                "read injects a stiff latency penalty (`250.0 ms` on reads, `500.0 ms` on writes) "
                "and cuts `pheromone_score` by **25%** on the spot (`× 0.75`). Climbing back up "
                "takes patience (`0.85 * old + 0.15`): a peer needs roughly ten clean round-trips "
                "in a row to recover from `0.20` back to `0.85`."
            ),
            p(
                "Just like real ant trails evaporating quickly once food runs out, a flaky peer "
                "drops down the priority list within one or two stalls instead of lingering near "
                "the top while stale averages slowly catch up. To rank peers across both speed "
                "and trust, `s3-fly-core/src/placement.rs` defines `read_affinity_score(node)`, "
                "while `decode_single_stripe` in `organism.rs` runs the tighter inner-loop "
                "version across each shard's alive, non-quarantined holders:"
            ),
            eq(
                "read_affinity(<i>i</i>) = <i>T</i><sub><i>i</i></sub> &middot; [1 / (1 + max(RTT<sub><i>i</i></sub>, 0.05) / 10.0)] &middot; (0.4 + 0.6 &middot; <i>P</i><sub><i>i</i></sub>) &middot; (0.65 + 0.35 &middot; <i>H</i><sub><i>i</i></sub>)",
                "Full peer read affinity in placement.rs (used by rank_peers_for_read and Viral Mitosis). "
                "Inside decode_single_stripe, the inner race uses the first three factors so any "
                "fast healthy holder can win the microsecond race regardless of chassis age.",
            ),
            p(
                "That latency term `1 / (1 + RTT / 10.0)` bends smoothly around a `10 ms` knee. "
                "Peers answering under `3 ms` on a local LAN score between `0.77` and `0.85`. A "
                "`48 ms` offsite Cloud Witness drops cleanly to `0.172`, and a `185 ms` waking "
                "laptop sinks to `0.051`."
            ),
            p(
                "Multiplying by `trust` adds an extra layer of protection. If a peer recently "
                "handed back a bit-rotted shard (knocking its `trust` down from `1.00` to `0.65`), "
                "it immediately loses tie-breakers even before it crosses the Byzantine quarantine "
                "line."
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
                "Check out the spread in Table 9-1: the local Mac Studio beats the waking laptop "
                "by more than **50×** (`0.8394` vs `0.0161`) and beats the offsite Cloud Witness "
                "by **5×** (`0.8394` vs `0.1656`). Without writing a single manual routing rule or "
                "region preference, local LAN machines naturally handle everyday reads while the "
                "Cloud Witness sits quietly on standby for durability."
            ),
            h2("Speculative Hedged Quorum Reads: Racing FuturesUnordered and Canceling Stragglers"),
            h3("Plain-English Intuition: Asking Eight Friends for Six Slices of Pizza"),
            p(
                "Pheromone trails do a great job demoting peers that are *consistently* slow. "
                "Still, even your fastest friend has a bad day. Maybe macOS Time Machine suddenly "
                "flushes an APFS snapshot, your Linux NAS kicks off a RAID scrub, or somebody "
                "turns on the microwave right next to your Wi-Fi router."
            ),
            p(
                "Because that machine's recent average RTT is still `2.4 ms`, pheromone routing "
                "picks it in good faith. If you only ask `k = 6` machines for shards, that one "
                "unlucky surprise stall holds up your entire download."
            ),
            p(
                "Now imagine hosting dinner where your guests need 6 slices of pizza to eat, and "
                "you have 10 nearby friends willing to bring a slice. If you only call 6 friends "
                "and one gets stuck behind a freight train, everyone sits around hungry for forty "
                "minutes. Instead, you text **8** friends (`6 + 2` extras) and say, \"Bring a "
                "slice!\" The instant the first 6 slices hit the kitchen table, everyone eats, and "
                "you text the last two friends stuck in traffic: \"All set, don't worry about it!\""
            ),
            p(
                "That's **Speculative Hedged Quorum Reading** in a nutshell. Because Reed-Solomon "
                "is a Maximum Distance Separable (MDS) code, *any* `k` valid shards out of `k + m` "
                "rebuild the original stripe identically. Parity shards are mathematically just as "
                "good as data shards during recovery!"
            ),
            h3("Inside the Hedged Quorum Read Race"),
            p(
                "When an object isn't already sitting in the L1 `HotCache` (Fast Path 1, which "
                "serves hot keys straight from RAM in microseconds), `decode_single_stripe` checks "
                "`genome.hedged_read_fanout` (default `h = 2`, tuned dynamically in `1..=4` by the "
                "AI Cortex) and calculates how many parallel fetches to fire:"
            ),
            eq(
                "<i>desired_fanout</i> = min(&thinsp;<i>k</i> + <i>h</i>,&thinsp; <i>k</i> + <i>m</i>&thinsp;)",
                "For RS(6, 4) with default h = 2, S3-Hive launches 8 concurrent shard fetches to "
                "satisfy a quorum of 6, keeping 2 standby shards in reserve for mid-flight failover.",
            ),
            p(
                "Look at `decode_single_stripe` (`crates/s3-fly-swarm/src/organism.rs`), and "
                "you'll see why Rust's async tooling is such a great fit for tail-latency work. "
                "After scoring each shard's best alive, non-quarantined holder and sorting the "
                "list from highest to lowest, S3-Hive pushes `desired_fanout` tasks into a "
                "`futures::stream::FuturesUnordered` pool. As answers race back out of order, "
                "four things happen:"
            ),
            bullets([
                "**Inline Cryptographic Verification**: Every returned payload is hashed on the "
                "spot with `blake3_hex(&bytes)` and checked against `expected_hash` from the "
                "signed stripe manifest. A corrupt or malicious peer can never sneak bad bytes "
                "into reconstruction.",
                "**Immediate Quorum Short-Circuit**: When the hash matches, the gateway bumps "
                "the peer's immune trust (`+0.02`), refreshes its EWMA/pheromone score, stores "
                "the shard in `collected[idx]`, and increments `valid_count`. The microsecond "
                "`valid_count >= profile.data_shards` (`k = 6`), the `while` loop executes `break` "
                "and walks away from the remaining stragglers!",
                "**Sliding-Window Standby Replenishment**: If a peer errors out, times out, or "
                "fails BLAKE3 verification, the gateway penalizes its RTT/trust and immediately "
                "advances `cursor` to launch the next standby parity shard (`#9` or `#10`) into "
                "`in_flight`. A dead drive or corrupt shard never drops active parallelism below "
                "quorum.",
                "**Off-Executor Reconstruction & AEAD Decryption**: Once `k` verified shards "
                "arrive, Galois-field `erasure::decode` and `AES-256-GCM` decryption (with AAD "
                "bound to `{bucket}/{key}/{version_id}#s={stripe_index}`) run inside "
                "`tokio::task::spawn_blocking`, keeping the async I/O threads free for other "
                "clients.",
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
                break; // 6th valid shard arrived: abandon stragglers immediately!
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
                "Let's trace the race in Figure 9-1 millisecond by millisecond. The gateway fires "
                "8 parallel shard requests (`k = 6, h = +2`). The Mac Studio replies at `1.8 ms`, "
                "the 4-Bay NAS at `2.4 ms`, the MacBook M4 at `2.9 ms`, and peers #4, #5, and #6 "
                "by `3.4 ms`."
            ),
            p(
                "At `t = 3.4 ms`, `valid_count == 6` hits quorum. The gateway reconstructs and "
                "decrypts the stripe and streams bytes back to the client while canceling both "
                "the `48 ms` offsite Cloud Witness and the `420 ms` lid-closed laptop mid-flight. "
                "That wipes out **99.2%** of the stall an unhedged read would have suffered."
            ),
            fig(
                "assets/charts/chart_03_hedged_tail_latency.png",
                "Figure 9-2: Cumulative latency distribution (CDF) showing hedged fanout h=+2 slashing p99 tail latency by over an order of magnitude.",
                "wide",
            ),
            p(
                "Figure 9-2 puts hard numbers on this across 4,000 simulated `RS(6, 4)` quorum "
                "reads in a 10-node cluster. Eight LAN nodes follow a `2.8 to 4.6 ms` lognormal "
                "distribution, while two nodes experience a 14% straggler spike (`80 to 420 ms`):"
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
                "Look at that sharp drop in Table 9-2. Asking just **one** extra parity shard "
                "(`h = +1`, only +16.7% network fan-out) drops p99 from `399.3 ms` all the way to "
                "`12.6 ms` (a **31.8×** speedup), because a single straggler can no longer hold "
                "up quorum."
            ),
            p(
                "Adding a second hedged shard (`h = +2`, S3-Hive's default) protects you even "
                "when *two* peers stall at the exact same moment, bringing p99 down to `8.2 ms` "
                "(**48.6×** faster than unhedged!). Jumping from `h = +2` to `h = +3` only shaves "
                "off another `1.4 ms` while costing another 16.7% peer read load, which is classic "
                "diminishing returns."
            ),
            warning(
                "The Hedge Amplification Trap Under Global Saturation",
                "Speculative hedging works wonders against *independent* stragglers like one "
                "waking laptop or one busy disk. There's a famous catch, though: if *every* peer "
                "in your cluster is already pegged at 100% CPU or network saturation, bumping `h` "
                "from `0` to `+4` dumps 67% more traffic onto overloaded machines and makes tail "
                "latency worse.\n\n"
                "That's why S3-Hive caps `hedged_read_fanout` at `4`, charges an explicit "
                "`hedge_cost = 0.015 * fanout` bandwidth tax inside `AiCortex::evaluate_fitness`, "
                "and gives the UCB1 bandit both `IncreaseHedgeFanout` and `DecreaseHedgeFanout` "
                "levers, backed by automatic rollback if a fan-out bump ever hurts p99 (Chapter 12).",
            ),
            h2("Viral Mitosis: Organic Edge Cloning for Hot Objects"),
            p(
                "Hedged reads keep slow peers from ruining your day, and the gateway's L1 "
                "`HotCache` (default `64 MiB`, expandable up to `256 MiB`, caching objects "
                "`≤ 16 MiB`) handles repeat reads on the *same* gateway in microseconds. What if "
                "traffic spreads across *different* machines?"
            ),
            p(
                "Picture five family members opening the same vacation album from different "
                "laptops, or a CI build farm pulling one popular container layer from multiple "
                "nodes at once. Think of a family reunion where everyone crowds around Grandpa's "
                "chair to see one photo album: instead of forming a line, you hand two extra "
                "copies to cousins sitting across the living room."
            ),
            p(
                "S3-Hive calls that trick **Viral Mitosis** (`HiveOrganism::maybe_trigger_viral_mitosis`). "
                "Whenever an object's hit count crosses a multiple of `genome.mitosis_access_threshold` "
                "(default `5` reads, tightened down to `3` by the AI Cortex if cache hit rate dips), "
                "the organism inspects shard `#0`. As long as shard `#0` has fewer than `3` holders "
                "(`shard.assigned_nodes.len() < 3`, preventing runaway copy storms), S3-Hive "
                "filters peers that don't hold shard `#0` yet and ranks them with "
                "`placement::rank_peers_for_read` (blending EWMA RTT, pheromone, trust, and "
                "hardware `health_weight`)."
            ),
            p(
                "It then fetches shard `#0` from a healthy holder, checks its BLAKE3 hash, writes "
                "the clone onto the top-ranked edge peer, and appends that peer to "
                "`shard.assigned_nodes`."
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
                "Notice how neatly Viral Mitosis and hedged reads reinforce each other. The very "
                "next time any gateway runs `decode_single_stripe`, its inner loop checks *every* "
                "`nid in &shard.assigned_nodes` and automatically grabs shard `#0` from whichever "
                "holder has the highest live pheromone score. Popular files naturally fan out to "
                "your quickest edge machines without touching a single byte of the Reed-Solomon "
                "matrix, and cold archive backups pay zero extra disk overhead."
            ),
            h2("Quick Recap"),
            p(
                "Here's what we just built to keep erasure-coded reads snappy on messy real-world "
                "networks:"
            ),
            bullets([
                "**Weighted HRW (`−w_i / ln(u_i)`)** places shards deterministically without a "
                "hash ring, steers writes toward strong hardware (`health_weight^1.45`), avoids "
                "re-sharding storms (`1/N` movement), and spreads shards across failure zones first.",
                "**Pheromone trails** smooth peer latency with EWMA (`α = 0.3`) and slash scores "
                "by 25% on a single stall, so slow or distant peers like a `48 ms` Cloud Witness "
                "drop out of the interactive read path automatically.",
                "**Speculative hedged quorum reads** launch `k + h` fetches into `FuturesUnordered`, "
                "verify BLAKE3 inline, and cancel stragglers the microsecond `k` valid shards "
                "arrive, slashing benchmark p99 from `399.3 ms` down to `8.2 ms` (`48.6×` faster).",
                "**Viral Mitosis** clones hot shard `#0` onto up to `3` fast edge peers once "
                "accesses hit `mitosis_access_threshold`, taking pressure off busy primary hosts "
                "without bloating cold data.",
            ]),
            note(
                "From Fast Routing to Hardware Empathy",
                "Everything in this chapter leaned on one quiet superpower: "
                "`device_profile.health_weight()`. Weighted HRW raises it to the `1.45` power, "
                "`read_affinity_score` folds it into Viral Mitosis, and `is_storage_eligible()` "
                "keeps unsuitable devices out of the shard pool. Next, in Chapter 10, we'll open "
                "`crates/s3-fly-core/src/device.rs` to see how S3-Hive reads live OS vitals, "
                "models hardware aging on a bathtub curve, and evacuates shards off tired drives "
                "long before they fail.",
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
            "commodity box, an assumption that breaks fast when a cluster mixes Apple Silicon "
            "desktops, 4-bay NAS boxes, aging laptops, iPhones, and offsite cloud witnesses. "
            "This chapter unpacks S3-Hive's seven DeviceClass tiers, bathtub wear-out curve, "
            "pure-std OS hardware probes, and autonomous Youth Migration engine."
        ),
        "blocks": [
            h2("The Uniform-Node Fallacy in Personal and Hybrid Clouds"),
            p(
                "Classic distributed storage papers (Google GFS, Amazon Dynamo, Ceph RADOS, and "
                "MinIO) all enjoy an unspoken luxury: **hardware homogeneity**. Inside a giant "
                "managed datacenter, a storage pool is made of hundreds of identical 2U rackmount "
                "servers, bolted to dual-redundant power feeds, plugged into 25 GbE top-of-rack "
                "switches, and retired together on a neat 4-year schedule. In that environment, "
                "treating every server as an identical clone is both convenient and close to reality."
            ),
            p(
                "Step outside a hyperscale datacenter into a real home, indie film studio, "
                "university lab, or hybrid edge setup, and that identical-box assumption turns "
                "into a serious bug. Look at what an actual S3-Hive colony looks like: an "
                "always-on M4 Mac Studio plugged into a UPS (`99%` uptime, `0.8%` AFR), a 4-bay "
                "Linux NAS humming in a closet (`99%` uptime), and a $5/month offsite S3 Cloud "
                "Witness storing encrypted parity in another city (`99.9%` uptime, `0.5%` AFR)."
            ),
            p(
                "Now mix in the rest of everyday life: a MacBook Pro whose lid closes every night "
                "at 11 PM (`72%` uptime), an aging 2018 laptop with 82% NVMe flash wear and a "
                "93%-full disk, and three family iPhones whose operating systems freeze background "
                "network sockets thirty seconds after the screen turns off."
            ),
            p(
                "If your placement engine treats all seven of those devices as equal partners, "
                "three ugly headaches show up within the first week:"
            ),
            bullets([
                "**Mobile Repair Storms**: Putting Reed-Solomon shards on iPhones or Android "
                "phones triggers endless false-dead SWIM alerts every time someone locks their "
                "screen. The swarm burns battery and flash cells running constant background "
                "Macrophage rebuilds for phones that weren't actually broken.",
                "**Mortality Concentration**: A 7-year-old drive whose Annual Failure Rate has "
                "climbed 4.5× above baseline keeps taking the exact same share of new writes as "
                "a 3-month-old Mac Studio. That maximizes the odds that an unhealed failure hits "
                "a heavily loaded stripe.",
                "**Dishonest Durability Math**: Telling a user they have \"15.9 nines of "
                "durability\" from a textbook IID Markov formula while five of their nodes share "
                "one apartment power strip (or sleep eight hours a night) creates a dangerous "
                "illusion of safety right before a single surge or stolen laptop breaks quorum.",
            ]),
            analogy(
                "Biological Triage: Protecting Fragile Limbs While Trusting the Spine",
                "Warm-blooded bodies never treat every part as interchangeable tissue. When you "
                "step out into freezing weather, blood vessels tighten in your fingers and toes "
                "so your heart, lungs, and brain stay warm and well supplied. And as cells age "
                "and pick up DNA wear, your body steadily rotates fresh cells into place long "
                "before an organ fails.\n\n"
                "S3-Hive calls this idea **Hardware Empathy**. Every node keeps tabs on its own "
                "physical reality (chassis class, age in years, NVMe SMART flash wear, free disk "
                "space, AC vs. battery power, and measured heartbeat uptime) and feeds those live "
                "facts straight into placement weights, quorum eligibility, and proactive shard "
                "evacuation.",
            ),
            fig(
                "assets/plate_cortex_migration.jpg",
                "Figure 10-1: Hardware Youth Migration, proactively evacuating luminous shards from a weathered aging laptop onto gleaming new hardware guided by telemetry.",
                "plate",
            ),
            h2("The Seven DeviceClass Tiers and Why Phones Are ClientOnly"),
            p(
                "You shouldn't have to guess cryptic floating-point weights just to add your "
                "laptop or NAS to a storage swarm. Hardware Empathy starts in "
                "`crates/s3-fly-core/src/device.rs` with the `DeviceClass` enum, which models "
                "seven familiar real-world hardware profiles."
            ),
            p(
                "Each tier comes wired with realistic baseline reliability (`base_weight`), "
                "brand-new Annual Failure Rate (`base_afr`), typical sleep/availability duty "
                "cycle (`uptime_score`), and default shard eligibility (`default_storage_eligible`):"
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
                "Look at the `Phone` row in Table 10-1. Today's iPhones and flagship Android "
                "devices actually pack fast, sturdy flash chips (`base_weight = 0.72`), which "
                "tempts a lot of engineers into recruiting them as full storage nodes. Think of "
                "it like asking a friend who takes twenty-minute naps every half hour to hold up "
                "a load-bearing beam while you renovate the kitchen: their arms might be strong, "
                "but they aren't staying awake!"
            ),
            p(
                "Mobile operating systems aggressively freeze background network apps about 30 "
                "seconds after you lock the screen to save battery, leaving phones with a "
                "realistic continuous server uptime near `0.35` and snapping background TCP/QUIC "
                "sockets whenever you walk from Wi-Fi onto 5G."
            ),
            p(
                "That's why S3-Hive places `DeviceClass::Phone` in the **`StorageRole::ClientOnly`** "
                "tier. Rust enforces this rule directly: `DeviceClass::default_storage_eligible()` "
                "returns `false` (`!matches!(self, Self::Phone)`), stores it on "
                "`DeviceProfile.storage_eligible`, and displays `\"Client Only\"` via "
                "`lifecycle_badge()`. Inside `NodeInfo::is_storage_eligible()` "
                "(`crates/s3-fly-core/src/types.rs`), every placement, Macrophage heal, and Youth "
                "Migration sweep enforces two hard safety guarantees:"
            ),
            bullets([
                "**Zero Shard Churn on Mobile**: Because `device_profile.storage_eligible == false`, "
                "`select_placement_nodes` and `heal_swarm` put **zero** durability-critical "
                "Reed-Solomon shards on phones. Phones still get full upload, browse, Common "
                "Space sharing, and zero-knowledge Private Vault decryption, with zero repair "
                "battery drain and zero false-dead quorum alarms.",
                "**Hard Quota Protection**: Even on an always-on desktop or NAS, if you passed "
                "`--storage-quota-mb` (`storage_quota_bytes > 0`) and `bytes_stored >= "
                "storage_quota_bytes`, `is_storage_eligible()` flips to `false` automatically "
                "(while `DiskShardStore::put_shard` backs that up on disk with HTTP `507 "
                "InsufficientStorage`).",
            ]),
            fig(
                "../diagrams/07-cloud-witness-and-youth-migration.svg",
                "Figure 10-2: Live OS hardware probing, device weight scoring, Youth Migration flow, and offsite Cloud Witness quorum.",
                "wide",
            ),
            h2("The Bathtub Wear-Out Curve: Modeling Age, SMART Wear, Power, and Disk Pressure"),
            h3("Plain-English Intuition: Moving Family Photo Albums Out of a Leaky Basement Box"),
            p(
                "Imagine you keep your family's irreplaceable photo albums in a sturdy cardboard "
                "box down in the basement. For the first year or two, that box is crisp and dry; "
                "you don't worry about it at all. By year four, the corners soften from basement "
                "humidity. By year six or seven, the tape starts peeling and the bottom sags "
                "whenever you lift it."
            ),
            p(
                "Now suppose a pipe starts dripping slowly right next to a *brand-new* one-year-old "
                "box, soaking three-quarters of the cardboard. Would you wait until the wet bottom "
                "splits open and dumps your photos onto the concrete floor before buying a fresh "
                "plastic tub? Of course not! You'd spot the water damage early (that's NVMe SMART "
                "wear!), stop stuffing new photos into the damp or nearly overflowing box, and "
                "quietly carry the old albums over to a fresh, dry bin."
            ),
            p(
                "That's the entire intuition behind S3-Hive's wear curve and Youth Migration. "
                "Physical drives don't age in a flat straight line, and calendar age isn't the "
                "only warning sign."
            ),
            h3("Turning Physical Wear Into Exact Math"),
            p(
                "In reliability engineering, hardware lifetimes follow the classic **bathtub "
                "curve**: early defects (usually caught during factory burn-in or warranty), a "
                "long flat prime stretch of low failure rates, and a steep wear-out climb as NAND "
                "write-erase cycles run low, thermal paste dries out, capacitors drift, and drive "
                "bearings wear down. Backblaze's multi-year drive-fleet studies and Google's "
                "datacenter SSD reliability papers show the same sharp bend around years 3 to 5, "
                "and they prove that uncorrectable flash errors track NVMe SMART wear-level "
                "percentage even more closely than calendar age alone."
            ),
            p(
                "S3-Hive encodes this physical mortality inside `DeviceProfile::age_factor()` as "
                "a continuous piecewise-linear curve multiplied by a live NVMe SMART wear factor, "
                "clamped to `[0.15, 1.0]`:"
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
                "Figure 10-3: Exact S3-Hive hardware age_factor() decay curve and escalating effective AFR across 0 to 8.5 years.",
                "wide",
            ),
            p(
                "Figure 10-3 plots both halves of the story. For the first `1.5 years`, a healthy "
                "drive enjoys a full `1.00` multiplier (`Prime` tier). Between years `1.5` and "
                "`3.0`, weight eases gently at `-6%/yr` down to `0.91`. Once a drive crosses year "
                "`3.0`, the slope steepens almost threefold to `-17%/yr`, hitting `0.74` at year "
                "`4.0` (the shaded **Youth Migration Zone**) and `0.57` at year `5.0`, before "
                "sliding at `-14%/yr` to `0.29` at year `7.0` and resting at a `0.22` floor "
                "beyond year `7.0`."
            ),
            p(
                "Check out the dashed crimson curve on the left panel too. Even if a machine is "
                "only 1 year old, if heavy 4K video-editing scratch writes push its SSD to "
                "`SMART ≥ 75%` wear, `wear_mult = 0.45` slashes its weight right away and flags "
                "it for Youth Migration long before catastrophic NAND failure hits."
            ),
            table(
                "Table 10-2: Exact DeviceProfile::age_factor() Across Chronological Age and NVMe SMART Wear",
                ["Hardware Age", "Healthy SSD (<50%)", "Moderate Wear (50% to 74%)", "High Wear (75% to 89%)", "Critical Wear (≥90%)"],
                [
                    ["0.0 to 1.5 yr", "1.000", "0.780", "0.450 (Migrate)", "0.250 (Migrate)"],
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
                "Age and SMART wear aren't the only inputs. Three live operational signals tune "
                "`health_weight()` continuously while the swarm runs:"
            ),
            bullets([
                "**Power state (`M_power`)**: Applies a `0.85×` multiplier whenever a "
                "`battery_powered` laptop unplugs from AC power, nudging new writes gently toward "
                "plugged-in desktops and NAS boxes.",
                "**Disk-full headroom (`M_disk`)**: Applies a `0.70×` brake once OS disk usage "
                "hits `≥ 85%`, and a steep `0.35×` brake at `≥ 92%`, so a nearly full drive sheds "
                "write traffic gracefully instead of crashing with `ENOSPC`.",
                "**Rolling heartbeat uptime (`record_heartbeat`)**: After 10+ SWIM probes, blends "
                "real observed availability (`0.8 * old + 0.2 * (heartbeat_ok / heartbeat_total)`, "
                "clamped to `[0.25, 0.999]`). If you keep a laptop docked and awake on your desk "
                "24/7, it automatically earns desktop-class uptime credit!",
            ]),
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
                "Whenever you suggest making a storage daemon hardware-aware, experienced systems "
                "programmers wince at the thought of native bindings. Linking macOS `IOKit` C "
                "headers, Linux `ioctl`/`libudev` libraries, and Windows WMI COM interfaces drags "
                "in fragile cross-compilation pipelines and hundreds of lines of `unsafe` pointer "
                "code."
            ),
            p(
                "S3-Hive skips all that complexity. Think of glancing at your car's dashboard "
                "gauges instead of unscrewing the engine block with a wrench. Inside "
                "`DeviceProfile`, S3-Hive stays **100% pure-`std` with zero `unsafe` blocks**, "
                "reading stable OS interfaces every 30 seconds (every sixth tick of the 5-second "
                "background telemetry loop) and falling back cleanly to safe defaults inside tiny "
                "Docker containers:"
            ),
            bullets([
                "**Filesystem Capacity (`probe_disk_telemetry`)**: Runs `df -k <data_dir>` on Unix "
                "hosts, reads the 1 KiB total and available columns from line 2, scales to bytes "
                "with `saturating_mul(1024)`, and refreshes both `DeviceProfile` and "
                "`NodeInfo.capacity_bytes`.",
                "**Power & Battery State (`probe_power_state`)**: On macOS, runs `pmset -g batt` "
                "to spot `\"AC Power\"` vs `\"Battery Power\"` and grab the live `%` battery "
                "level. On Linux, walks `/sys/class/power_supply/*`, reading `online` (`0`/`1`) "
                "and `capacity` (`0..=100`) directly from `sysfs` without even spawning a child "
                "process.",
                "**Continuous OS Uptime (`probe_os_uptime_hours`)**: On Linux, reads the leading "
                "float in `/proc/uptime` and divides by `3600.0`. On macOS, calls `sysctl -n "
                "kern.boottime`, parses `{ sec = <epoch>, usec = ... }`, and subtracts `boot_sec` "
                "from `Utc::now().timestamp()`.",
                "**Automatic Hardware Identity (`detect_local`)**: At boot on macOS, runs "
                "`sysctl -n hw.model` (such as `Mac15,10` or `MacBookPro18,3`), sorting `macbook` "
                "models into `DeviceClass::MacLaptop` and `mac`/`imac` desktops into "
                "`DeviceClass::MacDesktop`. External NVMe SMART monitors can also push live wear "
                "numbers anytime via `HiveOrganism::report_node_smart_wear(node_id, wear_percent)`.",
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
                "A storage daemon needs to build effortlessly across macOS Apple Silicon, Linux "
                "x86_64 and ARM64 (including Raspberry Pi and Synology NAS containers), and "
                "Windows with a tiny dependency footprint. Calling `df -k` or reading "
                "`/proc/uptime` once every 30 seconds uses well under `0.01%` CPU, keeps `unsafe` "
                "blocks completely out of your audit scope, never hangs inside a quirky C driver, "
                "and degrades cleanly to safe defaults (`on_ac_power = true`, `disk_total = 0`) "
                "whenever a locked-down container hides `/proc` or `/sys`.",
            ),
            h2("Autonomous Youth Migration: Evacuating Shards Before Drives Die"),
            p(
                "Weighted HRW keeps *new* files from landing on an aging or nearly full drive. "
                "What about the terabytes of family photos and project backups written onto your "
                "2019 MacBook three years ago back when it was fresh?"
            ),
            p(
                "Most storage clusters just wait around until that drive actually dies, dropping "
                "into an emergency degraded state where one more failure could break quorum. "
                "S3-Hive refuses to wait for the cardboard box to split open in the basement. "
                "Instead, background loop #6 calls `HiveOrganism::migrate_from_aging_devices` "
                "every `28 seconds` (and you can also trigger it on demand with `POST "
                "/_fly/nodes/migrate-youth`)."
            ),
            p(
                "Youth Migration splits your machines into two clear groups. **Donors** "
                "(`is_aging()`) are routable nodes with `age_years >= 4.0`, `smart_wear_percent "
                ">= 75`, `disk_used_percent() >= 90.0`, or `health_weight() < 0.60`. **Youth "
                "targets** (`is_youth_target()`) are `storage_eligible` nodes that aren't aging, "
                "have `age_years <= 2.5`, `health_weight() >= 0.65`, and `disk_used_percent() < "
                "85.0`, ranked from highest `health_weight()` downward."
            ),
            p(
                "There's one subtle trap when moving erasure-coded shards: **stripe "
                "anti-colocation**. Suppose stripe `#4` of a 4K video has ten `RS(6, 4)` shards "
                "across ten machines, with `old-macbook-2019` holding shard `#3` and "
                "`mac-studio-m4` already holding shard `#0`. If Youth Migration blindly copied "
                "shard `#3` onto the highest-weight youth target (`mac-studio-m4`), the Mac "
                "Studio would suddenly hold *two* shards of stripe `#4`, quietly cutting your "
                "fault tolerance from 4 dead hosts down to 3!"
            ),
            p(
                "That's like packing two backup copies of the same photo album into the same "
                "plastic tub. `migrate_from_aging_devices` stops that cold by tracking "
                "`used_in_stripe: HashSet<String>` across every shard of the stripe and choosing "
                "the highest-weight youth target *not already listed in `used_in_stripe`*:"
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
                "Look at the strict crash-safety choreography in Listing 10-3: **copy first, "
                "BLAKE3-verify second, atomic `put_shard` (`temp → fsync → rename`) third, "
                "metadata pointer swap fourth, and deferred garbage collection last**. S3-Hive "
                "never deletes the old copy inline during a move."
            ),
            p(
                "Instead, dropping `old_id` from `assigned_nodes` leaves the stale `.shard` file "
                "unreferenced on the aging drive until the safe orphan garbage collector "
                "(`gc_orphan_shards(120)`, running every second migration cycle with a `120 s` "
                "grace window) sweeps it up cleanly. Yank the power cord at any microsecond "
                "mid-migration and not a single byte is lost. And calling "
                "`self.pace_repair_bytes(bytes.len()).await` after every moved shard keeps "
                "background evacuation polite so foreground S3 reads and writes stay fast."
            ),
            warning(
                "Hardware Empathy Cannot Cure a Single Failure Domain Alone",
                "Even if every computer in your living room is a shiny 2-month-old M4 Mac Studio "
                "with `health_weight = 0.99`, `compute_realistic_durability_report` in "
                "`crates/s3-fly-core/src/durability.rs` won't flatter you with fake numbers. When "
                "all storage-eligible nodes share `distinct_failure_domains == 1`, one house "
                "fire, burglary, or power surge dominates the Markov chain, capping "
                "`effective_durability_nines` near `~2.0 nines` and raising a clear "
                "`quorum_warning`.\n\n"
                "Attaching a lightweight offsite `DeviceClass::CloudWitness` (`base_weight = "
                "0.99`, `base_afr = 0.5%`, `uptime_score = 0.999`, holding only opaque "
                "AES-256-GCM ciphertext parity via `--s3-witness`) alongside peers in separate "
                "physical locations is what turns fresh hardware into genuine multi-site "
                "durability and 24/7 read quorum.",
            ),
            h2("Quick Recap"),
            p(
                "Here's how Hardware Empathy keeps a diverse home or studio swarm honest and "
                "ahead of drive failures:"
            ),
            bullets([
                "**Seven `DeviceClass` tiers** capture real-world hardware behavior right out of "
                "the box, keeping mobile phones in `StorageRole::ClientOnly` so screen locks "
                "never trigger shard rebuild storms.",
                "**The bathtub wear-out curve** combines calendar age (`age_factor()`), NVMe "
                "SMART wear (`≥50%`, `≥75%`, `≥90%`), battery state (`0.85×`), disk fullness "
                "(`0.70×` / `0.35×`), and rolling SWIM heartbeat uptime into one live "
                "`health_weight()`.",
                "**Pure-`std`, zero-`unsafe` OS probes** read `df -k`, `pmset`, `sysfs`, "
                "`/proc/uptime`, and `sysctl` every 30 seconds at under `0.01%` CPU without "
                "fragile C FFI dependencies.",
                "**Autonomous Youth Migration** evacuates shards off aging, worn, or 90%-full "
                "drives onto fresh hardware every `28 seconds`, preserving stripe anti-colocation, "
                "atomic crash safety, and LEDBAT bandwidth pacing.",
            ]),
            note(
                "Next Up: Defending Against Silent Corruption and Active Attacks",
                "Hardware Empathy steers data away from aging drives before they fail loudly. "
                "What happens, though, when a healthy-looking drive quietly flips a bit in memory, "
                "a buggy peer serves corrupted bytes, or ransomware tries to wipe your buckets? "
                "In Chapter 11, we step inside S3-Hive's adaptive immune system.",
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
            "Whole-disk crashes are loud and easy to spot; silent bit-rot, phantom firmware "
            "writes, shady peers, and ransomware wipe storms destroy data quietly. This chapter "
            "opens up S3-Hive's adaptive immune crate (s3-fly-immune), covering Byzantine trust "
            "decay and quarantine, T-cell token-bucket throttling, real-time ransomware "
            "versioning shields, and LEDBAT-paced Macrophage self-healing."
        ),
        "blocks": [
            h2("The Silent Killer of Archival Data: UBER, Firmware Bugs, and Bit-Rot"),
            p(
                "When a hard drive's motor seizes up or an SSD controller bricks itself, your "
                "operating system immediately yells `EIO`. Strange as it sounds, loud crashes like "
                "that are actually the *easiest* failures to handle in distributed storage. You "
                "know the drive is dead right away, so you stop asking it for data and rebuild."
            ),
            p(
                "Far scarier is **silent data corruption**. Picture a book falling off a shelf "
                "with a loud bang versus a single page slowly fading while nobody is looking. "
                "With silent corruption, a drive smiles, hands back `HTTP 200 OK`, and delivers "
                "a full 683 KiB shard with zero kernel errors. Yet somewhere inside those bytes, "
                "a bit quietly flipped from a cosmic-ray DRAM glitch, NAND charge leaking away on "
                "a laptop stored in a closet for six months, an unshielded SATA or USB cable "
                "hiccup, or a storage controller firmware bug that dropped a write without telling "
                "anyone."
            ),
            p(
                "Drive makers actually print this risk right on their datasheets as the "
                "**Uncorrectable Bit Error Rate (UBER)**, usually around `10⁻¹⁴` to `10⁻¹⁵` for "
                "consumer HDDs and SSDs. `10⁻¹⁴` sounds microscopically tiny until you turn bits "
                "into terabytes: `10¹⁴` bits is only **12.5 TB**! Across a multi-device family "
                "archive or studio swarm reading tens of terabytes over five years, silent bit "
                "flips aren't a rare freak accident; they're a mathematical certainty."
            ),
            p(
                "Worse yet, classic hardware RAID-5 or everyday filesystems without end-to-end "
                "cryptographic hashes (like plain ext4 or NTFS) can't tell *which* drive is lying "
                "during a parity check. They can accidentally recompute parity from the corrupted "
                "block, baking silent rot permanently into your archive, or let one flipped bit "
                "ruin a whole compressed zip or encrypted file that won't open years later."
            ),
            p(
                "In a shared multi-person swarm, there's a second danger datacenter RAID rarely "
                "worries about: **Byzantine or compromised peers**. Maybe a neighbor's PC has a "
                "bad stick of RAM scrambling every shard that passes through memory, runs a buggy "
                "disk driver, or catches malware trying to poison or erase a shared bucket. "
                "Protecting files for decades takes more than a one-time checksum when you save "
                "them; it takes a living **adaptive immune system**."
            ),
            analogy(
                "Innate vs. Adaptive Immunity in Biological Tissue",
                "Your body doesn't bet its survival on a single brick wall around the skin. It "
                "layers four active defenses together: (1) every cell shows cryptographic-like "
                "surface markers (MHC molecules) that separate healthy self from mutated or "
                "infected cells; (2) **T-cells** guard entry points to throttle runaway invaders "
                "before they overwhelm resources; (3) damaged or infected cells get **quarantined "
                "and walled off** from healthy circulation; and (4) **Macrophages** patrol "
                "continuously to clean up broken debris and trigger fresh regeneration without "
                "spiking a lethal fever.\n\n"
                "S3-Hive maps every one of those defenses straight into Rust inside "
                "`crates/s3-fly-immune/src/lib.rs` and `crates/s3-fly-swarm/src/organism.rs`: "
                "BLAKE3 content hashes act as unforgeable cell markers, the T-cell token bucket "
                "enforces adaptive `HTTP 429` backpressure, Byzantine trust decay quarantines bad "
                "peers, the Ransomware Shield saves mass-deleted files as soft `DeleteMarkers`, "
                "and LEDBAT-paced Macrophages rebuild missing or rotted shards atomically.",
            ),
            h2("Inside s3-fly-immune: Cryptographic Trust Decay and Byzantine Quarantine"),
            h3("Plain-English Intuition: A Bank Vault Guard Watching Every Sealed Cash Bag"),
            p(
                "Before diving into the Rust code, picture a veteran bank vault guard watching "
                "tellers hand out wax-sealed cash bags. Every single bag carries an unforgeable "
                "seal (its BLAKE3 hash). When a teller hands over a clean bag with an intact "
                "seal, the guard nods and their trust edges slightly higher."
            ),
            p(
                "Now suppose a teller hands over a bag with a broken seal. The guard immediately "
                "rejects that bag, grabs a clean one from another teller so the customer isn't "
                "delayed, and docks that teller's trust sharply so they get far fewer jobs. What "
                "if that shady teller behaves nicely for twenty bags in a row to win their good "
                "standing back, then slips in a second broken bag, behaves again, and slips in a "
                "third?"
            ),
            p(
                "A forgetful guard who only looks at current trust scores would get tricked every "
                "time. A smart guard keeps a **lifetime strike tally** too. Three broken bags and "
                "the guard freezes the teller's badge on the spot, locking them out of the vault "
                "(`BYZANTINE_QUARANTINE`) until a human manager inspects them, fixes the problem, "
                "and puts them back on probation."
            ),
            h3("How ImmuneSystem Tracks Trust, Strikes, and Probation"),
            p(
                "Open `crates/s3-fly-immune/src/lib.rs` and you'll find `ImmuneSystem`, a "
                "lock-free, low-contention security nucleus built on `DashMap` for concurrent "
                "per-node trust (`node_trust`), strike counters (`node_strikes`), per-client rate "
                "buckets (`rate_buckets`), and per-bucket delete windows (`delete_windows`). It "
                "pairs those maps with `parking_lot::RwLock` for the `quarantined` peer set and a "
                "bounded 50-entry ring buffer of structured `ImmuneAlert` events."
            ),
            p(
                "Here's a subtle but crucial design choice: `PeerHandle::get_shard_raw` "
                "(`crates/s3-fly-swarm/src/peer.rs`) intentionally returns raw bytes from remote "
                "peers *without* quietly hiding bit-rot behind a silent retry. The caller "
                "(`decode_single_stripe` during reads, or `heal_swarm` during Macrophage scrubs) "
                "hashes the bytes with `blake3_hex(&bytes)` and compares them to the expected "
                "digest in the signed stripe manifest. Every check feeds `ImmuneSystem`'s "
                "asymmetric trust model:"
            ),
            eq(
                "<i>T</i><sub>new</sub> = min(1.00,&thinsp; <i>T</i><sub>old</sub> + 0.02) &nbsp;&nbsp;[valid BLAKE3 shard]<br/>"
                "<i>T</i><sub>new</sub> = max(0.00,&thinsp; <i>T</i><sub>old</sub> &minus; 0.35), &nbsp;&nbsp;<i>strikes</i> &larr; <i>strikes</i> + 1 &nbsp;&nbsp;[corrupt / tampered shard]<br/>"
                "Quarantine triggered iff: &nbsp;&nbsp;<i>T</i><sub>new</sub> &lt; 0.25 &nbsp;&or;&nbsp; <i>strikes</i> &ge; 3",
                "Asymmetric Byzantine trust reinforcement (+0.02) vs. decay (−0.35) and dual-condition "
                "quarantine rule in crates/s3-fly-immune/src/lib.rs.",
            ),
            p(
                "See why that **dual-condition** rule (`new_trust < 0.25 || strikes >= 3`) beats "
                "a simple trust threshold alone. Starting from a clean `trust = 1.00`, three "
                "corrupted shards in a row send trust sliding `1.00 → 0.65 → 0.30 → 0.00`, "
                "tripping *both* guards on strike #3."
            ),
            p(
                "Now test it against an intermittently failing NVMe drive or a sneaky attacker: "
                "it serves one bad shard (`trust = 0.65`, `strikes = 1`), then behaves cleanly "
                "for twenty reads so trust climbs right back to `1.00`, corrupts a second shard "
                "(`trust = 0.65`, `strikes = 2`), climbs back to `1.00` again, and corrupts a "
                "third (`trust = 0.65`, `strikes = 3`). A trust-only rule would *never* catch it! "
                "Because `ImmuneSystem` checks `new_trust < 0.25 || strikes >= 3`, that third bad "
                "shard locks the node straight into **`BYZANTINE_QUARANTINE`** no matter how many "
                "good shards it served in between."
            ),
            table(
                "Table 11-1: Byzantine Trust Trajectory From Healthy Peer to Quarantine and Rehabilitation",
                ["Event", "Trust Score", "Strikes", "NodeState", "Alert Kind", "Placement / Read Routing"],
                [
                    ["Initial healthy peer", "1.00", "0", "`Alive`", "None", "Full weight in HRW & reads"],
                    ["Corrupt shard #1", "0.65", "1", "`Alive`", "`BIT_ROT_DETECTED`", "Demoted (−35% HRW & read score)"],
                    ["Corrupt shard #2", "0.30", "2", "`Alive`", "`BIT_ROT_DETECTED`", "Severely demoted; avoided on reads"],
                    ["Corrupt shard #3 (consecutive)", "0.00", "3", "`Quarantined`", "`BYZANTINE_QUARANTINE`", "Excluded (`is_routable() == false`)"],
                    ["Corrupt shard #3 (after 20 valid reads)", "0.65", "3", "`Quarantined`", "`BYZANTINE_QUARANTINE`", "Excluded via `strikes >= 3` guard"],
                    ["Operator calls `rehabilitate_node`", "0.85", "0", "`Alive`", "`NODE_REHABILITATED`", "Restored on probation (`0.85`, not `1.00`)"],
                ],
            ),
            p(
                "The instant `record_corrupted_shard` returns `newly_quarantined = true`, "
                "`HiveOrganism::update_peer_trust` sets `NodeInfo.state = NodeState::Quarantined`. "
                "Right away, `NodeInfo::is_routable()` (`state == NodeState::Alive && trust_score "
                ">= 0.25`) turns `false`. The quarantined machine gets **zero** new shards, sits "
                "out every hedged read race, and can't receive in-place Macrophage repairs."
            ),
            p(
                "Quarantine stays locked until you explicitly clear it (`revive_node` → "
                "`immune.rehabilitate_node`). Rehabilitation removes the quarantine flag, resets "
                "`node_strikes` to `0`, and restores trust to **`0.85`** instead of `1.00`. That "
                "puts the repaired machine on probation so it has to prove itself with eight "
                "consecutive BLAKE3-verified reads before earning top HRW standing again."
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
            h3("Plain-English Intuition: Locking the Paper Shredder During a Heist"),
            p(
                "Wax seals protect you from bad hardware and dishonest peers, yet two of the "
                "worst outages in real storage clusters walk right through the *front door* with "
                "100% valid keys: a misbehaving sync app hammering your API in an infinite loop, "
                "or ransomware on an infected laptop trying to wipe your backups."
            ),
            p(
                "Go back to our bank vault for a second. Imagine someone strolls in wearing a "
                "real employee badge (stolen laptop credentials) and starts shoving folders of "
                "family records into the paper shredder as fast as their arms can move. A clever "
                "vault guard spots twelve folders hitting the shredder in ten seconds, quietly "
                "flips a switch that locks the shredder blades, and drops every folder into a "
                "safe recovery bin underneath instead. The guard even nods politely (`204 No "
                "Content`) so the thief thinks the wipe worked, while your real files stay "
                "untouched!"
            ),
            h3("T-Cell Adaptive Per-Client Token-Bucket Rate Limiting"),
            p(
                "Every S3 API request hitting `crates/s3-fly-server/src/router.rs` passes through "
                "`check_immune_and_presign` before touching disk or crypto. First, it grabs a "
                "per-client identity key (`x-forwarded-for`, `x-fly-client`, or `default-client`) "
                "and calls `state.hive.immune.check_rate_limit(&client)`, backed by a per-client "
                "`TokenBucket` in a lock-free `DashMap`:"
            ),
            bullets([
                "**Dynamic Ceiling Steered by AI Cortex**: Reads `rate_limit_rps` from an "
                "`AtomicU32` (default `500 req/s`, safely clamped to `[20, 10_000]` whenever "
                "`AiCortex` updates live genome settings in `evolve_cortex`).",
                "**Smooth Burst Absorption (`1.5 × rps`)**: Sets bucket capacity to "
                "`burst = (rps * 1.5).max(20.0)`. At `500 req/s`, legitimate parallel uploads can "
                "burst up to `750` immediate requests without annoying false rejections, while "
                "refilling smoothly at `elapsed_secs * rps` tokens per second.",
                "**Clean S3 Backpressure (`HTTP 429 SlowDown`)**: When `tokens < 1.0`, it "
                "increments `throttled_requests`, logs a `T_CELL_THROTTLE` alert, computes exact "
                "backoff `wait_ms = max(50, ceil((1.0 - tokens) / rps * 1000.0))`, and returns "
                "`S3FlyError::SlowDown`. The router formats that as standard S3 XML with status "
                "**HTTP `429 Too Many Requests`** and `<Code>SlowDown</Code>`, so standard AWS "
                "SDKs automatically back off and retry instead of crashing.",
            ]),
            h3("Neutralizing Ransomware Wipe Storms in Real Time"),
            p(
                "Now look at the ransomware nightmare. Malware infects a family laptop that "
                "already holds valid S3 credentials (or a synced drive mount) and starts firing "
                "`DELETE` at every file in `photos` and `tax-records` to kill your backups before "
                "demanding ransom. If you forgot to turn on S3 Bucket Versioning when you created "
                "that bucket, ordinary object stores politely obey every `DELETE` and erase the "
                "catalog in seconds."
            ),
            p(
                "S3-Hive wires its **Ransomware Mass-Delete Shield** across three cooperating "
                "functions: `ImmuneSystem::evaluate_delete_burst`, `HiveOrganism::delete_object`, "
                "and `MetadataStore::delete_object`. Every `DELETE` drops `Instant::now()` into a "
                "per-`(bucket, client_key)` `VecDeque<Instant>` sliding window of "
                "`Duration::from_secs(10)`, popping old entries off the front. The moment the "
                "10-second count hits `ransomware_delete_threshold` (default **`12` deletes in "
                "10 seconds**, configurable down to `3`), `evaluate_delete_burst` returns `true`, "
                "logs a `RANSOMWARE_SHIELD` alert, and sends `force_ransomware_protection = true` "
                "down into `MetadataStore::delete_object`."
            ),
            p(
                "Inside `MetadataStore::delete_object` (`crates/s3-fly-storage/src/metadata.rs`), "
                "the shield snaps shut cleanly. As long as `bucket_cfg.ransomware_shield` is on "
                "(it defaults to `true` on every new bucket), the store **flips "
                "`bucket_cfg.versioning = VersioningState::Enabled` on the fly**, saves that "
                "bucket update crash-safely to disk, and routes the destructive `DELETE` straight "
                "into the versioned path: marking older versions `is_latest = false` and writing "
                "a zero-byte **`is_delete_marker = true`** entry stamped with a fresh UUID and "
                "HLC timestamp."
            ),
            p(
                "To the ransomware script, the S3 API hands back an ordinary `204 No Content`, "
                "yet **not a single Reed-Solomon shard is deleted**. Once you disconnect and wipe "
                "the infected laptop, you simply remove those soft `DeleteMarker` entries and "
                "every file reappears right away."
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
                "Good security engineering stays honest about edge cases. Notice two limits in "
                "Listing 11-2. First, if a bucket started with `VersioningState::Disabled`, the "
                "first `threshold − 1` (`11`) deletes before the 10-second detector fires still "
                "drop their metadata links (even though S3-Hive's orphan GC waits a full `120 s` "
                "grace window before unlinking `.shard` bytes on disk).\n\n"
                "Second, an attacker with full admin keys who calls `ListObjectVersions` and "
                "sends targeted `DELETE ?versionId=<vid>` calls hits the explicit-version-removal "
                "branch. Think of the Ransomware Shield as an automatic seatbelt for unversioned "
                "buckets and sloppy wipe scripts, never a replacement for turning on "
                "`VersioningState::Enabled` upfront for precious vaults, enforcing SigV4 auth "
                "(`--require-s3-auth`), and handing guests least-privilege Pollinator Passes.",
            ),
            h2("Macrophage Self-Healing: Scanning, Reconstructing, and Atomic Overwrites"),
            p(
                "Spotting a rotten shard during a read saves *that* download, because hedged "
                "reads route around the bad peer and rebuild from the `k` healthy shards. If you "
                "stop there, though, your stripe quietly sits degraded from `m = 4` parity down "
                "to `m = 3`."
            ),
            p(
                "And what about cold archival files nobody opens for eighteen months? Without "
                "proactive background scrubbing, silent bit-rot can pile up on multiple drives "
                "until an innocent read two years later discovers fewer than `k` intact shards."
            ),
            fig(
                "../diagrams/06-immune-and-healing.svg",
                "Figure 11-1: End-to-end silent bit-rot detection, Byzantine peer quarantine, LEDBAT-paced Macrophage healing, and Ransomware Delete Shield.",
                "wide",
            ),
            p(
                "That's where `HiveOrganism::heal_swarm` (`crates/s3-fly-swarm/src/organism.rs`) "
                "steps in: S3-Hive's **Macrophage self-healing engine**. It runs in two "
                "complementary modes: (1) **reactive emergency dispatch**, spawned in the "
                "background the moment `get_object_for_viewer` or `get_object_range_for_viewer` "
                "sees `detected_corruption == true`; and (2) **continuous autonomous patrolling**, "
                "run by background loop #2 every `cortex.genome().scrub_interval_secs` seconds "
                "(default `15 s`, sped up to `5 s` by the AI Cortex whenever degraded shards or "
                "bit-rot events show up)."
            ),
            p(
                "In one sweep across every live object and every 4 MiB stripe, `heal_swarm` "
                "hunts down and fixes **three distinct stripe problems**:"
            ),
            bullets([
                "**Pathology 1: Missing, Dead, or Quarantined Holders (`!found_valid`)**: Any "
                "shard whose assigned machines are offline, `Dead`, `Quarantined`, or missing the "
                "`.shard` file gets queued in `needs_heal`.",
                "**Pathology 2: Silent On-Disk Bit-Rot (`blake3_hex(&bytes) != expected_hash`)**: "
                "The Macrophage pulls raw shard bytes with `get_shard_raw`, catches the hash "
                "mismatch, increments `report.bit_rot_found`, calls `immune.record_corrupted_shard` "
                "(docking trust and quarantining the peer if needed), and queues that shard for "
                "Reed-Solomon regeneration.",
                "**Pathology 3: Accidental Host Co-Location (`!claimed_hosts.insert(host_id)`)**: "
                "Suppose an earlier write happened while several peers were offline, forcing two "
                "shards of the same stripe onto one physical machine. As soon as "
                "`alive_nodes.len() > claimed_hosts.len()`, Macrophages notice the duplicate "
                "`host_id` and move the extra shard onto a fresh healthy host!",
            ]),
            p(
                "Whenever `needs_heal` has work, `heal_swarm` passes the healthy slots into "
                "`erasure::heal_shards(obj.erasure_profile, slots, &expected_hashes)` "
                "(`crates/s3-fly-core/src/erasure.rs`). Inside `heal_shards`, any bad slot is "
                "cleared out, quorum (`healthy >= k`) is checked, Reed-Solomon matrix inversion "
                "(`rs.reconstruct(&mut shards)`) rebuilds every missing or rotted shard "
                "bit-for-bit, and every rebuilt shard is **re-hashed with BLAKE3 against "
                "`expected_hashes[idx]`** before leaving. Only mathematically identical bytes can "
                "ever exit the reconstructor."
            ),
            p(
                "Finally, Macrophages pick a safe destination and commit the repaired bytes "
                "crash-safely. If a shard rotted on a peer that is *still* storage-eligible and "
                "*not* quarantined (like its first isolated bit-flip), Macrophages repair it in "
                "place; if the peer is quarantined, dead, or co-located, they pick an alive "
                "`storage_eligible` host absent from `used_in_stripe`. The repaired shard travels "
                "over `PUT /_peer/shard/{hash}?heal=1` (or `P2pRequest::PutShard { heal: true, "
                "... }` on iroh QUIC) into `DiskShardStore::overwrite_healed_shard` "
                "(`crates/s3-fly-storage/src/shard_store.rs`), following a strict "
                "**`tmp/<uuid>.heal` → `write_all` → `file.sync_all()` (`fsync`) → `fs::rename`** "
                "pattern so even a sudden power cut can never leave a half-written shard behind."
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
            h3("Plain-English Intuition: Fixing Highway Potholes Without Closing Every Lane"),
            p(
                "Picture a highway road crew fixing potholes at 5:15 PM during rush hour. If they "
                "shut down all four lanes to finish the patch in five minutes, traffic backs up "
                "for ten miles and causes rear-end collisions. If instead they patch one lane "
                "gently between gaps in traffic, commuters barely slow down and the road still "
                "gets repaired well before the next storm."
            ),
            p(
                "Every veteran storage engineer has seen the computer version of that pile-up, "
                "called a **rebuild storm**. One 4 TB drive dies during a busy workday, the "
                "storage engine launches full-throttle re-replication across every surviving "
                "drive, NVMe queues and Wi-Fi links hit 100%, foreground latency rockets from "
                "`3 ms` to `800 ms`, heartbeat pings time out, and a second healthy machine gets "
                "falsely kicked out. One ordinary drive failure snowballs into a full outage. "
                "Doctors have a name for an immune reaction so violent it hurts the host: a "
                "*cytokine storm*."
            ),
            h3("Capping Background I/O With pace_repair_bytes"),
            p(
                "Drawing inspiration from **LEDBAT** (RFC 6817, *Low Extra Delay Background "
                "Transport*, the same polite scavenger idea used by BitTorrent uTP and macOS "
                "background updates so bulk copies step aside for interactive apps), S3-Hive puts "
                "a clean bandwidth cap on all Macrophage healing and Youth Migration traffic. You "
                "can set it with `--repair-budget-mbps` or `S3_HIVE_REPAIR_BUDGET_MBPS`, and it "
                "defaults inside `HiveOrganism::boot` to **`16 MiB/s`** (`16 * 1024 * 1024` "
                "bytes/sec, or `0` for unthrottled lab benchmarks)."
            ),
            p(
                "After every single healed shard in `heal_swarm` and every moved shard in "
                "`migrate_from_aging_devices`, S3-Hive yields politely by calling "
                "`self.pace_repair_bytes(bytes.len()).await`:"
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
                "Let's check the actual math on Listing 11-4. For a standard `4 MiB` stripe under "
                "`RS(6, 4)`, each shard weighs around `683 KiB` (`4,194,304 / 6` plus the 16-byte "
                "AES-GCM tag and RS alignment). At the default `16 MiB/s` budget, "
                "`pace_repair_bytes` pauses for `683 KiB / 16,384 KiB/s ≈ 41.7 ms` between "
                "shards. That caps steady repair at about `24 shards/sec` (`16 MiB/s`, roughly "
                "13% of gigabit Ethernet or 20% of real-world Wi-Fi 6), while tiny shards under "
                "`16 KiB` (`secs < 0.001`) skip the timer completely."
            ),
            p(
                "Even a full `100 GiB` drive rebuild wraps up in roughly `1.7 hours` (comfortably "
                "inside the MTTR window for 11+ nines durability) while keeping foreground p99 "
                "down in single-digit milliseconds. And if user traffic *does* make p99 climb, "
                "the second safety net (the **Neuro-Endocrine AI Cortex** coming up in Chapter 12) "
                "spots the dip in composite fitness and automatically rolls back overly eager "
                "`scrub_interval_secs` settings."
            ),
            clever(
                "Chaos Engineering Built Into the Binary: Proving Bit-Rot Immunity Live",
                "Plenty of storage tools boast about bit-rot protection in glossy brochures that "
                "nobody ever tests until a real drive goes bad. S3-Hive bakes a live chaos tool "
                "right into `DiskShardStore::inject_bit_rot` and `HiveOrganism::inject_bit_rot`: "
                "it picks a real `.shard` file on an alive peer, flips byte `0` with `^= 0xFF` "
                "and the midpoint byte with `^= 0xA5`, and writes those mangled bytes back to "
                "disk.\n\n"
                "You (and the integration test "
                "`ten_host_hive_survives_three_dead_nodes_and_bit_rot_then_self_heals`) can "
                "trigger real bit-rot on demand, watch the very next `GET` serve 100% bit-exact "
                "bytes with zero errors while emitting `BitRotDetected`, and watch Macrophages "
                "restore the exact original shard seconds later.",
            ),
            h2("Quick Recap"),
            p(
                "Here's how S3-Hive's immune layers protect your files from quiet rot, shaky "
                "peers, and front-door attacks:"
            ),
            bullets([
                "**Byzantine trust decay & dual quarantine** (`+0.02` on valid BLAKE3 reads, "
                "`−0.35` and `+1` strike on corruption) locks out failing or malicious peers the "
                "moment `trust < 0.25` or `strikes >= 3`, and restores them on `0.85` probation "
                "after repair.",
                "**T-cell token buckets** absorb `1.5×` traffic bursts while answering runaway "
                "clients with standard S3 `HTTP 429 SlowDown` backpressure.",
                "**The Ransomware Mass-Delete Shield** catches `12` deletes in `10 seconds`, "
                "flips `VersioningState::Enabled` on the fly, and turns wipes into recoverable "
                "soft `DeleteMarkers` without deleting a single shard.",
                "**LEDBAT-paced Macrophages** detect missing peers, silent bit-rot, and "
                "accidental shard co-location, reconstruct verified bytes via Reed-Solomon, write "
                "them atomically (`tmp → fsync → rename`), and pace background traffic at "
                "`16 MiB/s` so foreground reads stay snappy.",
            ]),
            note(
                "Next Up: Teaching the Organism to Tune Itself",
                "By now you've seen half a dozen powerful runtime dials: `hedged_read_fanout`, "
                "`hot_cache_mb`, `mitosis_access_threshold`, `scrub_interval_secs`, "
                "`rate_limit_rps`, and the `(k, m)` erasure profile. Instead of asking you to "
                "babysit a fragile YAML file as your cluster changes, Chapter 12 shows how "
                "S3-Hive's AI Cortex tunes all six safely in real time.",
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
            "Hand-tuned config files rot the moment your cluster grows, drives age, or "
            "workloads shift. This chapter opens up S3-Hive's Neuro-Endocrine AI Cortex "
            "(s3-fly-cortex): its mutable OrganismGenome, five-term composite fitness score, "
            "worked contextual UCB1 multi-armed bandit math, automatic SLA rollback ratchet, "
            "and the seven background loops that keep the whole organism running on its own."
        ),
        "blocks": [
            h2("The Tuning-Knob Graveyard: Why Static Configs Rot"),
            p(
                "Spend enough years running distributed storage and you'll meet what ops teams "
                "call the **tuning-knob graveyard**: piles of interacting flags for hedged read "
                "fan-out, RAM cache sizes, hot-object replication triggers, background scrub "
                "timers, per-client rate caps, and erasure-coding `(k, m)` shapes. On launch "
                "week, somebody benchmarks three freshly wiped laptops on wired Ethernet, writes "
                "down a neat YAML file, and ships it."
            ),
            p(
                "Six months later, real life has moved on while that YAML file sits frozen in "
                "place. Your three laptops are now ten mixed devices plus an offsite Cloud "
                "Witness. Traffic has shifted from tiny JSON files to bursts of 4K video "
                "scrubbing. One NAS drive has started showing bit-rot that needs tighter "
                "scrubbing, and a family photo album just went viral across four browsers at "
                "once."
            ),
            p(
                "No single static config wins in every situation. A fast scrub interval that "
                "saves a shaky drive wastes disk I/O on healthy ones, and aggressive read hedging "
                "that saves you on flaky Wi-Fi just burns extra packets when every peer is "
                "answering in `1.5 ms`."
            ),
            analogy(
                "The Neuro-Endocrine System: Homeostasis Without Conscious Micromanagement",
                "Before you go for a jog, you don't open a settings menu to crank your heart "
                "rate from 62 to 155 beats per minute, widen your airways, and pause digestion. "
                "Your body's neuro-endocrine system senses blood oxygen, CO₂, and blood pressure "
                "continuously, nudges chemical levers, checks how you responded seconds later, "
                "and backs off immediately if anything overshoots a safe bound.\n\n"
                "S3-Hive's **`s3-fly-cortex`** crate builds this exact self-balancing loop in "
                "under 450 lines of deterministic, zero-dependency Rust. Every `12 seconds`, "
                "`AiCortex::evolve_step` checks live cluster vitals, grades the last tweak on a "
                "multi-objective scorecard, rolls back right away if fitness slipped, updates "
                "its UCB1 bandit beliefs, and makes one targeted mutation to the cluster's live "
                "DNA.",
            ),
            h2("The OrganismGenome: S3-Hive's Mutable Operational DNA"),
            p(
                "Instead of burying you under fifty tangled flags, "
                "`crates/s3-fly-cortex/src/lib.rs` distills runtime behavior into six clean, "
                "independent genes inside `OrganismGenome`. Every gene plugs straight into a "
                "live dial inside `HiveOrganism`, taking effect instantly with zero restarts and "
                "zero dropped connections:"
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
                "Every 12 seconds, `HiveOrganism::evolve_cortex()` packs the state of the swarm "
                "into an `OrganismMetrics` snapshot with ten concrete readings: `p50_latency_ms`, "
                "`p99_latency_ms`, `cache_hit_rate`, `durability_nines`, `availability_nines`, "
                "`alive_nodes`, `total_nodes`, `degraded_shards`, `bit_rot_events`, and "
                "`total_requests`."
            ),
            p(
                "You might also notice an `llm_advisor_configured` boolean on `CortexStatus` "
                "(flipped on when `S3_FLY_AI_ENDPOINT` is set for optional external advisory "
                "reports). Crucially, S3-Hive's actual closed-loop tuner *never* waits on a "
                "cloud LLM or risks hallucinated settings. Every live control decision runs "
                "locally in pure Rust in under `10 microseconds`."
            ),
            h2("The Multi-Objective Composite Fitness Equation"),
            p(
                "Before a cluster can tune itself, you have to tell it what \"better\" actually "
                "means. Think of grading a road trip: if you only scored arrival speed, you'd "
                "floor the gas pedal and ignore fuel and safety. In storage, chasing speed alone "
                "would turn off erasure coding and skip scrubs, while chasing durability alone "
                "would pick `RS(2, 8)` and thrash every drive nonstop."
            ),
            p(
                "`AiCortex::evaluate_fitness` balances all five priorities into one clean "
                "**composite fitness score `F ∈ [0.0, 1.0]`**:"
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
                "Every weight and curve in `evaluate_fitness` reflects a practical engineering "
                "trade-off:"
            ),
            bullets([
                "**Durability First, Then Saturate (`0.35 · D`)**: Durability gets the biggest "
                "slice (`35%`) because lost data can't be undone. Capping `D` at `1.0` once "
                "`durability_nines >= 11.0` keeps the Cortex from burning extra disks chasing "
                "20 nines when latency or cache hit rate actually needs attention.",
                "**Four-Nines Availability Floor (`0.20 · A`)**: Tops out cleanly at `4.0 nines` "
                "(99.99% read quorum uptime), rewarding multi-device diversity without hoarding "
                "unnecessary copies.",
                "**Exponential Tail-Latency Sensitivity (`0.25 · L`, `τ = 40 ms`)**: Why use "
                "`exp(−p99 / 40.0)` instead of a straight-line penalty? Check the numbers: at "
                "`p99 = 2.0 ms`, `L = 0.951`; at `6.5 ms`, `L = 0.850`; at `15 ms`, `L = 0.687`; "
                "at `26 ms`, `L = 0.522`; at `40 ms`, `L = 1/e ≈ 0.368`; and at a `200 ms` stall, "
                "`L = 0.0067`! An exponential curve stays smooth everywhere, stays neatly inside "
                "`(0, 1]`, and puts its steepest slope right in the `4 to 50 ms` zone humans "
                "actually feel.",
                "**L1 Cache Efficiency (`0.10 · C`)**: Rewards growing `hot_cache_mb` and "
                "tightening Viral Mitosis whenever hot files miss RAM.",
                "**Swarm Health & Speculative Bandwidth Tax (`0.10 · H`)**: Deducts `0.08` per "
                "degraded shard (capped at `0.60`), *plus* an explicit `0.015` tax per hedged "
                "fan-out slot (`hedge_cost`, capped at `0.08`). That tiny `-0.015` tax does heavy "
                "lifting: when p99 is already sitting at a crisp `2.5 ms`, trimming "
                "`hedged_read_fanout` from `3 → 2` barely nudges `L` while lifting `H` by "
                "`+0.015`, earning a real fitness reward for saving network bandwidth!",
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
            h3("Plain-English Intuition: A Chef Testing Tiny Recipe Tweaks With a Safety Net"),
            p(
                "\"Contextual UCB1 multi-armed bandit\" sounds like graduate-school math, yet "
                "you already know how it works if you've ever watched a great chef dial in a "
                "signature soup during a busy dinner service."
            ),
            p(
                "Suppose the chef has six small recipe tweaks on hand: add a pinch more salt, "
                "lower the simmer, toss in extra herbs, adjust the broth ratio, and so on. Each "
                "evening the dinner crowd is slightly different. If the chef only follows a rigid "
                "checklist from day one, they never learn what *this* kitchen and oven actually "
                "respond to. If they blindly stick to whichever tweak worked on their very first "
                "try, they might miss an even better flavor combo."
            ),
            p(
                "So the chef uses a smart three-part habit. First, they keep an average rating "
                "of how much diners liked each tweak so far (exploitation). Second, they give a "
                "little curiosity bonus to tweaks they haven't tried in a while, just in case "
                "tonight's ingredients behave differently (exploration). Third, they pay attention "
                "to what diners are saying right now: if three tables say the soup is lukewarm, "
                "turning up the heat gets an immediate priority boost (context)."
            ),
            p(
                "Best of all, the chef keeps a laminated card of the **highest-rated recipe so "
                "far** taped right above the stove (`champion_genome`). Whenever a tiny tweak "
                "makes customer ratings dip noticeably (more than `0.015` below the best recipe), "
                "the chef doesn't let it linger all night: on the very next batch, they toss the "
                "experiment and snap straight back to the winning recipe!"
            ),
            h3("The Exact Contextual UCB1 Formula"),
            p(
                "In `s3-fly-cortex`, those six recipe tweaks are the six variants of "
                "`MutationArm`: `IncreaseHedgeFanout`, `DecreaseHedgeFanout`, `ExpandHotCache`, "
                "`TightenMitosis`, `AccelerateScrubbing`, and `OptimizeErasureProfile`. Building "
                "on Auer, Cesa-Bianchi, and Fischer's classic 2002 UCB1 (Upper Confidence Bound) "
                "algorithm augmented with live operational context, `AiCortex::evolve_step` "
                "scores every arm `a` as the sum of three readable pieces:"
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
                "Watch how neatly those three terms fit together. First, `r̄_a` (starting at a "
                "neutral `0.5`) keeps an exact running average of each arm's reward, where "
                "`reward = clamp(0.5 + 4.0 * Δ, 0.0, 1.0)` maps zero change to `0.5`, a big "
                "`+0.125` fitness jump to `1.0`, and a `-0.125` drop to `0.0`. Second, the UCB1 "
                "exploration bonus `E(a)` gives untried arms a generous `1.2` cold-start boost "
                "so every lever gets a fair trial early, then tapers smoothly as "
                "`0.35 · √(ln(N) / n_a)` so rarely pulled levers stay in play as workloads evolve."
            ),
            p(
                "Third, `contextual_priority(a, m, g)` brings live telemetry right into the vote:"
            ),
            bullets([
                "**`AccelerateScrubbing`**: Gets a `+0.95` urgency boost whenever "
                "`degraded_shards > 0 || bit_rot_events > 0 || durability_nines < 11.5`.",
                "**`OptimizeErasureProfile`**: Gets `+0.90` whenever `recommend_profile` "
                "disagrees with the current `(k, m)` geometry (otherwise `+0.15`).",
                "**`IncreaseHedgeFanout`**: Gets `+0.85` when `p99 > 18.0 ms` (otherwise `-0.10`).",
                "**`ExpandHotCache`**: Gets `+0.75` when `cache_hit_rate < 0.70`.",
                "**`TightenMitosis`**: Gets `+0.55` when `total_requests > 20 && cache_hit_rate < 0.85`.",
                "**`DecreaseHedgeFanout`**: Gets `+0.45` only when `p99 < 4.0 ms && fanout > 1` "
                "(otherwise `-0.25`).",
            ]),
            h3("Worked Numerical Walkthrough: Generation 12 to Generation 13"),
            p(
                "Let's work through one real tick by hand with exact numbers so nothing feels "
                "like magic. Suppose our 10-node cluster hits Generation 12 (`N = 12` total prior "
                "pulls, so `ln(12) = 2.4849`) with `RS(6, 4)` already optimal (`14.8` nines "
                "durability, `6.2` nines availability, `0` degraded shards, `0` bit-rot events), "
                "`hedged_read_fanout = 2`, `hot_cache_mb = 64`, `mitosis_access_threshold = 5`, "
                "`scrub_interval_secs = 15`, `total_requests = 420`, and `cache_hit_rate = 0.62`. "
                "Then two laptops wander onto busy Wi-Fi, pushing `p99_latency_ms` up to "
                "`26.0 ms`."
            ),
            p(
                "First, `evaluate_fitness` grades the current cluster: `D = 1.000`, `A = 1.000`, "
                "`L = exp(−26.0 / 40.0) = 0.5220`, `C = 0.620`, and `H = 1.0 − 0.0 − (2 × 0.015) "
                "= 0.970`. Putting all five together gives `F_12 = 0.35(1.0) + 0.20(1.0) + "
                "0.25(0.5220) + 0.10(0.620) + 0.10(0.970) = 0.8395`. Next, the Cortex scores "
                "`UCB_ctx(a)` across all six arms:"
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
                "`IncreaseHedgeFanout` wins cleanly at `1.8485` and bumps `hedged_read_fanout` "
                "from `2 → 3`. Twelve seconds later at Generation 13, that extra speculative "
                "shard slices right past the Wi-Fi stragglers, dropping `p99_latency_ms` from "
                "`26.0 ms` all the way down to `6.5 ms`!"
            ),
            p(
                "Now watch the scorecard update: `L` jumps from `0.5220` to "
                "`exp(−6.5 / 40.0) = 0.8500`, `H` dips slightly from `0.970` to `0.955` (paying "
                "the `-0.015` extra hedge tax), and total fitness climbs from `0.8395` to "
                "**`0.9200`** (`Δ = +0.0805`). The Cortex calculates `reward = 0.5 + 4.0 × "
                "0.0805 = 0.8220`, updates `IncreaseHedgeFanout`'s mean reward from `0.68` to "
                "`0.68 + (0.8220 − 0.68) / 4 = 0.7155`, promotes this new DNA to "
                "`champion_genome` (`best_fitness = 0.9200`), and moves on to tackle the next "
                "bottleneck (`ExpandHotCache`) in Generation 14!"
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
            // Fitness regressed: roll back to champion DNA!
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
                "Ask any seasoned Site Reliability Engineer why they get nervous around "
                "\"autonomous AI self-tuning\" in storage, and they'll give you a two-word "
                "answer: **blast radius**. Exploring means trying tweaks whose outcome isn't "
                "guaranteed. If an optimizer tightens scrubbing or drops hedged fan-out right as "
                "a heavy upload hits the LAN, a sloppy tuner could leave users suffering for ten "
                "minutes while it slowly figures out its mistake."
            ),
            p(
                "`AiCortex` keeps blast radius tiny with a hard **Champion-Genome SLA Ratchet** "
                "(right inside `AiCortex::evolve_step`, Listing 12-2). Alongside `active_genome`, "
                "the Cortex keeps `champion_genome` and `best_fitness` (our chef's laminated "
                "best recipe verified in live traffic). At the start of every generation, if:"
            ),
            eq(
                "<i>F</i><sub>current</sub> + 0.015 &lt; <i>F</i><sub>best</sub> &nbsp;&rArr;&nbsp; <i>active_genome</i> &larr; <i>champion_genome</i>",
                "Automatic SLA rollback invariant: any mutation causing a fitness drop exceeding the "
                "0.015 measurement-jitter deadband is reverted immediately on the next 12-second tick.",
            ),
            p(
                "Suppose in Generation 14 an exploratory trim of `hedged_read_fanout` (or a "
                "sudden scrub burst) pushes `p99_latency_ms` up to `45.0 ms`. `L` drops to "
                "`0.3247`, dragging `F_current` down to `0.7917`, a `-0.1283` fall from "
                "`best_fitness = 0.9200` (almost nine times deeper than the `0.015` margin)."
            ),
            p(
                "On the very next tick, `evolve_step` (1) assigns a low reward (`0.00`) to the "
                "offending arm so UCB1 remembers the mistake, (2) restores `active_genome = "
                "champion_genome.clone()`, (3) increments `rollbacks`, and (4) emits "
                "`OrganismEventKind::CortexRollback` so you can inspect the exact before/after "
                "trace in the Desktop UI and `/_fly/status`."
            ),
            fig(
                "assets/charts/chart_04_cortex_evolution.png",
                "Figure 12-1: UCB1 Cortex composite fitness progression across 25 evolutionary generations with two automatic SLA rollbacks.",
                "wide",
            ),
            p(
                "Figure 12-1 shows this ratchet at work across 25 consecutive 12-second "
                "generations (`5 minutes` of live autonomous tuning). Fitness climbs steadily "
                "from `0.74` at startup to `0.88` by Generation 6. At **Generation 7**, an "
                "exploratory `DecreaseHedgeFanout` runs into a Wi-Fi microburst, dropping fitness "
                "to `0.82` (`Δ = −0.060 < −0.015`)."
            ),
            p(
                "The ratchet fires immediately and snaps back to the `0.88` champion at "
                "Generation 8. Fitness climbs again to `0.935` by Generation 14, catches a "
                "second slip at **Generation 15** (`0.89`, after an overly eager scrub cadence "
                "nudges latency upward), reverts cleanly to `0.935`, and settles smoothly onto "
                "`0.964` by Generation 24."
            ),
            warning(
                "Non-Stationarity and Credit Assignment in Online Storage Bandits",
                "Online bandits on real home networks deal with a tricky question: what if "
                "someone kicks off a huge Steam game download on the exact same router right "
                "after Generation 12 made a *good* tweak, causing a brief dip and a false-alarm "
                "rollback?\n\n"
                "S3-Hive handles noisy blame cleanly in three ways: (1) the `0.015` hysteresis "
                "margin ignores routine `±1 to 2 ms` jitter; (2) the champion ratchet always "
                "errs on the side of safety (at worst, a good tweak waits a bit, whereas a bad "
                "one never sticks); and (3) because the exploration term `0.35 · √(ln N / n_a)` "
                "keeps growing with `ln N`, no arm gets permanently blacklisted by one unlucky "
                "network hiccup. Once the router calms down, the Cortex tries it again cleanly.",
            ),
            h2("The Seven Heartbeats: How the Living Organism Breathes Without Human Babysitting"),
            p(
                "Step back and look across all four chapters of Part III. Weighted HRW and hedged "
                "quorum reads (Chapter 9), live OS telemetry and Youth Migration (Chapter 10), "
                "Byzantine immunity and LEDBAT-paced Macrophages (Chapter 11), and the UCB1 AI "
                "Cortex (Chapter 12) aren't dusty maintenance scripts waiting for someone to run "
                "a cron job."
            ),
            p(
                "Think of them as the body's quiet autopilot routines running in the background "
                "while you go about your day. The instant `s3-fly-node` boots, "
                "`HiveOrganism::spawn_background_loops` (`crates/s3-fly-swarm/src/organism.rs`) "
                "launches **seven lightweight async Tokio tasks** that keep the cluster healthy, "
                "self-healing, and self-tuning around the clock:"
            ),
            table(
                "Table 12-3: S3-Hive's Seven Autonomous Background Loops (HiveOrganism::spawn_background_loops)",
                ["#", "Loop Name", "Cadence", "Core Method(s) Invoked", "Failure Mode / Goal Handled"],
                [
                    ["1", "SWIM Gossip & Group PEX/LPD Sync", "Every `2 s`", "`gossip_tick()`, `sync_all_groups()`", "Fast peer liveness (`Alive → Suspect → Dead`), EWMA RTT, Merkle-delta catalog sync"],
                    ["2", "Macrophage Bit-Rot Scrubber & Healer", "Dynamic `5 to 60 s` (`scrub_interval_secs`)", "`heal_swarm()`", "Silent BLAKE3 bit-rot neutralization, RS regeneration, co-location repair, LEDBAT pacing"],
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
                "Pause for a second and trace how all seven loops connect into one closed "
                "feedback chain. Loop #7 notices that a 4.2-year-old MacBook's disk just crossed "
                "`91%` full (or its SMART wear hit `78%`) → `health_weight()` drops → weighted "
                "HRW steers new writes onto the M4 Mac Studio and NAS → Loop #6 gently evacuates "
                "existing shards off the aging laptop under LEDBAT pacing → Loop #1 refreshes "
                "EWMA RTT and pheromone scores every 2 seconds so hedged reads sail right past "
                "sleeping machines in `3.4 ms` → Loop #2 catches and rebuilds silent bit-rot "
                "before a second fault can stack on top → and Loop #3 continuously tunes "
                "fan-out, RAM cache, mitosis threshold, scrub cadence, and erasure shape while "
                "protecting every tweak with an automatic SLA rollback ratchet."
            ),
            h2("Quick Recap"),
            p(
                "Here's how S3-Hive tunes itself in production without making you babysit config "
                "files:"
            ),
            bullets([
                "**`OrganismGenome`** packs runtime tuning into six live, restart-free dials: "
                "`hedged_read_fanout`, `hot_cache_mb`, `mitosis_access_threshold`, "
                "`scrub_interval_secs`, `rate_limit_rps`, and `recommended_profile`.",
                "**Composite fitness (`F = 0.35D + 0.20A + 0.25L + 0.10C + 0.10H`)** balances "
                "11-nines durability, 4-nines availability, exponential tail latency (`τ = 40 ms`), "
                "cache hit rate, and swarm health (including the `-0.015` hedge bandwidth tax).",
                "**Contextual UCB1** picks the highest-value mutation every `12 seconds` in under "
                "`10 microseconds` locally, blending empirical reward, exploration bonus, and "
                "live operational context.",
                "**The Champion-Genome SLA Ratchet** reverts `active_genome` straight back to "
                "`champion_genome` whenever fitness drops more than `0.015` below `best_fitness`.",
                "**Seven lightweight background Tokio loops** run gossip, Macrophage scrubbing, "
                "Cortex evolution, lifecycle reaping, LAN multicast discovery, Youth Migration "
                "with orphan GC, and folder sync plus OS telemetry continuously.",
            ]),
            note(
                "Looking Ahead to Part IV: Crossing NATs, Syncing Folders, and Operating in the Wild",
                "Now that we've mapped the organism's placement brain, hardware empathy, immune "
                "defenses, and self-tuning cortex, one big practical question remains: how do "
                "real devices scattered across apartments, coffee-shop Wi-Fi networks, and "
                "stubborn home routers find each other, punch through NATs, sync everyday local "
                "folders without losing edits, and deliver a smooth desktop and S3 experience? "
                "Part IV leaves the single-LAN lab behind and takes S3-Hive out onto the open "
                "internet.",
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
