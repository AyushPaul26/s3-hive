"""
Part II of "Designing Bio-Distributed Object Storage: Inside S3-Hive":
Zero-Knowledge Cryptography & Peer-to-Peer Swarms (Chapters 5 to 8).
"""

from book_schema import (
    h2,
    h3,
    p,
    analogy,
    clever,
    warning,
    note,
    code,
    eq,
    table,
    bullets,
    fig,
)


def chapter_5() -> dict:
    return {
        "part": 2,
        "part_title": "Zero-Knowledge Cryptography & Peer-to-Peer Swarms",
        "part_subtitle": (
            "Defense-in-depth encryption, revocable guest sharing, NAT-traversing "
            "QUIC frames, and offsite zero-knowledge cloud witnesses."
        ),
        "part_plate": "assets/plate_three_lanes.jpg",
        "number": 5,
        "title": "The Blind Courier: Three Privacy Lanes & Zero-Knowledge Vaults",
        "epigraph": (
            "Security isn't a coat of paint you brush onto a storage system after "
            "your files have already left the building. It's the boundary that "
            "decides which bytes can ever become readable, and to whom.",
            "Design Principle of S3-Hive",
        ),
        "summary": (
            "Home and studio storage swarms fall apart the moment people have to "
            "pick between sharing spare drives and keeping sensitive documents private. "
            "This chapter walks through S3-Hive's three per-file privacy lanes "
            "(Common, Private Vault, and Local Only), explains 128-bit Argon2id key "
            "derivation inside PersonalVaultKey, shows why encrypting before sharding "
            "with AES-256-GCM turns peer laptops into blind couriers, and unpacks "
            "the sealed 0o600 host keystore alongside S3-Hive's honest threat model."
        ),
        "blocks": [
            p(
                "In Part I, we taught a mismatched bunch of Macs, Linux boxes, and "
                "older desktops how to act like one dependable storage organism. "
                "We sliced each object into 4 MiB stripes, protected every stripe with "
                "Reed-Solomon `RS(6, 4)`, and spread the shards across separate "
                "failure domains using weighted Rendezvous hashing. That solved the "
                "reliability side of building your own cloud."
            ),
            p(
                "Then you invite your partner, a sibling, or a studio teammate to plug "
                "their spare hard drive into your hive, and you run straight into the "
                "human side of the problem: *trust isn't all-or-nothing*."
            ),
            p(
                "You'd love for your family's vacation videos, shared recipes, and "
                "project media to show up on every computer in the house. You definitely "
                "don't want your tax returns, passport scans, medical notes, or SSH "
                "private keys popping up in your teenager's search bar. Yet you *do* "
                "still want your teenager's mostly idle 1 TB NVMe drive to help hold "
                "backup shards of those exact files, so your own laptop dying won't "
                "wipe out your financial records."
            ),
            p(
                "And on the flip side, some files shouldn't touch the network at all. "
                "Temporary build folders, browser caches, and machine-only secrets "
                "belong strictly on one computer, even in encrypted form."
            ),
            p(
                "Most self-hosted storage tools treat privacy as an afterthought. They "
                "stash an access-control table in a central database, hide files behind "
                "an `is_private` flag in the web app, or share one cluster-wide key "
                "across every machine. Those shortcuts break down the second someone "
                "opens the disk folder on a peer device or runs a tweaked client."
            ),
            p(
                "S3-Hive takes a stricter route called **cryptographic lane isolation**. "
                "Instead of politely asking other computers not to peek, it turns "
                "fellow colony machines into *blind couriers*. They can hold, verify, "
                "and repair your private bytes without ever knowing what's inside or "
                "even what your files are named."
            ),
            analogy(
                "The Community Bulletin Board, the Diplomatic Pouch, and the Desk Drawer",
                "Picture a busy household or small design studio with three simple ways "
                "to handle paper documents.\n\n"
                "**Common** is the glass-fronted bulletin board in the hallway. "
                "Everyone in the house has a copy of the hallway key. Anyone can read "
                "every pinned photo, search through the folders, or pin up new snapshots "
                "for the group. You can even hand a weekend visitor a temporary guest "
                "badge to look at the board.\n\n"
                "**Private Vault** is a tamper-proof diplomatic pouch sealed with your "
                "personal lock and a secret code that lives only in your head. You tear "
                "copies of the sealed pouch into ten coded pieces and hand them to "
                "family members to tuck inside their safes. If your briefcase gets "
                "stolen, you only need six of those ten pieces to rebuild your files. "
                "Your family acts as loyal couriers: they can weigh each envelope and "
                "check that its wax seal hasn't cracked (BLAKE3), yet they can't read "
                "a single word inside, not even the label on the folder.\n\n"
                "**Local Only** is a locked desk drawer bolted to your study floor. It "
                "never leaves the room, never enters a courier's bag, and never shows "
                "up on any shared household list.",
            ),
            h2("Three Strict Per-File Storage Lanes"),
            p(
                "In S3-Hive, privacy isn't just a folder setting or a polite UI convention. "
                "It's a hard per-file rule represented by the `StorageVisibility` enum "
                "in `crates/s3-fly-core/src/types.rs`. Every bucket picks a default lane "
                "(`BucketConfig::visibility`), and every uploaded file gets its own "
                "permanent `storage_scope` lane stamped right onto its `ObjectMetadata` "
                "record."
            ),
            p(
                "Once a file lands in a lane, that boundary follows it everywhere: "
                "through encryption, peer gossip, BitTorrent group sync, folder "
                "browsing, and full-text search. Here is the exact enum straight from "
                "the core crate."
            ),
            code(
                "rust",
                "Listing 5-1: Per-object storage visibility lanes (crates/s3-fly-core/src/types.rs)",
                r"""#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize, Default)]
#[serde(rename_all = "snake_case")]
pub enum StorageVisibility {
    /// Shared within the group: encrypted with the Group Key, chunked via Reed-Solomon,
    /// browsable by all group members, and replicated across group devices.
    #[default]
    Common,
    /// Zero-Knowledge Private Vault: encrypted client-side with YOUR personal recovery key
    /// (contents & filenames are opaque to other members), yet erasure-coded shards are
    /// replicated across group peers for multi-device durability.
    PrivateVault,
    /// Strictly local to this Mac/device; never synced or replicated to remote group peers.
    LocalOnly,
}

impl StorageVisibility {
    pub fn replicates_to_group(&self) -> bool {
        matches!(self, Self::Common | Self::PrivateVault)
    }

    pub fn is_private_vault(&self) -> bool {
        matches!(self, Self::PrivateVault)
    }
}""",
            ),
            p(
                "Take a look at `replicates_to_group()` at the bottom of Listing 5-1. "
                "Notice how both `Common` and `PrivateVault` return `true`? That means "
                "your Private Vault files still get the full survival power of your "
                "colony's Reed-Solomon swarm and offsite witnesses."
            ),
            p(
                "Only `LocalOnly` returns `false`. That single boolean tells both SWIM "
                "catalog gossip (`export_gossip_catalog_filtered`) and Swarm Group "
                "`MetadataTorrent` snapshots (`GroupRegistry::slice_catalog_for_group`) "
                "to drop `LocalOnly` objects before a single byte ever reaches a "
                "network socket."
            ),
            table(
                "Table 5-1: Cryptographic and Replication Matrix Across S3-Hive's Three Privacy Lanes",
                [
                    "Property",
                    "Common",
                    "Private Vault",
                    "Local Only",
                ],
                [
                    [
                        "Encryption Key",
                        "Swarm Group epoch key (`SwarmGroup::sse_key_for_epoch`) or cluster `SseKey`",
                        "Uploader's `PersonalVaultKey` (128-bit Argon2id; never leaves owner's devices)",
                        "Local node `SseKey` (host-only)",
                    ],
                    [
                        "Filename on Wire / Peer Catalog",
                        "Plaintext S3 key (e.g. `trips/kyoto/day1.heic`)",
                        "Opaque alias `vault/<24hex>.enc` + AES-GCM `encrypted_key_b64`",
                        "Never transmitted (stripped from gossip and torrents)",
                    ],
                    [
                        "User Metadata & S3 Tags on Peers",
                        "Synced intact across group",
                        "Cleared (`user_metadata.clear()`, `tags.clear()`) before wire export",
                        "Never transmitted",
                    ],
                    [
                        "Reed-Solomon Shard Replication",
                        "Scattered across group peers + Cloud Witnesses",
                        "Scattered across group peers + Cloud Witnesses (blind ciphertext shards)",
                        "Local disk only (`replicates_to_group() == false`)",
                    ],
                    [
                        "Visible to Other Colony Bees?",
                        "Yes (browse, search, download)",
                        "No (peers count opaque shard bytes only; zero filenames or decrypt)",
                        "No",
                    ],
                    [
                        "Visible to Pollinator Guests?",
                        "Yes, if bucket in `allowed_buckets`",
                        "Never (`can_view_object` returns `false` unconditionally)",
                        "Never",
                    ],
                ],
            ),
            fig(
                "../diagrams/03-three-privacy-lanes.svg",
                "Figure 5-1: Strict cryptographic and API boundary isolation across Common, Private Vault, and Local Only storage lanes.",
                "wide",
            ),
            h3("Defense-in-Depth: Cryptographic Separation Plus ViewerContext Enforcement"),
            p(
                "Lots of distributed systems fall into an either/or trap. Some rely "
                "purely on API permission checks ('just trust the router'), while others "
                "rely purely on encryption ('let guests see every encrypted blob and "
                "watch decryption fail'). S3-Hive uses a belt-and-suspenders setup that "
                "enforces **both** layers on their own."
            ),
            p(
                "First, cryptography guarantees that a curious peer digging through its "
                "own `shards/` folder or sniffing gossip packets can't recover your "
                "private files or filenames. Second, the local node's API and Web UI "
                "check `ViewerContext::can_view_object` on every read, folder browse, "
                "search query, and byte-range request. That way, a guest using your "
                "machine's HTTP gateway can't even *list* or count your private files."
            ),
            code(
                "rust",
                "Listing 5-2: Dual-layer read boundary enforcement (types.rs & organism.rs)",
                r"""// crates/s3-fly-core/src/types.rs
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
}

// crates/s3-fly-swarm/src/organism.rs
fn enforce_viewer_read_boundary(
    &self,
    meta: &ObjectMetadata,
    viewer: &ViewerContext,
) -> Result<()> {
    if !viewer.can_view_object(meta) {
        return Err(S3FlyError::AccessDenied(match meta.storage_scope {
            StorageVisibility::PrivateVault => {
                "zero-knowledge private file: only visible & decryptable by its uploader".into()
            }
            StorageVisibility::LocalOnly => {
                "local-only file: restricted to the host device owner".into()
            }
            StorageVisibility::Common => {
                "this Pollinator Pass does not grant access to this space".into()
            }
        }));
    }
    if let Some(owner) = &meta.vault_owner_id {
        if owner != &self.vault_owner_id() {
            return Err(S3FlyError::AccessDenied(
                "zero-knowledge private vault object: owned by another member's personal key".into(),
            ));
        }
    }
    Ok(())
}""",
            ),
            p(
                "Check out that second `if` guard at the bottom of "
                "`enforce_viewer_read_boundary`. Even if the host owner (`QueenOwner`) "
                "manually runs a raw S3 `GET` against a synced `vault/<24hex>.enc` "
                "object that belongs to another family member, the node stops cold "
                "with `S3FlyError::AccessDenied`. It doesn't even touch the L1 cache "
                "or ask peers for shards."
            ),
            p(
                "And what if someone forked the code, deleted that guard, and compiled "
                "a rogue binary? It still wouldn't help them. Without the uploader's "
                "`PersonalVaultKey`, AES-256-GCM rejects the bytes the instant they "
                "try to decrypt."
            ),
            h2("Inside PersonalVaultKey: 128-Bit Phrases and Argon2id Hardening"),
            analogy(
                "Plain-English Intuition: Why 16 Random Words and a Heavy Vault Door Beat Clever Passwords",
                "If a storage app asks you to back up a master encryption key, you "
                "usually get stuck with one of two bad choices. Either it hands you a "
                "64-character jumble like `9f4a...7c1b` (good luck writing that down "
                "without a typo!), or it lets you invent a password like "
                "`FamilyCloud2026!`, which a modern graphics card can guess in seconds.\n\n"
                "Picking 16 random words from a 256-word nature list fixes the first "
                "problem. Each word packs 8 coin flips of pure randomness, so 16 words "
                "give you 128 coin flips in a phrase you can actually read aloud and "
                "copy onto paper: `acorn-agate-alder-...`.\n\n"
                "So what does **Argon2id** do? Think of a normal hash like SHA-256 as "
                "a light wooden latch that a burglar can test billions of times per "
                "second. Argon2id replaces that latch with a heavy cast-iron vault door "
                "that requires spreading out 16 megabytes of blueprints on a workbench "
                "for every single guess. For you, opening the door once when your laptop "
                "boots takes 25 milliseconds (faster than you can blink). For a burglar "
                "with a room full of GPUs trying millions of guesses at once, running "
                "out of workbench space slows their attack by more than a million times.",
            ),
            p(
                "Let's see how S3-Hive builds that exact idea in "
                "`crates/s3-fly-core/src/crypto.rs`. Instead of asking you to copy "
                "gibberish hex strings, `PersonalVaultKey::generate()` uses a curated "
                "**256-word phonetic nature vocabulary** (`VAULT_WORDS`: from `acorn`, "
                "`agate`, and `alder` all the way through `phoenix`, `pine`, `plover`, "
                "`plum`, and `pollen`)."
            ),
            p(
                "Picking 256 words isn't a random round number. Because `|V| = 256 = 2^8` "
                "matches the exact number of values in a single byte (`0` to `255`), "
                "mapping a fresh random byte from the operating system's cryptographic "
                "generator (`OsRng`) straight to `VAULT_WORDS[b as usize]` introduces "
                "**zero modulo bias**. Drawing 16 independent bytes produces a 16-word "
                "hyphenated recovery phrase with full 128-bit cryptographic entropy:"
            ),
            eq(
                "H = 16 &times; log<sub>2</sub>(256) = 16 &times; 8 = 128 bits &nbsp;&rArr;&nbsp; 2<sup>128</sup> &approx; 3.40 &times; 10<sup>38</sup> possible vaults",
                "Exact uniform entropy of PersonalVaultKey::generate() with zero rejection sampling or modulo bias.",
            ),
            h3("Why Plain SHA-256 or BLAKE3 Alone Is Dangerous for Human Input"),
            p(
                "You might wonder: if a freshly generated 16-word phrase already carries "
                "128 bits of randomness, why bother stretching it through **Argon2id** "
                "instead of calling a quick `blake3::derive_key`? The reason is simple: "
                "real humans don't always use the generated phrase."
            ),
            p(
                "`PersonalVaultKey::from_recovery_phrase` (and `GroupMagnet::from_name_and_passphrase` "
                "in Chapter 6) also has to accept older 8-word phrases (64 bits of "
                "entropy) and custom passphrases typed by people who prefer a memorable "
                "sentence. Fast hashes like SHA-256 and BLAKE3 are built for raw speed "
                "and use almost zero memory. On an eight-GPU cracking rig, an offline "
                "attacker can test roughly `10¹¹` unsalted guesses per second: a 40-bit "
                "human passphrase cracks in **11 seconds**, and a 50-bit passphrase falls "
                "in about three hours."
            ),
            p(
                "Argon2id (the Password Hashing Competition winner, standardized in "
                "RFC 9106) turns the tables by making every guess **memory-hard**. Inside "
                "`argon2id_derive_32`, S3-Hive runs Argon2id version `0x13` (v19) with "
                "**m = 16 MiB** (`16 * 1024` KiB) of working RAM, **t = 2** passes over "
                "that memory, and **p = 1** lane, salted with 16 domain-separated bytes "
                "from `blake3::derive_key(\"s3-hive-argon2id-salt-v2\", domain_salt)`."
            ),
            p(
                "Because every parallel GPU thread now needs 16 MiB of fast DRAM all to "
                "itself, a 24 GB graphics card physically maxes out below 1,500 "
                "concurrent guesses. That slashes offline cracking speed by roughly "
                "**six to seven orders of magnitude** compared to SHA-256, while costing "
                "your MacBook less than ~25 milliseconds once at startup."
            ),
            eq(
                "K<sub>vault</sub> = Argon2id<sub>v19</sub>(P = norm(phrase),&nbsp; S = BLAKE3<sub>KDF</sub>(\"s3-hive-argon2id-salt-v2\", domain)[0..16],&nbsp; m = 16 MiB,&nbsp; t = 2,&nbsp; p = 1) &isin; {0,1}<sup>256</sup>",
                "Memory-hard stretching from recovery phrase or human passphrase to a 256-bit AES-GCM master key.",
            ),
            code(
                "rust",
                "Listing 5-3: Argon2id stretching, public owner_id, and ZeroizeOnDrop (crates/s3-fly-core/src/crypto.rs)",
                r"""/// Memory-hard Argon2id (v19, 16 MiB RAM, 2 iterations, 1 lane) key derivation
/// producing a 256-bit key resistant to offline GPU/ASIC brute-force attacks.
pub fn argon2id_derive_32(secret: &[u8], domain_salt: &[u8]) -> [u8; 32] {
    let salt_full = blake3::derive_key("s3-hive-argon2id-salt-v2", domain_salt);
    let salt = &salt_full[..16];
    let params = Params::new(16 * 1024, 2, 1, Some(32)).expect("valid Argon2id params");
    let argon2 = Argon2::new(Algorithm::Argon2id, Version::V0x13, params);
    let mut out = [0u8; 32];
    argon2
        .hash_password_into(secret, salt, &mut out)
        .expect("Argon2id derivation succeeds");
    out
}

#[derive(Clone, Zeroize, ZeroizeOnDrop)]
pub struct PersonalVaultKey {
    recovery_phrase: String,
    #[zeroize(skip)]
    owner_id: String,
    sse_key: SseKey,
}

impl PersonalVaultKey {
    pub fn generate() -> Self {
        let mut raw = [0u8; 16];
        OsRng.fill_bytes(&mut raw);
        let words: Vec<&str> = raw.iter().map(|b| VAULT_WORDS[*b as usize]).collect();
        Self::from_recovery_phrase(&words.join("-"))
    }

    pub fn from_recovery_phrase(phrase: &str) -> Self {
        let normalized = phrase
            .trim()
            .to_ascii_lowercase()
            .split(|c: char| c.is_whitespace() || c == '-')
            .filter(|w| !w.is_empty())
            .collect::<Vec<_>>()
            .join("-");
        let stretched = argon2id_derive_32(
            normalized.as_bytes(),
            b"s3hive-personal-vault-argon2id-v2",
        );
        let sse_key = SseKey::from_raw_bytes(stretched);
        let pub_fp = blake3::derive_key("s3hive-vault-owner-id-v2", &stretched);
        let owner_id = format!("vault-{}", hex::encode(&pub_fp[..8]));
        Self {
            recovery_phrase: normalized,
            owner_id,
            sse_key,
        }
    }
}""",
            ),
            clever(
                "Three Subtle Details Hidden Inside PersonalVaultKey",
                "1. **Whitespace and Case Forgiveness**: Imagine you're stressed out "
                "restoring your files onto a brand-new Mac from a handwritten paper "
                "backup. You might type spaces instead of hyphens, extra spaces, or "
                "capital letters (`Acorn  Agate-Alder`). `from_recovery_phrase` splits "
                "on both whitespace and `'-'`, lowercases everything, and rejoins with "
                "clean hyphens before Argon2id ever runs.\n\n"
                "2. **One-Way Public Owner Fingerprint (`vault-<16hex>`)**: Your MacBook "
                "Pro and your Mac Studio need to recognize which synced vault files "
                "belong to *you* while ignoring your spouse's vault files. S3-Hive "
                "derives `owner_id` through a one-way domain-separated function "
                "(`\"s3hive-vault-owner-id-v2\"`) over the stretched key, keeping 8 "
                "bytes (16 hex characters) prefixed with `vault-`. Sharing `owner_id` "
                "in group metadata leaks zero bits of `sse_key`.\n\n"
                "3. **Automatic RAM Scrubbing (`ZeroizeOnDrop`)**: `SseKey`, "
                "`PeerAuthKey`, and `PersonalVaultKey` all derive `Zeroize` and "
                "`ZeroizeOnDrop` from the `zeroize` crate. When a key goes out of scope "
                "or gets replaced, volatile writes wipe `recovery_phrase` and `key_bytes` "
                "to zeroes so secrets don't sit around in freed RAM or swap files. "
                "Notice `#[zeroize(skip)]` on `owner_id`: it explicitly marks which "
                "field is public metadata and which fields are secrets.",
            ),
            fig(
                "../diagrams/04-crypto-key-hierarchy.svg",
                "Figure 5-2: S3-Hive v2 cryptographic key hierarchy, from 16-word Argon2id derivation to per-stripe AES-256-GCM AEAD and sealed host keystores.",
                "wide",
            ),
            h2("Encrypt-Before-Sharding AEAD & Metadata Opacity"),
            analogy(
                "Plain-English Intuition: The Sealed Luggage Trunk, the One-Time Sticker, and the Welded Address Label",
                "Before we look at the encryption code, let's translate four scary-sounding "
                "cryptography terms into plain English.\n\n"
                "**1. Encrypt-Before-Sharding (The Sealed Trunk)**: Suppose you want a "
                "hotel concierge to help watch and repair a heavy luggage trunk without "
                "ever seeing what's packed inside. If you hand them loose clothes and "
                "let them lock each bag themselves, they'd need your key to help repack "
                "a torn bag. Instead, you lock the entire trunk *first*, then break the "
                "locked trunk into ten puzzle pieces. Now the concierge can check every "
                "piece and rebuild a missing piece if one breaks, without ever holding "
                "your luggage key.\n\n"
                "**2. AEAD (Authenticated Encryption with Associated Data)**: Regular "
                "encryption scrambles your data so nobody can read it, yet it doesn't "
                "always catch sneaky tampering. AEAD scrambles the bytes *and* snaps a "
                "tamper-proof wax seal (a 128-bit authentication tag) over the box. "
                "Flip even one bit, and the seal shatters during decryption.\n\n"
                "**3. Nonce (Number Used Once)**: A fresh 96-bit random sticker number "
                "stamped onto every single 4 MiB stripe. Even if two chunks of a movie "
                "are pure black silence, giving each chunk its own random nonce ensures "
                "their encrypted blocks look completely unrelated.\n\n"
                "**4. AAD (Associated Authenticated Data)**: Think of AAD as the "
                "readable shipping label (`bucket/file/version#stripe=0`) chemically "
                "welded onto the wax seal. The label itself isn't encrypted, yet if a "
                "sneaky peer peels Box #0's contents out of your 2025 tax return and "
                "slips them into your 2026 tax return, the welded label won't match "
                "and the seal immediately breaks.",
            ),
            p(
                "That ordering choice is one of the biggest design wins in S3-Hive. "
                "Should a storage engine **shard first and encrypt each shard**, or "
                "**encrypt each 4 MiB stripe first and Reed-Solomon shard the ciphertext**? "
                "S3-Hive always chooses **encrypt-before-sharding**."
            ),
            p(
                "Think about what breaks under shard-then-encrypt when a peer runs "
                "Macrophage self-healing (Chapter 9). If each individual shard wore its "
                "own encryption shell around plaintext Reed-Solomon fragments, a helper "
                "node couldn't rebuild a missing parity shard without holding your "
                "decryption key! When S3-Hive runs AES-256-GCM on the 4 MiB stripe first "
                "and then calls `erasure::encode(profile, &payload_to_encode)` on the "
                "resulting ciphertext, three huge perks drop right into our lap:"
            ),
            bullets(
                [
                    "**Zero-Knowledge Blind Healing**: Every shard sitting on every peer "
                    "is just math (a GF(2⁸) linear combination) performed over ciphertext. "
                    "Any computer in your hive can check a shard's BLAKE3 hash, spot "
                    "bit-rot, fetch `k` healthy ciphertext shards, run `erasure::decode` "
                    "to rebuild a missing shard, and copy it to a fresh disk, all "
                    "*without ever holding your vault key*.",
                    "**Confidentiality Even Under Total Theft**: Even if an attacker steals "
                    "all `k + m` shards from every laptop in your house, all they reconstruct "
                    "is authenticated AES-256-GCM ciphertext. Without your 256-bit key, it "
                    "looks indistinguishable from static noise.",
                    "**O(1) Independent Stripe Verification**: Because each 4 MiB stripe "
                    "gets its own fresh 96-bit `OsRng` nonce and 128-bit GCM tag, an HTTP "
                    "`206 Partial Content` seek into the middle of a 10 GB movie can decrypt "
                    "and verify that single 4 MiB slice without touching the rest of the file.",
                ]
            ),
            h3("Binding Stripes Against Cross-Object and Reordering Attacks via AAD"),
            p(
                "Without Associated Authenticated Data (AAD), a sneaky peer doesn't "
                "even have to crack AES to mess with your files. They could launch a "
                "**cut-and-paste swap**: replacing Stripe 0 of `taxes/2026.pdf` with "
                "Stripe 0 of `taxes/2025.pdf`, or swapping Stripe 3 into Stripe 1 of "
                "the same video. Since both stripes were validly encrypted under the "
                "same key, plain GCM without AAD would happily decrypt the scrambled "
                "result!"
            ),
            p(
                "S3-Hive blocks cross-file, cross-bucket, cross-version, and stripe-swap "
                "attacks by binding every stripe's AES-256-GCM tag to an exact AAD "
                "string built inside `HiveOrganism::encode_and_scatter_stripe` "
                "(`crates/s3-fly-swarm/src/organism.rs`):"
            ),
            code(
                "rust",
                "Listing 5-4: Per-stripe AES-256-GCM encrypt-before-sharding with exact AAD (organism.rs)",
                r"""// crates/s3-fly-swarm/src/organism.rs (lines 1305-1317)
let plaintext_len = plaintext_chunk.len();
let aad = format!("{bucket}/{key}/{version_id}#s={stripe_index}");

let (sse_nonce, encoded) = tokio::task::spawn_blocking(move || {
    let (payload_to_encode, sse_nonce) = if enc_enabled {
        let (ct, nonce) = sse_key.encrypt(aad.as_bytes(), &plaintext_chunk)?;
        (ct, Some(nonce))
    } else {
        (plaintext_chunk, None)
    };
    let encoded = erasure::encode(profile, &payload_to_encode)?;
    Ok::<_, S3FlyError>((sse_nonce, encoded))
})
.await
.map_err(|e| S3FlyError::Internal(format!("stripe encoding task failed: {e}")))??;""",
            ),
            p(
                "When you read the file back (`decode_single_stripe`), S3-Hive runs the "
                "exact process in reverse. First it verifies every shard's BLAKE3 hash "
                "and rebuilds the stripe ciphertext with Reed-Solomon. Then it resolves "
                "the readable filename (`resolved_key`), rebuilds the exact AAD "
                "`format!(\"{}/{}/{}#s={}\", meta.bucket, resolved_key, meta.version_id, "
                "stripe.index)`, and calls `key_c.decrypt(aad.as_bytes(), &outcome.data, nonce)`. "
                "If anyone altered a single letter of the bucket name, path, version ID, "
                "or stripe index in the synced catalog, GCM rejects the tag and aborts."
            ),
            h3("Hiding Filenames: Opaque Peer Aliases and Encrypted Key Envelopes"),
            p(
                "Encrypting file contents alone leaves a giant privacy hole. If your "
                "sibling's laptop sees a synced catalog entry called "
                "`oncology/biopsy-results-2026.pdf` or `divorce-attorney/retainer.docx`, "
                "the filename itself already gave away the secret even if the PDF bytes "
                "are locked tight."
            ),
            p(
                "To close that leak, S3-Hive encrypts **the filename itself** on every "
                "`PrivateVault` upload. Before any metadata ever leaves your machine, "
                "S3-Hive swaps the real path for a meaningless alias."
            ),
            code(
                "rust",
                "Listing 5-5: Encrypting vault filenames and computing opaque peer aliases (crypto.rs)",
                r"""/// Encrypt a plaintext object key so peer devices never learn filenames inside a Private Vault.
pub fn encrypt_key(&self, bucket: &str, key: &str) -> Result<(String, String)> {
    let aad = format!("vault-key:{}:{bucket}", self.owner_id);
    let (ct, nonce) = self.sse_key.encrypt(aad.as_bytes(), key.as_bytes())?;
    Ok((B64.encode(ct), nonce))
}

/// Decrypt an encrypted vault filename back to the readable path.
pub fn decrypt_key(&self, bucket: &str, cipher_b64: &str, nonce_b64: &str) -> Result<String> {
    let aad = format!("vault-key:{}:{bucket}", self.owner_id);
    let raw = B64
        .decode(cipher_b64)
        .map_err(|e| S3FlyError::Crypto(format!("invalid vault key b64: {e}")))?;
    let pt = self.sse_key.decrypt(aad.as_bytes(), &raw, nonce_b64)?;
    String::from_utf8(pt).map_err(|e| S3FlyError::Crypto(format!("vault key utf8: {e}")))
}

/// Compute an opaque storage alias safe to expose to untrusted group peers.
pub fn opaque_key_alias(&self, bucket: &str, key: &str) -> String {
    let mut h = blake3::Hasher::new();
    h.update(b"s3fly-opaque-alias-v1::");
    h.update(self.owner_id.as_bytes());
    h.update(b"::");
    h.update(bucket.as_bytes());
    h.update(b"::");
    h.update(key.as_bytes());
    format!("vault/{}.enc", &h.finalize().to_hex()[..24])
}""",
            ),
            p(
                "Let's trace what happens step by step when you drop "
                "`taxes/2026-return.pdf` into your Private Vault on your MacBook Pro, "
                "and it syncs to both your Mac Studio (which has your same recovery "
                "phrase) and your sibling's laptop (which holds *their* own phrase, not "
                "yours):"
            ),
            bullets(
                [
                    "**At Upload (`put_object_scoped`)**: Your MacBook encrypts the path "
                    "`\"taxes/2026-return.pdf\"` with `PersonalVaultKey::encrypt_key`. It "
                    "saves `encrypted_key_b64`, `encrypted_key_nonce`, and your public "
                    "`vault_owner_id` (`vault-8a1c...`) onto `ObjectMetadata`. Each 4 MiB "
                    "stripe is encrypted with your vault key using the real filename inside "
                    "the AAD, then Reed-Solomon encoded and scattered.",
                    "**At Wire Export (`export_gossip_catalog_filtered` / `slice_catalog_for_group`)**: "
                    "Right before serializing the catalog for gossip or a `MetadataTorrent`, "
                    "S3-Hive replaces `cloned.key` with the opaque alias "
                    "`vault/7b9e41d0a3c2f81904b6e12a.enc` and wipes `cloned.user_metadata.clear()` "
                    "and `cloned.tags.clear()`. No real filename, folder name, tag, or "
                    "custom S3 header ever hits the wire.",
                    "**On Your Sibling's Laptop**: Their machine happily stores the opaque "
                    "record and hosts encrypted shards. In their Web UI and Desktop App, "
                    "`ViewerContext::can_view_object` returns `false`, so they never see "
                    "the file. All they see is a total counter (`peer_vault_shards`, "
                    "`peer_vault_bytes`) showing how much space they're generously "
                    "contributing to fellow colony vaults.",
                    "**On Your Own Mac Studio**: When your second machine receives the "
                    "exact same `vault/7b9e...enc` record, `resolve_readable_key` checks "
                    "`meta.vault_owner_id == Some(vault.owner_id())`. Because it matches, "
                    "your Mac Studio calls `vault.decrypt_key(bucket, ct_b64, nonce)` to "
                    "recover `taxes/2026-return.pdf`, rebuilds the matching stripe AAD, "
                    "and puts the file right back into your Private Vault folder tree.",
                ]
            ),
            h2("The Sealed 0o600 Local Keystore"),
            p(
                "Strong wire encryption won't save you if your computer leaves its "
                "master keys sitting on the kitchen counter in plain text. Every "
                "S3-Hive node saves three sensitive secrets inside its `data_dir`: "
                "`vault.phrase` (your 16-word Personal Vault phrase), `iroh.key` (your "
                "permanent Ed25519 P2P identity), and `witnesses.json` (your offsite "
                "Cloud Witness S3 keys)."
            ),
            p(
                "Think of the local keystore like putting your spare house keys in a "
                "small locked wall safe inside your apartment. Early builds wrote those "
                "three files as plain UTF-8 text. That meant a careless `tar` backup of "
                "`~/.s3-hive`, a loose `umask`, or another user account on a shared "
                "Linux box could scoop up all three secrets at once."
            ),
            p(
                "S3-Hive v2 wraps all three files in an authenticated, machine-bound "
                "envelope (`S3HIVE-SEALED-V2:<nonce_b64>:<ciphertext_b64>`) handled by "
                "`seal_secret_file` and `unseal_secret_file` in "
                "`crates/s3-fly-core/src/crypto.rs`. On first launch, "
                "`local_keystore_sealing_key` creates a random 32-byte `.keystore.salt` "
                "file locked to POSIX `0o600` (owner read/write only). It then hashes "
                "`\"s3hive-local-keystore-v2::\" || salt_bytes || USER || HOSTNAME` "
                "with BLAKE3 to derive a 256-bit AES-256-GCM sealing key."
            ),
            p(
                "Every sealed file also carries its own label-specific AAD "
                "(`\"s3hive-keystore:personal-vault\"`, `\"s3hive-keystore:iroh-ed25519\"`, "
                "and `\"s3hive-keystore:s3-witnesses\"`), so nobody can swap one sealed "
                "file for another."
            ),
            code(
                "rust",
                "Listing 5-6: Atomic 0o600 sealed keystore with transparent legacy migration (crypto.rs)",
                r"""const SEALED_PREFIX: &str = "S3HIVE-SEALED-V2:";

pub fn seal_secret_file(data_dir: &Path, path: &Path, label: &str, plaintext: &str) -> Result<()> {
    let key = local_keystore_sealing_key(data_dir)?;
    let aad = format!("s3hive-keystore:{label}");
    let (ct, nonce) = key.encrypt(aad.as_bytes(), plaintext.as_bytes())?;
    let payload = format!("{SEALED_PREFIX}{nonce}:{}", B64.encode(ct));
    if let Some(parent) = path.parent() {
        std::fs::create_dir_all(parent)?;
    }
    let tmp = path.with_extension("seal.tmp");
    std::fs::write(&tmp, payload.as_bytes())?;
    enforce_private_file_perms(&tmp);
    std::fs::rename(&tmp, path)?;
    enforce_private_file_perms(path);
    Ok(())
}

pub fn unseal_secret_file(data_dir: &Path, path: &Path, label: &str) -> Result<Option<String>> {
    if !path.exists() {
        return Ok(None);
    }
    let raw = std::fs::read_to_string(path)?;
    let trimmed = raw.trim();
    if trimmed.is_empty() {
        return Ok(None);
    }
    if let Some(rest) = trimmed.strip_prefix(SEALED_PREFIX) {
        let Some((nonce, ct_b64)) = rest.split_once(':') else {
            return Err(S3FlyError::Crypto("corrupt sealed keystore entry".into()));
        };
        let ct = B64.decode(ct_b64)
            .map_err(|e| S3FlyError::Crypto(format!("invalid keystore b64: {e}")))?;
        let key = local_keystore_sealing_key(data_dir)?;
        let aad = format!("s3hive-keystore:{label}");
        let pt = key.decrypt(aad.as_bytes(), &ct, nonce)?;
        let text = String::from_utf8(pt)
            .map_err(|e| S3FlyError::Crypto(format!("invalid keystore utf8: {e}")))?;
        return Ok(Some(text));
    }
    // Transparent migration from legacy plaintext key file -> AES-256-GCM sealed + 0600 perms
    let legacy = trimmed.to_string();
    let _ = seal_secret_file(data_dir, path, label, &legacy);
    Ok(Some(legacy))
}""",
            ),
            p(
                "Look closely at the write order inside `seal_secret_file`. First it "
                "writes the encrypted payload to `path.with_extension(\"seal.tmp\")` and "
                "immediately locks permissions with `enforce_private_file_perms(&tmp)` "
                "(`chmod 0600`). Only then does it atomically swap the file into place "
                "via `std::fs::rename` and re-check `0o600` on the final inode."
            ),
            p(
                "That tiny bit of extra care buys you two things: a sudden power outage "
                "mid-write never leaves a half-written key file, and there isn't even a "
                "millisecond where the destination file sits around world-readable. Plus, "
                "if you upgrade an older S3-Hive node in place, `unseal_secret_file` "
                "spots the missing `S3HIVE-SEALED-V2:` prefix and quietly upgrades the "
                "old plaintext file into a sealed `0o600` envelope on first boot."
            ),
            h2("Honest Security Boundaries: What S3-Hive Protects (and What It Does Not)"),
            p(
                "Whenever a storage product boasts about 'military-grade unhackable "
                "security', run the other way. Good engineering means being blunt about "
                "which attackers your design actually stops and which ones sit outside "
                "its walls. Table 5-2 lays out S3-Hive's threat model in plain sight."
            ),
            table(
                "Table 5-2: S3-Hive Cryptographic Threat Model and Security Boundaries",
                [
                    "Adversary / Threat Scenario",
                    "Status",
                    "Defense Mechanism & Rationale",
                ],
                [
                    [
                        "Curious or compromised peer node hosting Private Vault shards",
                        "Defeated",
                        "Encrypt-before-sharding AES-256-GCM + `PersonalVaultKey` never leaves owner; filenames replaced by `vault/<24hex>.enc`; user metadata & tags stripped.",
                    ],
                    [
                        "Malicious S3 Cloud Witness provider (AWS, B2, R2, rogue VPS)",
                        "Defeated",
                        "Witness receives only opaque `.shard` blobs (`is_gossip_peer() == false`), zero filenames, zero keys, and fewer than `k` shards alone.",
                    ],
                    [
                        "Passive network eavesdropper on coffee-shop Wi-Fi or ISP",
                        "Defeated",
                        "`iroh` QUIC enforces mutual Ed25519 TLS 1.3 encryption; shards are already AES-256-GCM ciphertext; LAN HTTP RPCs require keyed-BLAKE3 `X-Hive-Auth` MACs.",
                    ],
                    [
                        "Byzantine peer serving corrupted or swapped shards",
                        "Defeated",
                        "Every shard verified against BLAKE3 content hash before RS decode; every stripe verified against AES-256-GCM tag + `{bucket}/{key}/{version_id}#s={idx}` AAD.",
                    ],
                    [
                        "Pollinator guest attempting to probe Private Vault or Local files",
                        "Defeated",
                        "Strict `ViewerContext::can_view_object` enforcement in S3 API, Web UI Browse, and Search, backed by missing vault key material.",
                    ],
                    [
                        "Offline GPU brute-force against human group or vault passphrases",
                        "Hardened",
                        "128-bit 16-word CSPRNG phrases + Argon2id (`16 MiB, t=2, p=1`) memory-hard KDF.",
                    ],
                    [
                        "Compromised local OS or root malware on an *unlocked* owner device",
                        "Out of Scope",
                        "An attacker with root shell on your unlocked Mac can read live process RAM or `.keystore.salt` alongside `vault.phrase`; full-disk encryption (FileVault/LUKS) and OS hygiene remain essential.",
                    ],
                    [
                        "Global passive traffic-analysis adversary (correlating upload sizes/timings)",
                        "Out of Scope",
                        "S3-Hive is a high-throughput family/team storage swarm, not a constant-rate anonymity mixnet like Tor; object sizes and shard counts are visible to peers hosting them.",
                    ],
                ],
            ),
            warning(
                "Why Machine-Bound Sealing Is Not a Substitute for OS Disk Encryption",
                "You might ask why `local_keystore_sealing_key` combines `.keystore.salt` "
                "with `USER` and `HOSTNAME` instead of prompting you for a password every "
                "time the daemon starts. The answer is practical: S3-Hive is a background "
                "storage service that needs to boot right back up after a power outage so "
                "your colony keeps serving reads and healing shards.\n\n"
                "Sealing files with `0o600` stops casual credential leaks, accidental "
                "backups that copy `vault.phrase` without `.keystore.salt`, and snooping "
                "by other non-root users on the same machine. It does **not** stop root "
                "malware running live on your unlocked laptop. Always pair S3-Hive with "
                "macOS FileVault or Linux LUKS, and write your 16-word vault phrase onto "
                "physical paper stored offline.",
            ),
            h2("Quick Recap"),
            bullets(
                [
                    "**Three lanes, enforced at every layer**: `Common` shares files across "
                    "your group, `PrivateVault` encrypts both contents and filenames with "
                    "your personal key while still spreading shards for backup, and "
                    "`LocalOnly` never leaves your drive.",
                    "**Human-friendly 128-bit vault keys**: `PersonalVaultKey` maps 16 "
                    "random `OsRng` bytes to 256 nature words (`VAULT_WORDS`) with zero "
                    "bias, stretches input through memory-hard Argon2id (`16 MiB, t=2, p=1`), "
                    "and wipes secrets from RAM via `ZeroizeOnDrop`.",
                    "**Encrypt before sharding**: Encrypting each 4 MiB stripe with "
                    "AES-256-GCM (fresh 96-bit nonce + context-bound AAD) *before* "
                    "Reed-Solomon encoding lets peers verify and heal your shards blind, "
                    "while `vault/<24hex>.enc` aliases keep filenames secret.",
                    "**Locked down on local disk**: `vault.phrase`, `iroh.key`, and "
                    "`witnesses.json` are atomically sealed into `S3HIVE-SEALED-V2:` "
                    "`0o600` files, backed by full-disk encryption and an honest threat model.",
                ]
            ),
            p(
                "Now that our three privacy lanes are locked down and every stripe is "
                "bound to its identity, let's tackle the next very human problem: how "
                "devices find each other and join an encrypted Swarm Group with zero "
                "central servers, how to lend friends a temporary guest pass, and how to "
                "slam the door shut if a laptop gets stolen."
            ),
        ],
    }


def chapter_6() -> dict:
    return {
        "part": 2,
        "part_title": "Zero-Knowledge Cryptography & Peer-to-Peer Swarms",
        "number": 6,
        "title": "Swarm Groups, Pollinator Guest Passes & Forward Key Rotation",
        "epigraph": (
            "The hardest problem in decentralized systems is rarely moving bytes "
            "between machines. It's onboarding real humans without building a "
            "central bureaucracy, and locking out a stolen laptop without burning "
            "down the whole house.",
            "Distributed Identity Design Note",
        ),
        "summary": (
            "Personal clouds die on the vine when adding a second laptop means "
            "running a certificate authority, editing YAML inventories, or signing up "
            "for a cloud identity broker. This chapter explores S3-Hive's "
            "BitTorrent-inspired Swarm Groups (GroupMagnet links, Argon2id passphrase "
            "groups, BEP-9 MetadataTorrent pieces, rarest-first replication, and PEX), "
            "zero-leakage keyed-BLAKE3 join proofs, revocable Pollinator Guest Passes, "
            "and forward-secret key epoch rotation when someone leaves or a laptop "
            "goes missing."
        ),
        "blocks": [
            p(
                "Think back to the last time you tried to share a self-hosted storage "
                "setup with a non-technical family member. Traditional enterprise object "
                "stores greet you with a mountain of chores: spin up an identity server, "
                "write IAM policies, mint access keys, open router ports, issue TLS "
                "certificates, and email a 40-line config file."
            ),
            p(
                "Now compare that headache to BitTorrent. Someone pastes a single "
                "`magnet:?` link into a text message, you click it, and within seconds "
                "computers on opposite sides of the planet are verifying cryptographic "
                "hashes and trading pieces."
            ),
            p(
                "S3-Hive borrows the sharpest ideas from twenty years of BitTorrent "
                "engineering: content-addressed `info_hash` verification, BEP-9 "
                "`ut_metadata` piece transfer, rarest-first piece selection, and Peer "
                "Exchange (PEX). Wrapping those mechanics in authenticated group "
                "cryptography gives us a **Swarm Group** (`SwarmGroup` in "
                "`crates/s3-fly-core/src/torrent.rs`): a private, encrypted colony of "
                "devices with zero central servers, zero cloud accounts, and zero "
                "manual IP setup."
            ),
            h2("Frictionless Onboarding: Magnet Links and Passphrase Synthesis"),
            p(
                "S3-Hive gives you two easy ways to pair devices into a Swarm Group. "
                "You can paste an **`s3fly://join?...` Magnet Invite Link**, or both "
                "people can simply type the same `(group_name, passphrase)` pair on "
                "their own screens. Either way, both paths produce the exact same "
                "`GroupMagnet` struct:"
            ),
            code(
                "text",
                "Listing 6-1: Anatomy of an S3-Hive Magnet Invite URI",
                r"""s3fly://join?
  xt=urn:s3fly:a7e91f0c4b2d8e51903a7f6c1e2b4d8a  <-- 32-hex content-derived GroupId
 &dn=Family%20Cloud                              <-- Human display name
 &sk=k9P2vQ8x...42-char-b64url...mZ1w            <-- 256-bit secret (URL-safe)
 &ir=7d3e9a...64-hex-iroh-EndpointId             <-- Global NAT-traversing QUIC peer
 &tr=http%3A%2F%2F192.168.1.10%3A9000            <-- Optional LAN HTTP tracker URL""",
            ),
            p(
                "When you create a group *without* typing a custom passphrase "
                "(`SwarmGroup::create`), S3-Hive pulls 32 pure random bytes from `OsRng` "
                "for `secret_b64`. Next, it hashes `\"s3fly-group-id::\" || secret || name` "
                "with BLAKE3 and takes the first 32 hex characters (128 bits) as the "
                "`GroupId`. Because the ID is tied straight to the secret, two unrelated "
                "families who both name their hive `\"Family Cloud\"` will never collide."
            ),
            p(
                "What if you and your sister are talking on the phone in different "
                "cities and don't want to copy-paste a long invite URI? That's where "
                "`GroupMagnet::from_name_and_passphrase` shines. It lowercases the group "
                "name, mixes it into a domain string `\"s3hive-group-passphrase-v2::{norm_name}\"`, "
                "and stretches your shared passphrase through the same memory-hard "
                "**Argon2id** KDF (`16 MiB, t=2, p=1`) we covered in Chapter 5:"
            ),
            code(
                "rust",
                "Listing 6-2: Deterministic Argon2id group derivation (crates/s3-fly-core/src/torrent.rs)",
                r"""pub fn from_name_and_passphrase(
    name: &str,
    passphrase: &str,
    iroh_peers: Vec<String>,
    trackers: Vec<String>,
) -> Self {
    let clean_name = name.trim();
    let norm_name = clean_name.to_ascii_lowercase();
    let norm_pass = passphrase.trim();
    let domain = format!("s3hive-group-passphrase-v2::{norm_name}");
    let secret = argon2id_derive_32(norm_pass.as_bytes(), domain.as_bytes());
    let secret_b64 = B64URL.encode(secret);

    let mut id_hasher = blake3::Hasher::new();
    id_hasher.update(b"s3fly-group-id::");
    id_hasher.update(&secret);
    id_hasher.update(norm_name.as_bytes());
    let group_id = id_hasher.finalize().to_hex()[..32].to_string();

    Self {
        group_id,
        display_name: if clean_name.is_empty() {
            "Swarm Group".to_string()
        } else {
            clean_name.to_string()
        },
        secret_b64,
        iroh_peers,
        trackers,
    }
}""",
            ),
            p(
                "Picture how neat that is in practice. Alice types `Family Cloud` and "
                "`golden-honey-2026` on her MacBook, while Bob types `  family cloud ` "
                "and `golden-honey-2026` on his Linux box. Both computers independently "
                "arrive at the exact same 32-hex `group_id` and 256-bit `secret_b64`. "
                "The second their machines spot each other over home Wi-Fi multicast "
                "(Chapter 7) or swap an `iroh` EndpointId, they already speak the same "
                "group encryption without ever sending the passphrase over the network."
            ),
            h2("Inside MetadataTorrent: BitTorrent BEP-9 for S3 Catalogs"),
            analogy(
                "Plain-English Intuition: The Shared Recipe Binder on Numbered Index Cards",
                "Once five computers belong to the same Swarm Group, they need a way "
                "to keep their list of buckets, filenames, and shard locations in sync "
                "without leaning on one central master server.\n\n"
                "Imagine your family shares a 500-page recipe binder. Every time "
                "someone adds one new chili recipe, you don't want to photocopy and "
                "mail all 500 pages to everyone in the family. Instead, you split the "
                "binder into uniform 16 KiB index cards, stamp every card with a "
                "tamper-proof fingerprint (its BLAKE3 hash), and compute one master "
                "fingerprint across all the cards (a Merkle root).\n\n"
                "Now when your cousin joins the group, they keep any cards they already "
                "have, grab only the missing cards from *anyone* online, and double-check "
                "every card against the master fingerprint. Better yet, everyone checks "
                "which cards have the fewest copies floating around and copies those "
                "**rarest cards first**, so no recipe ever goes extinct just because "
                "one person shuts their laptop lid.",
            ),
            p(
                "That index-card trick is S3-Hive's **Metadata Torrent** "
                "(`MetadataTorrent` in `crates/s3-fly-core/src/torrent.rs`), modeled "
                "directly after BitTorrent's BEP-9 (`ut_metadata`) extension."
            ),
            p(
                "Whenever a group-owned bucket changes (`HiveOrganism::publish_group_metadata`), "
                "S3-Hive first calls `GroupRegistry::slice_catalog_for_group`. That slicer "
                "enforces Chapter 5's three privacy lanes right at the door: it drops "
                "every `LocalOnly` bucket and object, keeps `Common` entries intact, "
                "and rewrites every `PrivateVault` key to `vault/<24hex>.enc` while "
                "clearing `user_metadata` and `tags`."
            ),
            p(
                "Next, S3-Hive serializes the sliced `CatalogSnapshot` to JSON and hands "
                "it to `build_metadata_torrent`. That function chops the byte stream into "
                "exact **16 KiB (`METADATA_PIECE_SIZE = 16 * 1024`)** pieces, the very "
                "same piece size defined by BEP-9. It computes a BLAKE3 digest for each "
                "piece and folds the ordered `piece_hashes` list into one binary BLAKE3 "
                "Merkle root called `metadata_info_hash`."
            ),
            code(
                "rust",
                "Listing 6-3: MetadataTorrent chunking, Merkle verification, and Rarest-First selection (torrent.rs)",
                r"""pub const METADATA_PIECE_SIZE: usize = 16 * 1024;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct MetadataTorrent {
    pub group_id: GroupId,
    /// Monotonic revision counter bumped whenever group metadata changes.
    pub revision: u64,
    /// BLAKE3 Merkle root over `piece_hashes` (acts as the torrent `info_hash`).
    pub metadata_info_hash: String,
    pub total_bytes: usize,
    pub piece_size: usize,
    /// Ordered BLAKE3 hashes of every 16 KiB metadata piece.
    pub piece_hashes: Vec<String>,
    pub updated_at: DateTime<Utc>,
}

pub fn assemble_metadata_torrent(
    torrent: &MetadataTorrent,
    pieces_by_hash: &BTreeMap<String, Vec<u8>>,
) -> Result<Vec<u8>> {
    let computed_root = merkle_root(&torrent.piece_hashes);
    if computed_root != torrent.metadata_info_hash {
        return Err(S3FlyError::DataCorrupted(format!(
            "group metadata info_hash mismatch: expected {}, computed {computed_root}",
            torrent.metadata_info_hash
        )));
    }
    let mut out = Vec::with_capacity(torrent.total_bytes);
    for expected_hash in &torrent.piece_hashes {
        let bytes = pieces_by_hash.get(expected_hash).ok_or_else(|| {
            S3FlyError::QuorumUnavailable(format!("missing metadata piece {expected_hash}"))
        })?;
        if blake3_hex(bytes) != *expected_hash {
            return Err(S3FlyError::DataCorrupted(format!(
                "corrupted metadata piece {expected_hash}"
            )));
        }
        out.extend_from_slice(bytes);
    }
    Ok(out)
}

pub fn rarest_first_pieces(
    all_pieces: &[String],
    devices: &BTreeMap<String, GroupDevice>,
) -> Vec<(String, usize)> {
    let mut ranked: Vec<(String, usize)> = all_pieces
        .iter()
        .map(|h| {
            let seeders = devices
                .values()
                .filter(|d| d.online && d.have_pieces.contains(h))
                .count();
            (h.clone(), seeders)
        })
        .collect();
    ranked.sort_by_key(|(_, count)| *count);
    ranked
}""",
            ),
            p(
                "Splitting metadata into 16 KiB content-addressed pieces instead of "
                "shipping one giant JSON blob pays off in three concrete ways:"
            ),
            bullets(
                [
                    "**Unified Piece Storage**: Because every 16 KiB metadata piece is "
                    "addressed by its BLAKE3 hash, `publish_group_metadata` drops those "
                    "pieces right into the same `DiskShardStore` that holds Reed-Solomon "
                    "object shards. Metadata and file data travel over the exact same "
                    "`GetPiece` / `PutPiece` RPCs and share the same `have_pieces` "
                    "bitfield on each `GroupDevice`.",
                    "**Incremental Reuse & Multi-Seeder Striping**: A joining laptop checks "
                    "its local `DiskShardStore` first. Any unchanged 16 KiB piece costs "
                    "zero bandwidth, and missing pieces can be fetched from *any* online "
                    "peer and checked on the spot against `metadata_info_hash`.",
                    "**Rarest-First Anti-Extinction Replication**: Just like BitTorrent "
                    "avoids the 'missing last piece' headache when the original uploader "
                    "closes their lid, `rarest_first_pieces` counts how many online devices "
                    "hold each piece (`d.online && d.have_pieces.contains(h)`) and sorts "
                    "from fewest seeders to most. Newly joined or healing laptops copy "
                    "0-seeder and 1-seeder pieces first, quickly raising the group's "
                    "weakest durability link (`rarest_piece_replicas` in `GroupOverview`) "
                    "before spending time on already common shards.",
                ]
            ),
            h3("Decentralized Peer Discovery via PEX (`merge_pex_devices`)"),
            p(
                "Imagine Alice invites Bob, and later Bob invites Carol while Alice's "
                "MacBook is asleep in an overhead bin on a flight. When Alice lands and "
                "opens her laptop, how does she learn Carol's `iroh` EndpointId without "
                "calling a central tracker?"
            ),
            p(
                "S3-Hive handles this by word of mouth, using BitTorrent's **Peer "
                "Exchange (PEX)**. Every `TorrentSyncMsg` bundles the sender's current "
                "`peers: Vec<GroupDevice>` phonebook. When Alice receives Bob's reply, "
                "`GroupRegistry::merge_pex_devices` merges the incoming roster using "
                "monotonic `last_seen` timestamps, unions each device's `have_pieces` "
                "set, and keeps both LAN HTTP URLs and global `iroh_node_id` addresses. "
                "Just as important: it **skips any device listed in `group.revoked_devices`** "
                "so an outdated peer can never accidentally bring a kicked-out laptop "
                "back into the group."
            ),
            p(
                "Let's trace a full `join_group_by_magnet` flow from start to finish "
                "when Bob pastes Alice's `s3fly://join?...` URI at a coffee shop across "
                "town (`organism.rs` lines 3601 to 3720):"
            ),
            bullets(
                [
                    "**Step 1: Parse & Prove Without Leaking**: `GroupMagnet::parse` checks "
                    "`xt=urn:s3fly:<id>` (at least 16 hex chars) and `sk`, then immediately "
                    "calls `magnet.compute_join_proof(&self.local_node_id)` so the raw "
                    "`secret_b64` never leaves local RAM.",
                    "**Step 2: Transport Priority (`iroh` QUIC First, LAN HTTP Fallback)**: "
                    "Bob builds a `TorrentHandshakeReq` holding his `iroh_node_id`, LAN "
                    "`addr`, and `join_proof`. He tries every `peer_id` in `magnet.iroh_peers` "
                    "over NAT-traversing QUIC first. Only if no QUIC seeder answers does "
                    "he fall back to `POST /_peer/torrent/handshake` against `magnet.trackers`.",
                    "**Step 3: PEX Expansion & Merkle Catalog Pull**: Alice verifies Bob's "
                    "proof, adds Bob to her PEX roster, and sends back the live `SwarmGroup`. "
                    "Bob grabs every online member's `iroh_node_id` and HTTP URL from that "
                    "roster, pulls each missing 16 KiB `MetadataTorrent` piece, verifies "
                    "`merkle_root(&torrent.piece_hashes) == torrent.metadata_info_hash`, "
                    "merges the catalog into his local `redb` store, and starts fetching "
                    "rarest-first Reed-Solomon shards.",
                    "**Step 4: Seeder Promotion**: Once Bob's `DiskShardStore` holds "
                    "metadata and shard pieces, he calls `publish_group_metadata` and "
                    "`push_torrent_sync_to_peers`. Now his updated `have_pieces` bitfield "
                    "advertises him as a seeder too, so the next person who joins can "
                    "download from *both* Alice and Bob at once.",
                ]
            ),
            h2("Zero-Leakage Membership Proofs (compute_join_proof)"),
            p(
                "Here's a classic beginner mistake in peer-to-peer protocols: proving "
                "you belong to a group by sending the raw group secret (`secret_b64`) "
                "inside your handshake request. Think about shouting a secret clubhouse "
                "password across a busy hallway just to get past the bouncer. If you "
                "accidentally dial a fake LAN tracker or someone turns on HTTP debug "
                "logging, your 256-bit group secret leaks in plain sight, handing an "
                "eavesdropper permanent decryption access to every Common file."
            ),
            p(
                "S3-Hive never puts `secret_b64` on the wire during handshakes, syncs, "
                "or piece fetches. Instead, `GroupMagnet::compute_join_proof` creates a "
                "one-way, device-specific stamp using keyed BLAKE3. You prove you know "
                "the secret without ever revealing the secret itself:"
            ),
            eq(
                "proof(device_id) = BLAKE3<sub>keyed</sub>(K = raw(secret_b64),&nbsp; \"s3fly-group-join-v1::\" &#x2016; group_id &#x2016; \"::\" &#x2016; device_id)",
                "Non-invertible 256-bit proof of group secret possession bound to the caller's device_id.",
            ),
            code(
                "rust",
                "Listing 6-4: Keyed-BLAKE3 join proof generation and constant-time verification (torrent.rs)",
                r"""pub fn compute_join_proof(&self, device_id: &str) -> Result<String> {
    let secret_bytes = B64URL
        .decode(&self.secret_b64)
        .map_err(|e| S3FlyError::Crypto(format!("invalid group secret encoding: {e}")))?;
    let key: [u8; 32] = if secret_bytes.len() == 32 {
        secret_bytes.try_into().unwrap()
    } else {
        *blake3::hash(&secret_bytes).as_bytes()
    };
    let mut hasher = blake3::Hasher::new_keyed(&key);
    hasher.update(b"s3fly-group-join-v1::");
    hasher.update(self.group_id.as_bytes());
    hasher.update(b"::");
    hasher.update(device_id.as_bytes());
    Ok(hasher.finalize().to_hex().to_string())
}

pub fn verify_join_proof(&self, device_id: &str, proof: &str) -> bool {
    if self.is_device_revoked(device_id) {
        return false;
    }
    let magnet = GroupMagnet {
        group_id: self.id.clone(),
        display_name: self.name.clone(),
        secret_b64: self.secret_b64.clone(),
        iroh_peers: Vec::new(),
        trackers: Vec::new(),
    };
    magnet
        .compute_join_proof(device_id)
        .map(|expected| ct_eq_str(&expected, proof))
        .unwrap_or(false)
}""",
            ),
            p(
                "Three smart details make this handshake solid. First, the proof is "
                "**tied to one device**: if `iphone-16` proves membership, an attacker "
                "who sniffs that proof can't replay it while pretending to be "
                "`rogue-device`. Second, `ct_eq_str` (`subtle::ConstantTimeEq`) compares "
                "every byte in constant time so an attacker can't guess characters by "
                "measuring response timing. Third, `verify_join_proof` checks "
                "`self.is_device_revoked(device_id)` *before* checking the MAC, so a "
                "revocation always overrides secret knowledge."
            ),
            h2("Pollinator Guest Passes: Controlled Sharing Without Colony Membership"),
            analogy(
                "Plain-English Intuition: Lending a House Guest a Key That Only Opens the Guest Room",
                "Suppose your friend Alex visits for the weekend. You want him to flip "
                "through the `summer-trip` photo bucket and drop in 40 snapshots from "
                "his phone. Would you hand him a permanent copy of your master house "
                "keys, your home-office safe combination, and a deed to the garage?\n\n"
                "Of course not! You'd hand him a guest key that only opens the guest "
                "bedroom and living room, never unlocks the office safe, and stops "
                "working on Monday morning. In S3-Hive, giving Alex your full Swarm "
                "Group magnet link would be like handing over the master keys: he'd "
                "get your 256-bit group secret, join your PEX roster, and keep access "
                "forever unless you rotated the whole group's keys.\n\n"
                "S3-Hive solves this with a biological metaphor: the **Pollinator Guest "
                "Pass**. In a garden, pollinators visit open blossoms, sip nectar, and "
                "drop off fresh pollen, yet they never enter the queen's inner brood "
                "chambers.",
            ),
            p(
                "Inside `crates/s3-fly-core/src/types.rs`, `PollinatorPass` and `HiveRole` "
                "split everyone touching your hive into three clear roles:"
            ),
            bullets(
                [
                    "**`QueenOwner`** (the local host device): Full access to `Common`, "
                    "their own `PrivateVault`, and `LocalOnly` files, plus group admin "
                    "controls and guest pass creation.",
                    "**`ColonyBee`** (a peer member in the same Swarm Group): Sees `Common` "
                    "spaces and their *own* `PrivateVault` (using their personal key), and "
                    "never sees another Bee's vault or local files.",
                    "**`Pollinator`** (a visiting guest holding a `pol-<10hex>` pass): "
                    "Strictly fenced into `Common` files inside `allowed_buckets`. Every "
                    "resolved `ViewerContext` hardcodes `vault_owner_id: None`, with "
                    "optional `can_upload_common`, optional `expires_at`, and instant "
                    "one-click revocation (`revoked = true`).",
                ]
            ),
            code(
                "rust",
                "Listing 6-5: PollinatorPass capability struct & guest ViewerContext resolution (types.rs & organism.rs)",
                r"""// crates/s3-fly-core/src/types.rs
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PollinatorPass {
    /// Visitor pass token, e.g. `pol-9f3a1c82a1`.
    pub pass_id: String,
    pub guest_name: String,
    pub issued_by: String,
    /// Optional bucket whitelist; empty means all Common spaces.
    #[serde(default)]
    pub allowed_buckets: Vec<String>,
    /// Whether this Pollinator may upload new Common files (never Private or Local).
    #[serde(default = "default_true")]
    pub can_upload_common: bool,
    pub created_at: DateTime<Utc>,
    pub expires_at: Option<DateTime<Utc>>,
    #[serde(default)]
    pub revoked: bool,
}

// crates/s3-fly-swarm/src/organism.rs
pub fn resolve_viewer_by_pass(&self, pass_id: &str) -> Option<ViewerContext> {
    let clean = pass_id.trim();
    if clean.is_empty() {
        return None;
    }
    let guard = self.pollinator_passes.read();
    let pass = guard.get(clean)?;
    if !pass.is_active(Utc::now()) {
        return None;
    }
    Some(ViewerContext {
        bee_id: pass.pass_id.clone(),
        display_name: format!("{} (Pollinator)", pass.guest_name),
        role: HiveRole::Pollinator,
        vault_owner_id: None, // NEVER holds owner's vault key!
        pass_id: Some(pass.pass_id.clone()),
        allowed_buckets: pass.allowed_buckets.clone(),
        can_upload_common: pass.can_upload_common,
    })
}""",
            ),
            h3("Proving Guest Isolation Across Every Surface (S3, Browse, Search, and Upload)"),
            p(
                "Guest-mode bugs in storage apps almost always sneak in through **side "
                "doors**. The main folder view hides your private files, yet the search "
                "bar still spits out private filenames, or a clever `PUT` header drops "
                "a file into a restricted lane."
            ),
            p(
                "Let's check every single front door and side door in S3-Hive to verify "
                "what happens when a guest presents `?pass=pol-...` or the `X-S3Fly-Pass` "
                "HTTP header:"
            ),
            table(
                "Table 6-1: Complete Enforcement Matrix for Pollinator Guest Passes (`?pass=pol-...`)",
                [
                    "Entry Point / Subsystem",
                    "Enforcement Code Path",
                    "Guaranteed Guest Outcome",
                ],
                [
                    [
                        "Authentication (`router.rs`)",
                        "`resolve_ui_viewer` / `resolve_s3_viewer` -> `resolve_viewer_by_pass`",
                        "Checks `!pass.revoked && now < expires_at`. Expired/revoked pass returns `403 Forbidden` or S3 `AccessDenied`. Always sets `vault_owner_id: None`.",
                    ],
                    [
                        "Object Download (`GET`/`HEAD`)",
                        "`get_object_for_viewer` -> `enforce_viewer_read_boundary` -> `viewer.can_view_object`",
                        "`PrivateVault` and `LocalOnly` return immediate `AccessDenied`; `Common` outside `allowed_buckets` returns `AccessDenied`.",
                    ],
                    [
                        "Object Upload (`PUT`)",
                        "`put_object_scoped` (lines 1123 to 1141)",
                        "Rejects upload if `!viewer.can_upload_common`, if `effective_scope != StorageVisibility::Common`, or if `bucket` is not in `allowed_buckets`.",
                    ],
                    [
                        "Folder Browser (`browser.rs`)",
                        "`browse_bucket_for_viewer` (lines 220 to 247)",
                        "Requesting `PrivateVault` or `LocalOnly` lane sets `pollinator_blocked_lane = true` (zero items). Every object checked via `viewer.can_view_object(obj)` *before* `resolve_readable_key`.",
                    ],
                    [
                        "Global Search (`browser.rs`)",
                        "`search_for_viewer` (lines 541 to 562)",
                        "Skips non-allowed buckets, skips non-replicating buckets, and checks `if !viewer.can_view_object(obj) { continue; }` *before* decrypting keys or running `fuzzy_match_score`.",
                    ],
                    [
                        "Admin & Identity Controls (`router.rs`)",
                        "`if viewer.role.is_pollinator() { return StatusCode::FORBIDDEN; }`",
                        "Pollinators cannot rename the host Bee, mint/revoke passes, view vault recovery phrases, or attach/remove witnesses.",
                    ],
                ],
            ),
            note(
                "Why Order of Operations Matters in Search",
                "Look closely at lines 559 to 562 of `crates/s3-fly-swarm/src/browser.rs`: "
                "`viewer.can_view_object(obj)` runs **before** "
                "`self.resolve_readable_key(&bcfg.name, obj)` and **before** "
                "`fuzzy_match_score`. That order shuts down a sneaky oracle attack where "
                "a guest types `\"passport\"` or `\"tax\"` into your gateway's search box "
                "and guesses whether private files exist based on folder counts or "
                "response timing. To a Pollinator, Private Vault and Local Only files "
                "act like they don't exist on disk at all.",
            ),
            h2("Forward-Secret Key Epoch Rotation (SwarmGroup::rotate_key)"),
            analogy(
                "Plain-English Intuition: Why Changing the Lock Doesn't Erase Old Photos (and Why You Don't Re-Box Your Attic)",
                "Now imagine the worst afternoon in a personal cloud's life: a roommate "
                "moves out on bad terms, or someone swipes your MacBook Pro out of a "
                "backpack at the airport. That laptop still has your group's current "
                "256-bit `secret_b64` stored in its local `groups.json`.\n\n"
                "Let's be straight about physics first. Changing the front-door lock on "
                "your house today won't magically erase photos a thief already took "
                "inside your living room yesterday. No software can un-read bytes that "
                "a stolen machine already downloaded before it vanished. What you *can* "
                "(and must) guarantee is that the stolen laptop can never walk through "
                "the door again, and can't open a single *new* box packed after today.\n\n"
                "There's a second catch, though. You've got 50,000 family photos from "
                "the last three years sitting neatly packed in the attic. You definitely "
                "don't want to force every laptop in the house to unpack and re-encrypt "
                "terabytes of old archives overnight just because you changed the lock! "
                "So S3-Hive labels every lock era with a number (**Epoch 1**, **Epoch 2**, "
                "and so on). Trusted family members keep a tiny keyring with both old "
                "and new epoch keys so old albums still open in milliseconds, while "
                "every new upload locks with fresh Epoch 2 randomness that the stolen "
                "laptop can never guess.",
            ),
            p(
                "In cryptography, that guarantee is called **post-compromise forward "
                "secrecy**. The moment you click Revoke, S3-Hive needs to do two things "
                "at once: permanently ban the stolen device from handshaking, syncing "
                "metadata, or fetching shards, and make it mathematically impossible "
                "for that laptop to decrypt any object uploaded from that second on "
                "(even if it somehow intercepts shards from a peer or Cloud Witness)."
            ),
            p(
                "S3-Hive pulls this off cleanly using **Key Epochs**: `key_epoch: u32` "
                "and `epoch_secrets: BTreeMap<u32, String>` on `SwarmGroup`, paired with "
                "a `key_epoch: u32` stamp on every `ObjectMetadata` record."
            ),
            code(
                "rust",
                "Listing 6-6: Forward-secret key epoch rotation and member revocation (torrent.rs)",
                r"""/// Rotate the group's 256-bit encryption secret to `key_epoch + 1` (forward-ratcheted epoch)
/// and optionally revoke a compromised or departed member device so it can never sync or
/// decrypt objects uploaded after revocation.
pub fn rotate_key(&mut self, revoke_device_id: Option<&str>) -> u32 {
    if let Some(dev_id) = revoke_device_id.map(str::trim).filter(|s| !s.is_empty()) {
        self.revoked_devices.insert(dev_id.to_string());
        if let Some(dev) = self.devices.get_mut(dev_id) {
            dev.online = false;
        }
    }
    let cur_epoch = self.key_epoch.max(1);
    self.epoch_secrets
        .entry(cur_epoch)
        .or_insert_with(|| self.secret_b64.clone());
    let next_epoch = cur_epoch + 1;
    let mut next_secret = [0u8; 32];
    OsRng.fill_bytes(&mut next_secret);
    let next_b64 = B64URL.encode(next_secret);
    self.key_epoch = next_epoch;
    self.secret_b64 = next_b64.clone();
    self.epoch_secrets.insert(next_epoch, next_b64);
    next_epoch
}

/// Derive the AES-256-GCM encryption key for a specific group key epoch (or current epoch if 0).
pub fn sse_key_for_epoch(&self, epoch: u32) -> SseKey {
    let secret = if epoch == 0 || epoch == self.key_epoch {
        self.secret_b64.as_str()
    } else {
        self.epoch_secrets
            .get(&epoch)
            .map(String::as_str)
            .unwrap_or(self.secret_b64.as_str())
    };
    SseKey::from_secret(&format!("group:{}:e{}:{}", self.id, epoch.max(1), secret))
}""",
            ),
            p(
                "Walk through what happens on the timeline when you call "
                "`HiveOrganism::revoke_group_device(group_id, \"stolen-laptop\")`:"
            ),
            code(
                "text",
                "Listing 6-7: Key Epoch Timeline Across Device Revocation",
                r"""  EPOCH 1 (before theft)                 EPOCH 2 (rotate_key("stolen-laptop"))
  ------------------------------------   ----------------------------------------
  secret_b64 = S1                        revoked_devices += {"stolen-laptop"}
  epoch_secrets = { 1: S1 }              S2 = OsRng.fill_bytes(32) // fresh CSPRNG
  k_e1 = SseKey("group:{id}:e1:{S1}")    key_epoch = 2, secret_b64 = S2
  Objects written:                       epoch_secrets = { 1: S1, 2: S2 }
    meta.key_epoch = 1                   k_e2 = SseKey("group:{id}:e2:{S2}")
    encrypted with k_e1                  New objects: meta.key_epoch = 2 (k_e2)

  Outcome after rotation:
    [Honest Mac]    Reads Epoch 1 via epoch_secrets[1] -> k_e1 (0 re-encrypts!)
                    Reads & writes Epoch 2 via epoch_secrets[2] -> k_e2
    [Stolen Laptop] 1. verify_join_proof("stolen-laptop", _) -> FALSE (even w/ S2)
                    2. merge_pex_devices skips "stolen-laptop" (quarantined)
                    3. k_e1.decrypt(epoch_2_ct) -> AES-256-GCM Auth Tag Failure!""",
            ),
            clever(
                "Why Fresh OsRng Entropy Beats Hash-Chain Ratcheting Alone",
                "Look at how `rotate_key` creates `next_secret`: it calls "
                "`OsRng.fill_bytes(&mut next_secret)` instead of simply hashing "
                "`BLAKE3(old_secret)`. Why does that matter so much?\n\n"
                "A deterministic hash chain gives you *backward* secrecy (knowing "
                "Epoch 2 won't reveal Epoch 1), which is completely backwards for a "
                "stolen laptop! The thief already has Epoch 1 sitting on the hard drive. "
                "If Epoch 2 were just a hash of Epoch 1, the thief could compute Epoch 2 "
                "offline in microseconds. Pouring in 256 brand-new random bits from "
                "`OsRng` makes Epoch 2 impossible to predict from Epoch 1, delivering "
                "true **post-compromise forward secrecy** while `epoch_secrets` keeps "
                "older archives readable with zero re-encryption storm.",
            ),
            p(
                "S3-Hive's unit test (`torrent.rs` line 700) also verifies a nice "
                "belt-and-suspenders backstop. Even if the thief somehow intercepted a "
                "newly minted Epoch 2 magnet link and computed a valid Epoch 2 "
                "`join_proof`, `verify_join_proof` *still* slams the door because "
                "`self.is_device_revoked(\"stolen-laptop\")` fires before the MAC even "
                "gets checked. And since `merge_pex_devices` drops any PEX entry listed "
                "in `revoked_devices`, the evicted device stays quarantined across the "
                "entire swarm."
            ),
            h2("Quick Recap"),
            bullets(
                [
                    "**Zero-server group onboarding**: Join a `SwarmGroup` with either an "
                    "`s3fly://join?...` magnet link or a shared `(group_name, passphrase)` "
                    "stretched through Argon2id (`16 MiB, t=2, p=1`), with zero central "
                    "brokers.",
                    "**BitTorrent-style metadata sync**: Group catalogs slice into 16 KiB "
                    "`MetadataTorrent` pieces verified by a BLAKE3 Merkle root "
                    "(`metadata_info_hash`), discover peers via PEX (`merge_pex_devices`), "
                    "and pull `rarest_first_pieces` first.",
                    "**Zero-leakage handshakes**: `compute_join_proof` proves membership "
                    "with a device-bound keyed-BLAKE3 MAC verified in constant time "
                    "(`ct_eq_str`), so `secret_b64` never travels across the wire.",
                    "**Scoped guest passes & forward-secret revocation**: `PollinatorPass` "
                    "badges lock visitors strictly into allowed `Common` buckets across "
                    "S3, browse, search, and upload, while `rotate_key` rolls forward to "
                    "fresh `OsRng` key epochs without forcing a terabyte re-encryption storm.",
                ]
            ),
            p(
                "We now have zero-knowledge encryption, easy BitTorrent groups, airtight "
                "guest passes, and forward-secret key epochs. Yet none of that helps if "
                "two MacBooks sitting behind everyday home Wi-Fi routers can't actually "
                "reach each other across the internet. In Chapter 7, let's head straight "
                "down to the wire."
            ),
        ],
    }


def chapter_7() -> dict:
    return {
        "part": 2,
        "part_title": "Zero-Knowledge Cryptography & Peer-to-Peer Swarms",
        "number": 7,
        "title": "Speaking Wire & Piercing NATs: iroh QUIC v2, Delta Gossip & Mutual Auth",
        "epigraph": (
            "The internet was designed as a flat peer-to-peer mesh, and then spent "
            "thirty years hiding every home computer behind two layers of firewalls. "
            "Modern P2P storage starts by taking the network back.",
            "Systems Networking Field Note",
        ),
        "summary": (
            "Plain HTTP peer meshes work great inside a Docker Compose bridge and "
            "break the second a laptop walks out the front door. This chapter opens "
            "up S3-Hive's dual-transport wire stack: NAT-traversing iroh 1.6 QUIC "
            "with Ed25519 endpoint identity and DERP relay fallback, zero-config "
            "BEP-14 UDP multicast LAN discovery, the zero-packet routing-table LAN "
            "IP trick, the binary v2 postcard frame protocol that wipes out >3x JSON "
            "bloat, Merkle-delta SWIM gossip with privacy scrubbing, and "
            "constant-time X-Hive-Auth mutual authentication."
        ),
        "blocks": [
            p(
                "Open almost any distributed systems textbook and you'll see a clean "
                "diagram of five nodes linked by tidy arrows labeled `10.0.0.1:9000` "
                "through `10.0.0.5:9000`. That diagram is a cozy datacenter fantasy. "
                "Out in the real world where S3-Hive lives (apartments, coffee shops, "
                "your parents' house across the country, and phone hotspots), almost no "
                "two home computers have static public IPv4 addresses."
            ),
            p(
                "Your home router runs Network Address Translation (NAT), tucking your "
                "Mac Studio behind `192.168.1.42`. Your cell carrier piles a **second** "
                "layer called Carrier-Grade NAT (CGNAT) on top, sharing a single public "
                "IP across thousands of phones. Worse yet, hotel and office Wi-Fi "
                "gateways use *symmetric NATs* that hand out a fresh external UDP port "
                "for every destination, breaking basic port prediction, while your home "
                "ISP quietly changes your public IP at 3:00 AM on a Tuesday."
            ),
            p(
                "Asking regular people to configure router port forwarding, Dynamic DNS, "
                "and reverse proxies just to sync family photos is dead on arrival. "
                "S3-Hive solves home networking right at the transport layer by combining "
                "**three complementary tools**: global NAT-traversing **`iroh 1.6` QUIC** "
                "for anywhere-on-Earth connections, **BEP-14 UDP Multicast LAN Peer "
                "Discovery** for instant zero-config home pairing, and a **mutually "
                "authenticated HTTP `/_peer/*` fallback** for Docker bridges and fast "
                "wired LANs."
            ),
            analogy(
                "Plain-English Intuition: Mailing Letters Between Two Apartments Behind Locked Lobby Doors",
                "Picture two friends who live in apartment buildings with strict locked "
                "lobbies (that's NAT and CGNAT). You can't just walk up from the street "
                "and knock on Apartment 4B, because the front buzzer blocks strangers who "
                "weren't invited out first.\n\n"
                "How do the two apartments start talking right away? First, both friends "
                "already keep an open line to a friendly neighborhood mailroom (an "
                "encrypted **DERP relay**). They can immediately trade wax-sealed "
                "envelopes through the mailroom without waiting, and the mailroom clerk "
                "can't read a word inside because the envelopes are locked with end-to-end "
                "TLS 1.3.\n\n"
                "Meanwhile, in the background, both friends glance at their watches and "
                "walk out their own side doors toward each other at the exact same "
                "second (**UDP hole-punching**). Because both lobby firewalls saw an "
                "*outgoing* step first, both doors click open! The instant that direct "
                "side-door path works, QUIC smoothly moves their ongoing conversation off "
                "the mailroom relay onto the fast direct path without dropping a single "
                "syllable.",
            ),
            h2("Piercing NATs with iroh 1.6 QUIC and Ed25519 Identity"),
            p(
                "Instead of addressing computers by brittle `IP:port` pairs that break "
                "the moment you walk into a cafe, S3-Hive gives every node a permanent, "
                "self-certifying **Ed25519 `EndpointId`** managed by `IrohP2pNode` "
                "(`crates/s3-fly-swarm/src/p2p.rs`)."
            ),
            p(
                "On first boot, `load_or_create_secret_key` generates a 32-byte Ed25519 "
                "keypair and seals it into `<data_dir>/iroh.key` using Chapter 5's "
                "`0o600` AES-256-GCM keystore (label `\"iroh-ed25519\"`). That public key "
                "*is* your node's permanent global address, no matter which Wi-Fi network "
                "you join."
            ),
            code(
                "rust",
                "Listing 7-1: Binding a persistent NAT-traversing iroh 1.6 QUIC endpoint (p2p.rs)",
                r"""pub const S3_FLY_P2P_ALPN: &[u8] = b"s3-hive/p2p/2";
const WIRE_MAGIC_V2: [u8; 4] = [b'S', b'H', 2, 0];
const MAX_FRAME_BYTES: usize = 64 * 1024 * 1024;

impl IrohP2pNode {
    pub async fn bind(data_dir: &Path) -> Result<Arc<Self>> {
        let key_path = data_dir.join("iroh.key");
        let secret_key = load_or_create_secret_key(data_dir, &key_path)?;

        let builder = Endpoint::builder(presets::N0)
            .secret_key(secret_key)
            .alpns(vec![S3_FLY_P2P_ALPN.to_vec()]);

        let endpoint = builder
            .bind()
            .await
            .map_err(|e| S3FlyError::Internal(format!("iroh P2P bind failed: {e}")))?;

        let node_id_str = endpoint.id().to_string();
        tracing::info!("iroh binary-v2 NAT-traversing P2P online: EndpointId={node_id_str}");

        Ok(Arc::new(Self {
            endpoint,
            node_id_str,
        }))
    }
}""",
            ),
            p(
                "That single line `Endpoint::builder(presets::N0)` does an astonishing "
                "amount of work under the hood. The `presets::N0` profile plugs S3-Hive "
                "into `iroh`'s global discovery (Pkarr/DNS endpoint records) and its "
                "encrypted DERP (Designated Encrypted Relay for Packets) network:"
            ),
            bullets(
                [
                    "**Step 1: Mutual TLS 1.3 via Ed25519**: Every QUIC handshake verifies "
                    "both ends directly against their Ed25519 public keys. There's no "
                    "Certificate Authority to configure, no expired Let's Encrypt certs, "
                    "and no way for a middleman to fake a peer's `EndpointId`.",
                    "**Step 2: Instant Relay Bootstrap + Parallel UDP Hole-Punching**: "
                    "When your MacBook dials your Mac Studio at home, `iroh` doesn't sit "
                    "around waiting for hole-punching to finish. It opens an end-to-end "
                    "encrypted QUIC stream right away through the nearest N0 DERP relay "
                    "(which sees *only* opaque TLS 1.3 ciphertext, never plaintext or ALPN "
                    "payloads), while running STUN/ICE address checks in parallel to punch "
                    "a direct UDP lane between both routers.",
                    "**Step 3: Smooth Path Migration**: The millisecond direct UDP packets "
                    "get through between both NATs, QUIC Connection Migration promotes the "
                    "live connection off the relay onto the direct peer-to-peer UDP path "
                    "with zero dropped streams. And if a stubborn corporate firewall blocks "
                    "all non-443 UDP, the connection stays on the HTTPS/DERP relay and your "
                    "files still arrive safely.",
                ]
            ),
            h2("Zero-Config LAN Discovery: BEP-14 Multicast & the 8.8.8.8 Socket Trick"),
            p(
                "When two Macs *are* sitting on the same home Wi-Fi, you shouldn't need "
                "the outside internet at all. Calling out across your living room "
                "('Hey, any other Family Cloud laptops here?') works even if a backhoe "
                "slices your neighborhood fiber cable outside."
            ),
            p(
                "S3-Hive adds a lightweight BitTorrent **BEP-14 Local Peer Discovery "
                "(LPD)** layer in `crates/s3-fly-swarm/src/lpd.rs`. On every group sync "
                "tick (`sync_group`), each node sends a tiny JSON `LpdBeacon` datagram "
                "to UDP multicast address **`239.192.152.143:6772`** (right next door to "
                "BitTorrent's classic `239.192.152.143:6771`)."
            ),
            p(
                "Every node on the LAN runs a background listener bound to `0.0.0.0:6772` "
                "and joined to that multicast group (`organism.rs` lines 2888 to 2935). "
                "When your Mac catches a beacon whose `group_id` matches a Swarm Group "
                "it already belongs to, it immediately records that peer's local "
                "`http_url` and `iroh_node_id` in its PEX table, without putting any "
                "group secret on the multicast wire."
            ),
            code(
                "rust",
                "Listing 7-2: BEP-14 UDP Multicast LAN Peer Discovery & zero-packet LAN IP detection (lpd.rs & p2p.rs)",
                r"""// crates/s3-fly-swarm/src/lpd.rs
pub const LPD_MULTICAST_ADDR: Ipv4Addr = Ipv4Addr::new(239, 192, 152, 143);
pub const LPD_PORT: u16 = 6772;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct LpdBeacon {
    pub group_id: String,
    pub device_id: String,
    pub http_url: String,
    #[serde(default)]
    pub iroh_node_id: Option<String>,
    pub metadata_info_hash: String,
    pub revision: u64,
}

// crates/s3-fly-swarm/src/p2p.rs
/// Detect this Mac's primary LAN IPv4 address without sending any network packets.
pub fn detect_lan_ip() -> Option<String> {
    let sock = UdpSocket::bind("0.0.0.0:0").ok()?;
    sock.connect("8.8.8.8:80").ok()?;
    let addr = sock.local_addr().ok()?;
    let ip = addr.ip();
    if !ip.is_loopback() && !ip.is_unspecified() {
        Some(ip.to_string())
    } else {
        None
    }
}""",
            ),
            clever(
                "The Zero-Packet connect(\"8.8.8.8:80\") Routing-Table Trick",
                "Figuring out a laptop's active LAN IPv4 address across macOS, Linux, "
                "and Windows is usually a pain. A typical MacBook lists `lo0`, `en0` "
                "(Wi-Fi), `en1` (Thunderbolt bridge), `utun0..4` (VPN or Apple Private "
                "Relay), and `bridge100` (Docker). Parsing `ifconfig` or dragging in "
                "OS-specific `getifaddrs` C bindings breaks all the time.\n\n"
                "Look at `detect_lan_ip()` in Listing 7-2: just ten lines of plain "
                "Rust `std::net`. Calling `connect()` on a connectionless **UDP** "
                "socket never sends a single packet onto the network! It simply asks "
                "your OS kernel's routing table: *'Hey, if I were about to send a UDP "
                "packet toward `8.8.8.8:80`, which local network card IP would you "
                "stamp on it?'* The kernel binds the socket to `192.168.1.42` (or "
                "`10.0.0.15`) in microseconds, and `sock.local_addr()` reads back your "
                "exact active Wi-Fi or Ethernet IP with zero traffic and zero extra crates.",
            ),
            h2("Designing the Binary v2 Wire Protocol (s3-hive/p2p/2)"),
            analogy(
                "Plain-English Intuition: Shipping a Brick vs. Describing Every Grain of Sand",
                "Suppose you need to mail a clay brick across town. The sensible way is "
                "to put a tiny sticker on the box that says '1 brick inside', drop the "
                "brick in, and tape it shut.\n\n"
                "The absurd way is to weigh every single grain of sand and print a long "
                "comma-separated list of numbers on paper (`[171,171,171,...]`). That's "
                "what happens when you send raw binary `Vec<u8>` data through standard "
                "`serde_json`! Every single raw byte (`0` to `255`) turns into one to "
                "three ASCII digits plus a comma, averaging **3.57 bytes per byte**. "
                "A 64 KiB shard balloons to ~262 KiB on the wire, wasting four times "
                "the bandwidth for nothing.\n\n"
                "S3-Hive v2 throws out JSON byte arrays and switches to a tiny 8-byte "
                "shipping label plus **`postcard`**, a compact binary encoder built for "
                "embedded devices that writes raw byte slices verbatim.",
            ),
            p(
                "Early S3-Hive prototypes encoded `P2pRequest` enums directly with "
                "`serde_json`. That felt convenient for small heartbeats, yet it fell "
                "flat the instant real 4 MiB Reed-Solomon shards hit the network. Even "
                "Base64 adds a fixed 33% size tax plus CPU work to encode and decode."
            ),
            p(
                "S3-Hive v2 solves this with a clean length-prefixed binary protocol "
                "negotiated via QUIC ALPN `\"s3-hive/p2p/2\"` and serialized with "
                "`postcard`. Because `postcard` is `serde`-native and uses varint "
                "prefixes before raw `Vec<u8>` slices, shard bytes cross the wire "
                "untouched."
            ),
            code(
                "text",
                "Listing 7-3: Byte-level layout of an S3-Hive v2 QUIC binary wire frame",
                r""" 0                   1                   2                   3
 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|   'S' (0x53)  |   'H' (0x48)  | Version (0x02)|  Flags (0x00) |  0..4: MAGIC_V2
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
|              Payload Length N (u32 Big-Endian)                |  4..8: <= 64 MiB
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
| Variant (u8)  |                                               |
|  varint tag   |     postcard-encoded P2pRequest / Response    |  8..(8+N):
|               |     Raw Vec<u8> shard bytes written verbatim  |  < 1.02x raw!
|               |     (0% base64 / 0% JSON array expansion)     |
+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+""",
            ),
            p(
                "Why keep the 4-byte `WIRE_MAGIC_V2` header (`SH\\x02\\x00`) when QUIC "
                "already negotiates `s3-hive/p2p/2`? Two practical guards make it well "
                "worth four bytes. First, the `Flags` byte (`0x00`) saves space for "
                "future per-frame zstd compression or streaming flags without breaking "
                "the ALPN. Second, checking `hdr[0..4] == WIRE_MAGIC_V2` and "
                "`len <= MAX_FRAME_BYTES` (`64 * 1024 * 1024` bytes) *before* calling "
                "`vec![0u8; len]` stops a buggy or hostile peer from tricking your node "
                "into allocating 4 GiB of RAM and crashing."
            ),
            code(
                "rust",
                "Listing 7-4: Unified P2pRequest enum and zero-bloat postcard framing (p2p.rs)",
                r"""#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum P2pRequest {
    Ping { auth_tag: String },
    PutShard { hash: String, heal: bool, auth_tag: String, bytes: Vec<u8> },
    GetShard { hash: String, auth_tag: String },
    Gossip { auth_tag: String, msg_json: Vec<u8> },
    Handshake(TorrentHandshakeReq),
    Sync(TorrentSyncMsg),
    GetPiece { group_id: String, device_id: String, join_proof: String, hash: String },
    PutPiece { group_id: String, device_id: String, join_proof: String, hash: String, bytes: Vec<u8> },
}

pub fn encode_wire_v2<T: Serialize>(value: &T) -> Result<Vec<u8>> {
    let body = postcard::to_allocvec(value)
        .map_err(|e| S3FlyError::Serialization(format!("postcard encode failed: {e}")))?;
    if body.len() > MAX_FRAME_BYTES {
        return Err(S3FlyError::InvalidArgument("p2p frame exceeds 64 MiB limit".into()));
    }
    let mut framed = Vec::with_capacity(8 + body.len());
    framed.extend_from_slice(&WIRE_MAGIC_V2);
    framed.extend_from_slice(&(body.len() as u32).to_be_bytes());
    framed.extend_from_slice(&body);
    Ok(framed)
}""",
            ),
            p(
                "Numbers beat hand-waving, so `p2p.rs` locks this down with a unit test "
                "named `binary_postcard_wire_eliminates_json_bloat_on_shards`. Encoding "
                "a 65,536-byte (64 KiB) `PutShard` message complete with a 64-character "
                "BLAKE3 hash and an `auth_tag` comes out to **~65,640 bytes** on the "
                "wire. That's an overhead ratio of just **1.0016×** (< 1.02×), saving "
                "more than **3×** bandwidth compared to JSON (~262 KiB) while running "
                "at near-`memcpy` speed."
            ),
            table(
                "Table 7-1: Wire Size Comparison for a 64 KiB `PutShard` RPC",
                [
                    "Wire Encoding",
                    "Encoded Frame Size",
                    "Overhead vs. Raw Shard",
                    "Notes",
                ],
                [
                    [
                        "Raw shard bytes (ideal lower bound)",
                        "65,536 B",
                        "1.000×",
                        "No framing, hash, or MAC",
                    ],
                    [
                        "S3-Hive v2 (`SH\\x02\\x00` + `u32 BE` + `postcard`)",
                        "~65,640 B",
                        "1.002× (< 1.02×)",
                        "8 B header + varint tags + hash + MAC + raw bytes",
                    ],
                    [
                        "JSON with Base64 payload",
                        "~87,520 B",
                        "1.335×",
                        "Mandatory +33% Base64 expansion + codec CPU",
                    ],
                    [
                        "Naive `serde_json` (`Vec<u8>` integer array)",
                        "~262,250 B",
                        "4.002× (> 3× bloat)",
                        "Up to 4 ASCII bytes per binary byte (`171,`)",
                    ],
                ],
            ),
            p(
                "Spot one clever pragmatic detail inside `P2pRequest::Gossip`: its "
                "payload field is `msg_json: Vec<u8>` tucked *inside* the binary "
                "`postcard` frame. Why mix JSON inside binary? Because binary shards "
                "make up 99.9% of your traffic, while `GossipMessage` frequently gains "
                "optional `#[serde(default)]` telemetry fields across minor releases. "
                "Keeping `GossipMessage` as self-describing JSON inside `msg_json` lets "
                "older and newer nodes upgrade smoothly without giving up binary speed "
                "on shard transfers."
            ),
            h2("SWIM Gossip & Merkle Delta Synchronization"),
            analogy(
                "Plain-English Intuition: Checking In With Friends Without Spamming the Group Chat",
                "Keeping a hive of laptops and desktops in sync comes down to two "
                "everyday habits.\n\n"
                "First, suppose you knock on a neighbor's door and nobody answers right "
                "away. Do you immediately assume they moved to another country and start "
                "emptying their garage? No! Maybe they were in the shower. You wait and "
                "knock a second time (`Suspect`) before calling them gone (`Dead`).\n\n"
                "Second, suppose you and your sister both keep a 50,000-photo archive "
                "sorted by album. Every five minutes, you don't text her all 50,000 "
                "filenames to make sure your lists match. Instead, you compare a tiny "
                "one-line fingerprint for each album (`CatalogDigest`). If every album "
                "fingerprint matches, you send **zero** photo listings. If only the "
                "`photos` album changed, you send only `photos`.",
            ),
            p(
                "Inside `HiveOrganism::gossip_tick`, S3-Hive turns those two habits into "
                "a **SWIM-inspired failure detector** paired with **Merkle-delta catalog "
                "anti-entropy**. Every node tracks both **liveness** (who is alive, "
                "suspect, or dead so Macrophage healing knows when to rebuild shards) "
                "and **catalog convergence** (which buckets, object versions, and shard "
                "locations exist across the hive)."
            ),
            h3("The `Alive → Suspect → Dead` State Machine and Incarnation CRDTs"),
            p(
                "Home Wi-Fi drops packets all the time, and a MacBook waking from Dark "
                "Wake can easily pause for 800 ms. If one missed ping immediately marked "
                "a laptop `Dead` and kicked off terabytes of Reed-Solomon repairs, every "
                "microwave oven or Wi-Fi hiccup would set off a bandwidth storm. SWIM "
                "(Scalable Weakly-consistent Infection-style Process Group Membership "
                "Protocol) prevents false alarms by adding a middle **`Suspect`** state:"
            ),
            code(
                "text",
                "Listing 7-5: SWIM Node Health State Machine and Incarnation Resolution (organism.rs)",
                r"""                       1st missed ping_rtt_ms()
           +-------------------------------------------+
           |                                           v
      +---------+     heartbeat succeeds          +----------+
      |  Alive  | <------------------------------ | Suspect  |
      | (inc=N) |  (state = Alive, inc = N + 1)   | (inc=N)  |
      +---------+                                 +----------+
           ^                                           |
           | peer recovers & replies to ping           | 2nd missed ping
           | (state = Alive, inc = N + 1)              v
           |                                      +----------+
           +------------------------------------- |   Dead   | -> Heal queued
                                                  +----------+
    [Immune Path]: Bad BLAKE3 shard -> trust_score < 0.25 -> Quarantined""",
            ),
            p(
                "What happens when rumors disagree? Say Node A thinks Node C is `Suspect`, "
                "while Node B just talked to Node C and knows it's `Alive`. Every "
                "`NodeInfo` carries a strictly increasing `incarnation: u64` counter. "
                "Whenever a peer bounces back from `Suspect` or `Dead` (`update_peer_rtt`, "
                "lines 3078 to 3081 of `organism.rs`), its `incarnation` bumps by one "
                "(`entry.info.incarnation += 1`)."
            ),
            p(
                "During `merge_gossip`, S3-Hive runs the classic SWIM conflict rule: "
                "`if peer.incarnation > existing.info.incarnation { existing.info.state = peer.state; existing.info.incarnation = peer.incarnation; }`. "
                "A higher incarnation number always overrules stale suspicion, with no "
                "synchronized wall clocks or Raft elections needed."
            ),
            h3("Zero-Waste Merkle Delta Catalog Sync (`CatalogDigest`)"),
            p(
                "Early gossip loops mailed the entire `CatalogSnapshot` on every "
                "5-second heartbeat. With 50,000 objects across 10 machines, that burns "
                "tens of megabytes every minute just repeating 'nothing changed!' "
                "S3-Hive cuts idle gossip down to almost nothing using a two-level "
                "deterministic BLAKE3 **`CatalogDigest`** in "
                "`crates/s3-fly-storage/src/metadata.rs`."
            ),
            p(
                "For each bucket, `MetadataStore::catalog_digest` hashes the bucket "
                "name, every key, every version ID, every object's `blake3_root`, its "
                "Hybrid Logical Clock `(physical_ms, logical)`, and every shard's "
                "`assigned_nodes` list into a 32-hex bucket digest. It then rolls all "
                "bucket digests into one `root_hash`. Each node remembers the last "
                "`bucket_digests` map every peer reported in `self.peer_digests`."
            ),
            code(
                "rust",
                "Listing 7-6: Delta catalog export and privacy scrubbing before gossip (metadata.rs & organism.rs)",
                r"""// crates/s3-fly-storage/src/metadata.rs
pub fn export_delta_for_digests(
    &self,
    remote_digests: &BTreeMap<String, String>,
) -> CatalogSnapshot {
    let local_digest = self.catalog_digest();
    let guard = self.state.read();
    let mut delta = CatalogSnapshot::default();
    for (bname, bdigest) in &local_digest.bucket_digests {
        if remote_digests.get(bname) == Some(bdigest) {
            continue; // Bucket already converged -> 0 bytes transferred!
        }
        if let Some(bcfg) = guard.buckets.get(bname) {
            delta.buckets.insert(bname.clone(), bcfg.clone());
        }
        if let Some(objs) = guard.objects.get(bname) {
            delta.objects.insert(bname.clone(), objs.clone());
        }
    }
    delta
}

// crates/s3-fly-swarm/src/organism.rs
fn export_gossip_catalog_filtered(
    &self,
    remote_digests: Option<&BTreeMap<String, String>>,
) -> CatalogSnapshot {
    let full = match remote_digests {
        Some(rd) => self.metadata.export_delta_for_digests(rd),
        None => self.metadata.export_snapshot(),
    };
    let mut out = CatalogSnapshot::default();
    for (bname, bcfg) in &full.buckets {
        if !bcfg.visibility.replicates_to_group() { continue; }
        // ... drops LocalOnly objects, rewrites PrivateVault keys to vault/<24hex>.enc,
        // and clears user_metadata & tags before returning `out`!
    }
    out
}""",
            ),
            p(
                "Once two nodes catch up, every bucket hash in `remote_digests` matches "
                "`local_digest.bucket_digests`. `export_delta_for_digests` returns an "
                "empty `CatalogSnapshot`: **zero objects and zero buckets sent**. A "
                "steady-state gossip tick shrinks to a tiny sub-kilobyte list of "
                "32-byte bucket hashes plus liveness stats."
            ),
            p(
                "The instant you drop a new photo into `photos`, *only* the `photos` "
                "digest changes, so *only* `photos` goes out on the next tick. Before "
                "the packet leaves, `export_gossip_catalog_filtered` scrubs every "
                "`LocalOnly` and `PrivateVault` record. On the receiving end, "
                "`MetadataStore::merge_snapshot` merges the delta deterministically "
                "using Hybrid Logical Clocks (`HlcTimestamp`), so slightly skewed "
                "laptop clocks never clobber a newer write."
            ),
            h2("Mutual Peer Mesh Authentication (PeerAuthKey)"),
            p(
                "Let's close one last network gap. While `iroh` QUIC already verifies "
                "peer identities with Ed25519 TLS, S3-Hive also listens on fast LAN "
                "HTTP `/_peer/*` endpoints (`/_peer/ping`, `/_peer/shard/{hash}`, "
                "`/_peer/gossip`) for local Wi-Fi and Docker networks. Even over `iroh` "
                "QUIC, anyone on the internet who discovers your public `EndpointId` "
                "can still knock on your QUIC socket!"
            ),
            p(
                "Think of `PeerAuthKey` like stamping every postcard with the current "
                "time and a secret wax seal tied to the exact message text. Anyone on "
                "coffee-shop Wi-Fi can see the postcard fly by, yet they can't forge "
                "a fake shard upload, change a single byte of the body, or mail a "
                "captured copy back to you ten minutes later."
            ),
            p(
                "S3-Hive authenticates **every single inter-node RPC**, over both HTTP "
                "(`X-Hive-Auth` header, `PEER_AUTH_HEADER = \"x-hive-auth\"`) and `iroh` "
                "QUIC (`auth_tag` inside `Ping`, `PutShard`, `GetShard`, and `Gossip`), "
                "using **`PeerAuthKey`** (`crates/s3-fly-core/src/crypto.rs`). Derived "
                "from your cluster secret via domain-separated "
                "`blake3::derive_key(\"s3-hive-peer-mesh-auth-v2\", cluster_secret)`, "
                "`PeerAuthKey::sign` locks four exact request dimensions into one "
                "keyed BLAKE3 MAC:"
            ),
            eq(
                "tag = ts &#x2016; \":\" &#x2016; hex(BLAKE3<sub>keyed</sub>(K<sub>mesh</sub>,&nbsp; \"s3hive-peer-auth-v2::\" &#x2016; method &#x2016; \"::\" &#x2016; path &#x2016; \"::\" &#x2016; ts &#x2016; \"::\" &#x2016; blake3(body)))",
                "Format of X-Hive-Auth (<unix_ts>:<64hex_mac>) authenticating method, path, timestamp, and full request body.",
            ),
            code(
                "rust",
                "Listing 7-7: Timestamped keyed-BLAKE3 peer auth with ±120s replay window & constant-time verify (crypto.rs)",
                r"""#[derive(Clone, Zeroize, ZeroizeOnDrop)]
pub struct PeerAuthKey {
    key_bytes: [u8; 32],
}

impl PeerAuthKey {
    pub fn from_cluster_secret(cluster_secret: &str) -> Self {
        let key_bytes = blake3::derive_key("s3-hive-peer-mesh-auth-v2", cluster_secret.as_bytes());
        Self { key_bytes }
    }

    pub fn sign(&self, method: &str, path: &str, timestamp_secs: i64, body_hash_hex: &str) -> String {
        let mut h = blake3::Hasher::new_keyed(&self.key_bytes);
        h.update(b"s3hive-peer-auth-v2::");
        h.update(method.as_bytes());
        h.update(b"::");
        h.update(path.as_bytes());
        h.update(b"::");
        h.update(timestamp_secs.to_string().as_bytes());
        h.update(b"::");
        h.update(body_hash_hex.as_bytes());
        format!("{timestamp_secs}:{}", h.finalize().to_hex())
    }

    pub fn verify(
        &self,
        token: &str,
        method: &str,
        path: &str,
        body_hash_hex: &str,
        now_secs: i64,
        max_skew_secs: i64,
    ) -> Result<()> {
        let Some((ts_str, provided_mac)) = token.trim().split_once(':') else {
            return Err(S3FlyError::AccessDenied("malformed peer auth tag".into()));
        };
        let ts: i64 = ts_str
            .parse()
            .map_err(|_| S3FlyError::AccessDenied("invalid peer auth timestamp".into()))?;
        if (now_secs - ts).abs() > max_skew_secs {
            return Err(S3FlyError::AccessDenied(
                "peer auth timestamp outside replay window".into(),
            ));
        }
        let expected_full = self.sign(method, path, ts, body_hash_hex);
        let (_, expected_mac) = expected_full.split_once(':').unwrap();
        if !ct_eq_str(expected_mac, provided_mac) {
            return Err(S3FlyError::AccessDenied("invalid peer auth MAC".into()));
        }
        Ok(())
    }
}""",
            ),
            p(
                "Both the HTTP gateway (`verify_peer_http_auth` in `router.rs`) and the "
                "`iroh` QUIC accept loop (`handle_p2p_request` in `p2p.rs`) run "
                "`hive.peer_auth.verify(..., now_secs, 120)`. That locks down a strict "
                "**±120-second replay window**."
            ),
            p(
                "If an eavesdropper grabs a signed `PUT /_peer/shard/...` or "
                "`POST /_peer/gossip` packet on shared Wi-Fi, they're boxed in on all "
                "four sides: they can't alter a byte of the payload (`blake3(body)` fails), "
                "can't redirect it to another shard path (`path` fails), can't flip a "
                "`GET` into a `PUT` (`method` fails), and can't replay the packet two "
                "minutes later (`(now_secs - ts).abs() > 120` fails). And `ct_eq_str` "
                "(`subtle::ConstantTimeEq`) prevents timing side channels when checking "
                "the 64-hex MAC."
            ),
            code(
                "http",
                "Listing 7-8: Signed LAN HTTP shard replication request carrying X-Hive-Auth",
                r"""PUT /_peer/shard/ab92f4c10e7d...9a03 HTTP/1.1
Host: 192.168.1.42:9000
X-Hive-Auth: 1765000012:4c8e91d0f3a2b76e...64-hex-keyed-blake3-mac...19f0
Content-Length: 699056

<699,056 raw encrypted Reed-Solomon shard bytes>""",
            ),
            p(
                "When the receiving node gets that request, `peer_put_shard` computes "
                "`blake3_hex(&body)`, checks `X-Hive-Auth` against "
                "`(\"PUT\", \"/_peer/shard/ab92f4...\", body_hash)` within ±120 seconds, "
                "and only *after* constant-time verification passes does it save the "
                "shard via `store.put_shard(&hash, &body)` (which independently verifies "
                "`blake3(&body) == hash` before `fsync` and atomic rename). Even when "
                "Macrophage healing overwrites a bit-rotted shard (`?heal=1`), the MAC "
                "still signs the canonical path `/_peer/shard/{hash}` (`peer.rs` line "
                "348) so normal writes and repairs obey the exact same rule."
            ),
            table(
                "Table 7-2: S3-Hive's Four Peer Transport Backends (`PeerBackend` in `peer.rs`)",
                [
                    "Backend Variant",
                    "Transport & Wire Format",
                    "Authentication",
                    "SWIM Gossip?",
                    "Primary Use Case",
                ],
                [
                    [
                        "`PeerBackend::Local`",
                        "In-process `DiskShardStore` (`spawn_blocking`)",
                        "Local OS filesystem",
                        "No (self)",
                        "Host node storage & local multi-node labs",
                    ],
                    [
                        "`PeerBackend::IrohQuic`",
                        "`iroh 1.6` QUIC (`s3-hive/p2p/2`) + `postcard` binary v2",
                        "Ed25519 mutual TLS + `PeerAuthKey` MAC / `join_proof`",
                        "Yes",
                        "Cross-internet NAT/CGNAT peers anywhere in the world",
                    ],
                    [
                        "`PeerBackend::Remote`",
                        "HTTP/1.1 or HTTP/2 over LAN (`/_peer/*`)",
                        "`X-Hive-Auth` keyed-BLAKE3 MAC (±120s window)",
                        "Yes",
                        "Zero-latency home LAN, wired Ethernet, Docker clusters",
                    ],
                    [
                        "`PeerBackend::S3Witness`",
                        "Standard HTTPS S3 REST (`PUT`/`GET`/`HEAD` `.shard`)",
                        "Pure-Rust AWS Signature Version 4 (`AWS4-HMAC-SHA256`)",
                        "No (`false`)",
                        "24/7 offsite zero-knowledge cloud durability & quorum",
                    ],
                ],
            ),
            warning(
                "Clock Skew and the ±120s Replay Window",
                "Because `PeerAuthKey::verify` rejects timestamps more than 120 seconds "
                "away from `Utc::now().timestamp()`, machines in your cluster need "
                "reasonably accurate NTP clocks (within two minutes). Modern macOS, "
                "Linux (`systemd-timesyncd`), and Windows machines stay within tens of "
                "milliseconds automatically. Just keep an eye on an air-gapped "
                "Raspberry Pi with no RTC battery after a blackout: its peer auth will "
                "fail until NTP syncs. S3-Hive intentionally refuses to stretch the "
                "replay window wider, preferring loud `401 Unauthorized` errors over "
                "quiet replay holes.",
            ),
            h2("Quick Recap"),
            bullets(
                [
                    "**NAT-piercing QUIC with Ed25519 identity**: `IrohP2pNode` (`iroh 1.6`, "
                    "`presets::N0`) addresses peers by sealed Ed25519 `EndpointId`, starts "
                    "instantly over encrypted DERP relays, and migrates onto direct "
                    "hole-punched UDP paths mid-stream.",
                    "**Zero-config LAN pairing**: BEP-14 multicast (`239.192.152.143:6772`) "
                    "finds same-Wi-Fi peers even with the internet out, and the ten-line "
                    "UDP `connect(\"8.8.8.8:80\")` trick asks the kernel for your LAN IP "
                    "without sending a single packet.",
                    "**Zero-bloat binary framing**: `s3-hive/p2p/2` wraps `postcard` inside "
                    "an 8-byte `WIRE_MAGIC_V2` (`SH\\x02\\x00`) + length header (capped at "
                    "64 MiB), cutting a 64 KiB shard frame from ~262 KiB JSON down to "
                    "~65.6 KiB (1.002× raw).",
                    "**Quiet delta gossip & mutual MACs**: SWIM `Alive -> Suspect -> Dead` "
                    "plus `incarnation` counters prevent repair storms, `CatalogDigest` "
                    "transfers zero bytes when buckets match, and `PeerAuthKey` "
                    "(`X-Hive-Auth`) guards every RPC with a ±120s constant-time MAC.",
                ]
            ),
            p(
                "Glance back at the bottom row of Table 7-2: `PeerBackend::S3Witness`. "
                "Notice that under `SWIM Gossip?`, it says `No`. Why does S3-Hive "
                "deliberately wire a *dumb, non-gossiping* external S3 bucket into our "
                "self-organizing P2P swarm? To find out, let's revisit the cliffhanger "
                "we left hanging in Chapter 3: the house fire that kills every laptop "
                "at once."
            ),
        ],
    }


def chapter_8() -> dict:
    return {
        "part": 2,
        "part_title": "Zero-Knowledge Cryptography & Peer-to-Peer Swarms",
        "number": 8,
        "title": "The Sealed Offsite Witness: Breaking Correlated Failure with S3",
        "epigraph": (
            "Independent failure rates multiply. Correlated failure rates collapse "
            "down to the single roof over your head. One cheap offsite witness "
            "breaks that spell without handing anyone the keys to your kingdom.",
            "S3-Hive Durability Architecture",
        ),
        "summary": (
            "Remember Chapter 3's sobering math: ten laptops running RS(6, 4) inside "
            "one apartment still hit a ~2-nine real-world durability ceiling because "
            "fire, theft, power surges, and closed laptop lids strike all local "
            "machines together. This chapter introduces S3-Hive's Dumb Encrypted "
            "Cloud Witness (PeerBackend::S3Witness), proves its zero-knowledge "
            "opacity, walks line by line through the pure-Rust AWS Signature Version "
            "4 engine, explains auto-bucket creation and sealed 0o600 witnesses.json "
            "storage, and measures the huge jump in durability and 24/7 read availability."
        ),
        "blocks": [
            p(
                "Back at the end of Chapter 3, we left you with a sobering reality check "
                "from `crates/s3-fly-core/src/durability.rs`. Under textbook Markov math "
                "assuming every drive fails independently, `RS(6, 4)` across ten disks "
                "promises a jaw-dropping **15.9 nines** of annual durability "
                "(`99.99999999999999%`)."
            ),
            p(
                "Yet when `compute_realistic_durability_report` looked at a typical home "
                "swarm (four MacBooks and a Mac mini all sitting under one roof), it hit "
                "the brakes and printed a blunt warning:"
            ),
            code(
                "text",
                "Listing 8-1: Honest correlated-failure warning from durability.rs",
                r"""All shards share 1 failure domain: correlated site/disk loss caps real
durability near ~2 nines; add an offsite peer or Cloud Witness""",
            ),
            p(
                "Two real-life hazards gang up on single-house personal clouds. The "
                "first is **correlated disaster**: putting five copies of your house "
                "deed in five different desk drawers inside the *same* house still loses "
                "everything in one fire, burst pipe, lightning surge, or burglary. When "
                "`distinct_failure_domains == 1`, all those extra drives collapse down "
                "to one physical location, pinning real yearly survival near `1 - 10⁻²` "
                "(~2 nines, or roughly a 1-in-100 bad year)."
            ),
            p(
                "The second hazard is **bedtime correlation**. At 11:30 PM on a Tuesday, "
                "or during a family weekend trip, everybody closes their laptop lids at "
                "the exact same hour. Because `MacLaptop` averages `uptime_score = 0.72` "
                "(`device.rs` line 185), your read quorum stalls right when you're trying "
                "to pull up a boarding pass on your phone at the airport!"
            ),
            p(
                "The obvious answer (dumping everything into AWS S3, Google Drive, or "
                "iCloud) drags you right back into the trap S3-Hive was built to escape: "
                "paying monthly rent on 100% of your terabytes and trusting a cloud "
                "vendor with your family's filenames, folders, and private files. Can we "
                "get **24/7 offsite survival and read quorum for pocket change** while "
                "giving the cloud provider *zero* readable data? Yes! Meet the **Sealed "
                "Offsite Cloud Witness**."
            ),
            analogy(
                "The Safety-Deposit Box That Holds Only Shredded Ciphertext",
                "Suppose you wrote a priceless manuscript and want to protect it from a "
                "house fire, yet you refuse to let a bank manager read a single page. "
                "Instead of dropping the book at the bank, you encrypt every chapter "
                "with AES-256-GCM and run Reed-Solomon `RS(6, 4)` to turn it into ten "
                "identical-looking scrambled strips.\n\n"
                "You keep most of those strips across your home computers and a "
                "relative's Mac across town. Then you rent a tiny bank safety-deposit "
                "box across the country to hold just one or two opaque strips labeled "
                "with meaningless hex names like `ab/ab92f4...shard`.\n\n"
                "That bank stays open 24 hours a day (`uptime_score = 0.999`) on a "
                "different power grid and earthquake zone. Even if the bank gets "
                "subpoenaed, hacked, or peeked at by a nosy employee, all they hold is "
                "one locked fraction of ciphertext that reveals zero filenames, zero "
                "folders, and zero readable bytes.",
            ),
            h2("Architecture of PeerBackend::S3Witness"),
            p(
                "One of the cleanest choices in S3-Hive is that a Cloud Witness needs "
                "**zero custom server software** running in the cloud. You don't rent a "
                "Linux VPS, patch SSH, babysit systemd, or keep a remote S3-Hive daemon "
                "alive. Instead, **`PeerBackend::S3Witness`** (`crates/s3-fly-swarm/src/peer.rs`) "
                "turns *any* plain S3-compatible bucket (Backblaze B2, Cloudflare R2, "
                "AWS S3, Hetzner Object Storage, MinIO, or even a friend's S3-Hive node) "
                "into a first-class member of your placement ring."
            ),
            code(
                "rust",
                "Listing 8-2: S3WitnessConfig and CloudWitness hardware registration (peer.rs & organism.rs)",
                r"""// crates/s3-fly-swarm/src/peer.rs
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct S3WitnessConfig {
    pub node_id: String,
    pub endpoint: String,
    pub bucket: String,
    #[serde(default)]
    pub prefix: String,
    #[serde(default = "default_witness_region")]
    pub region: String,
    pub access_key: String,
    pub secret_key: String,
    #[serde(default = "default_witness_zone")]
    pub zone: String,
}

impl S3WitnessConfig {
    pub fn shard_uri(&self, hash: &str) -> String {
        let pfx = self.prefix.trim().trim_matches('/');
        let sub = &hash[..2.min(hash.len())];
        if pfx.is_empty() {
            format!("/{}/shards/{sub}/{hash}.shard", self.bucket.trim())
        } else {
            format!("/{}/{pfx}/shards/{sub}/{hash}.shard", self.bucket.trim())
        }
    }
}

// crates/s3-fly-swarm/src/organism.rs
let mut info = NodeInfo::new(
    &node_id,
    format!("s3://{}/{}", cfg.host_header(), cfg.bucket),
    &cfg.zone,
);
info.device_profile = DeviceProfile::preset(
    DeviceClass::CloudWitness,
    format!("S3 Witness ({})", cfg.bucket),
    0.2,
);""",
            ),
            p(
                "Take a look at the hardware profile S3-Hive gives `DeviceClass::CloudWitness` "
                "in `crates/s3-fly-core/src/device.rs`:"
            ),
            bullets(
                [
                    "**`uptime_score = 0.999`**: 99.9% round-the-clock availability. It "
                    "never closes its lid at midnight and never runs out of battery.",
                    "**`base_afr = 0.005`**: 0.5% annual failure rate, the lowest of any "
                    "device class in S3-Hive (beating both `MacDesktop`'s 0.8% and "
                    "`MacLaptop`'s 1.1%).",
                    "**`base_weight = 0.99`**: Second only to `MacDesktop`'s `1.00`, with "
                    "`age_years = 0.2` and `storage_eligible = true`.",
                    "**Distinct Failure Zone (`zone`, like `offsite-b2` or `cloud-witness`)**: "
                    "Because Pass 1 of `select_placement_nodes` (`placement.rs`) maximizes "
                    "**zone diversity first** (picking one node from every distinct "
                    "failure domain before placing a second shard anywhere), every striped "
                    "file automatically lands at least one encrypted shard in each "
                    "attached Cloud Witness zone.",
                ]
            ),
            p(
                "Even better, check out what happens when you *read* files back. Inside "
                "`rank_peers_for_read` (`placement.rs`), ant-colony pheromone routing "
                "scores peers using `latency_factor = 1.0 / (1.0 + ewma_rtt_ms / 10.0)`. "
                "Because your local Macs on Wi-Fi reply in 1 to 3 ms while an offsite B2 "
                "or R2 bucket replies in 35 to 80 ms, normal everyday reads automatically "
                "grab their `k` shards from **free, instant local LAN peers**, leaving "
                "your cloud egress bill near zero! The witness only steps in when local "
                "laptops are asleep, dead, or away from home, or when Macrophage healing "
                "needs a clean parity shard after local bit-rot."
            ),
            h2("Proving Zero-Knowledge Opacity on the Witness"),
            p(
                "How do you know for sure that wiring up an AWS S3 or Backblaze B2 "
                "bucket never leaks your private life to the cloud vendor? Look at the "
                "hard protocol wall inside `PeerHandle` (`crates/s3-fly-swarm/src/peer.rs`):"
            ),
            code(
                "rust",
                "Listing 8-3: Hard protocol exclusion of S3Witness from SWIM catalog gossip (peer.rs)",
                r"""/// True if this peer participates in SWIM gossip (false for local stores and dumb S3 Witness buckets).
pub fn is_gossip_peer(&self) -> bool {
    matches!(
        self.backend,
        PeerBackend::Remote { .. } | PeerBackend::IrohQuic { .. }
    )
}

pub async fn gossip_exchange(&self, msg: &GossipMessage) -> Result<GossipMessage> {
    // ...
    match &self.backend {
        PeerBackend::Local(_) | PeerBackend::S3Witness { .. } => {
            Err(S3FlyError::InvalidArgument("peer does not run SWIM gossip".into()))
        }
        // ...
    }
}""",
            ),
            p(
                "Pair that code with Chapter 5's encrypt-before-sharding pipeline, and "
                "you get four stacked layers of zero-knowledge protection:"
            ),
            bullets(
                [
                    "**1. Zero Catalog or Filename Exposure**: Because `is_gossip_peer()` "
                    "returns `false`, `gossip_tick` only ever sends `ping_rtt_ms()` "
                    "(`HEAD /{bucket}`) to check liveness and *never* calls `gossip_exchange`. "
                    "The cloud bucket never sees a `CatalogSnapshot`, never receives a "
                    "`MetadataTorrent`, and never learns a single bucket name, folder path, "
                    "filename, tag, or metadata field from your hive.",
                    "**2. Content-Addressed Hash Paths Only**: Every shard written to the "
                    "witness lands at `/{bucket}/[prefix/]shards/{hash[..2]}/{hash}.shard` "
                    "(256 two-hex-char subdirectories, just like Git and DiskShardStore). "
                    "That hash is the BLAKE3 digest of an *already-encrypted* Reed-Solomon "
                    "shard, revealing zero link to plaintext hashes or filenames.",
                    "**3. Sub-Threshold Erasure Fraction**: Under Pass 1 zone-diverse "
                    "placement, one Cloud Witness zone holds at most **1 of `k + m` shards** "
                    "per stripe (for example, 1 of 10 shards in `RS(6, 4)`). Even if "
                    "encryption weren't turned on (and it always is for Private Vaults), "
                    "1 shard of a `k = 6` stripe can't reconstruct anything without 5 more "
                    "shards sitting back on your private home devices.",
                    "**4. AES-256-GCM Ciphertext Before Sharding**: Every byte inside that "
                    "`.shard` file is a GF(2⁸) linear mix of AES-256-GCM ciphertext locked "
                    "under your Swarm Group epoch key (Common) or your 128-bit Argon2id "
                    "`PersonalVaultKey` (Private Vault). To the cloud vendor, your bucket "
                    "looks like a flat folder of random static blobs.",
                ]
            ),
            h2("Pure-Rust AWS Signature Version 4 (sign_sigv4_headers)"),
            analogy(
                "Plain-English Intuition: Why AWS Chains Four Stamps Instead of Using One Master Key",
                "If you've never looked under the hood of AWS S3 authentication, "
                "**Signature Version 4 (`AWS4-HMAC-SHA256`)** can look intimidating at "
                "first glance. In plain English, it works just like a smart hotel "
                "security desk.\n\n"
                "First, you never send your master `SecretKey` across the internet. You "
                "don't even use your master key directly to stamp every request! "
                "Instead, each morning you run your master key through four quick "
                "one-way stamps (HMAC-SHA256) to mint a single-day, single-region, "
                "single-service disposable key: fold in today's date (`kDate`), fold in "
                "the datacenter region (`kRegion`), fold in the service `"
                "\"s3\"` (`kService`), and finish with `\"aws4_request\"` (`kSigning`). "
                "Even if a bug leaked today's `kSigning` key, it wouldn't work tomorrow "
                "or in any other region.\n\n"
                "Second, you write a strict summary of your exact HTTP request (the "
                "verb, path, key headers, and the SHA-256 fingerprint of the file body) "
                "called a `CanonicalRequest`. You hash that summary into a short "
                "`StringToSign`, stamp it with today's `kSigning` key, and mail the "
                "64-character signature in the `Authorization` header. When Backblaze "
                "or AWS receives your request, it repeats the exact same recipe; if "
                "the two stamps match, it knows the request is genuinely yours and "
                "wasn't tweaked in transit.",
            ),
            p(
                "You might assume talking to AWS S3, Backblaze B2, Cloudflare R2, and "
                "Hetzner Object Storage means dragging in the massive `aws-sdk-s3` "
                "dependency tree (hundreds of crates!). S3-Hive skips all that weight. "
                "Because a witness only uses three standard REST verbs (`PUT` shard, "
                "`GET` shard, `HEAD` bucket, plus an occasional `PUT` bucket to "
                "auto-create it), S3-Hive implements authentic **AWS Signature Version 4 "
                "(`AWS4-HMAC-SHA256`)** from scratch in ~110 lines of clean, zero-unsafe "
                "Rust inside `crates/s3-fly-core/src/crypto.rs`."
            ),
            p(
                "Best of all, that *exact same* SigV4 engine works in **both directions**: "
                "outbound client signing (`sign_sigv4_headers`) when S3-Hive talks to "
                "remote Cloud Witnesses, and inbound server verification "
                "(`verify_sigv4_header` and `verify_presigned_query`) when `aws s3`, "
                "`rclone`, and `restic` talk to S3-Hive itself."
            ),
            code(
                "text",
                "Listing 8-4: The Four-Step AWS SigV4 Key Derivation & Signing Pipeline",
                r"""  SecretKey ("wJalr...")
       |
       v  HMAC-SHA256("AWS4" || SecretKey, "20261205")
    kDate
       |
       v  HMAC-SHA256(kDate, region="us-west-004")
    kRegion
       |
       v  HMAC-SHA256(kRegion, "s3")
    kService
       |
       v  HMAC-SHA256(kService, "aws4_request")
    kSigning  -----------------------------------------------------+
                                                                   |
  CanonicalRequest =                                               |
    "PUT\n"                                                        |
    "/my-shards/shards/ab/ab92...shard\n"                          |
    "\n"                                   (canonical_query)       |
    "host:s3.us-west-004.backblazeb2.com\n"                        |
    "x-amz-content-sha256:<sha256(body)>\n"                        |
    "x-amz-date:20261205T151500Z\n\n"                              |
    "host;x-amz-content-sha256;x-amz-date\n" (SignedHeaders)       |
    "<sha256(body)>"                                               |
       |                                                           |
       v  StringToSign = "AWS4-HMAC-SHA256\n"                      |
                         "20261205T151500Z\n"                      |
                         "20261205/us-west-004/s3/aws4_request\n"  |
                         SHA256(CanonicalRequest)                  |
       |                                                           v
       +--------------> HMAC-SHA256(kSigning, StringToSign) -> Sig (64 hex)""",
            ),
            code(
                "rust",
                "Listing 8-5: Pure-Rust SigV4 key derivation and header signing (crates/s3-fly-core/src/crypto.rs)",
                r"""pub fn derive_sigv4_signing_key(secret_key: &str, date_stamp: &str, region: &str) -> Vec<u8> {
    let k_date = hmac_sha256(format!("AWS4{secret_key}").as_bytes(), date_stamp.as_bytes());
    let k_region = hmac_sha256(&k_date, region.as_bytes());
    let k_service = hmac_sha256(&k_region, b"s3");
    hmac_sha256(&k_service, b"aws4_request")
}

pub fn sign_sigv4_headers(
    method: &str,
    canonical_uri: &str,
    canonical_query: &str,
    host: &str,
    payload: &[u8],
    creds: &SigV4Credentials,
    now: DateTime<Utc>,
) -> BTreeMap<String, String> {
    let amz_date = now.format("%Y%m%dT%H%M%SZ").to_string();
    let date_stamp = now.format("%Y%m%d").to_string();
    let payload_hash = sha256_hex(payload);

    let normalized_uri = {
        let decoded = percent_encoding::percent_decode_str(canonical_uri).decode_utf8_lossy();
        utf8_percent_encode(&decoded, AWS_PATH_ENCODE_SET).to_string()
    };

    let signed_headers = "host;x-amz-content-sha256;x-amz-date";
    let canonical_headers = format!(
        "host:{host}\nx-amz-content-sha256:{payload_hash}\nx-amz-date:{amz_date}\n"
    );
    let canonical_request = format!(
        "{method}\n{normalized_uri}\n{canonical_query}\n{canonical_headers}\n{signed_headers}\n{payload_hash}"
    );
    let scope = format!("{date_stamp}/{}/s3/aws4_request", creds.region);
    let string_to_sign = format!(
        "AWS4-HMAC-SHA256\n{amz_date}\n{scope}\n{}",
        sha256_hex(canonical_request.as_bytes())
    );
    let signing_key = derive_sigv4_signing_key(&creds.secret_key, &date_stamp, &creds.region);
    let signature = hex::encode(hmac_sha256(&signing_key, string_to_sign.as_bytes()));

    let authorization = format!(
        "AWS4-HMAC-SHA256 Credential={}/{scope}, SignedHeaders={signed_headers}, Signature={signature}",
        creds.access_key
    );

    let mut out = BTreeMap::new();
    out.insert("host".to_string(), host.to_string());
    out.insert("x-amz-date".to_string(), amz_date);
    out.insert("x-amz-content-sha256".to_string(), payload_hash);
    out.insert("authorization".to_string(), authorization);
    out
}""",
            ),
            h3("Operational Polish: 404 Auto-Bucket Creation, Health Probes & Sealed Credentials"),
            p(
                "Getting SigV4 math right is only half the job. Making cloud witnesses "
                "genuinely pleasant to run day after day means handling four gritty "
                "real-world quirks inside `peer.rs` and `organism.rs`:"
            ),
            bullets(
                [
                    "**Auto-Bucket Creation on HTTP 404 Retry (`s3_witness_put`)**: If you "
                    "attach a brand-new MinIO, Hetzner, or friend's S3-Hive endpoint "
                    "without manually pre-creating the witness bucket, the first shard "
                    "`PUT` comes back `404 NoSuchBucket`. Instead of failing your upload, "
                    "`s3_witness_put` automatically signs a `PUT /{bucket}` creation call, "
                    "fires it, re-signs the shard `PUT` with a fresh timestamp, and retries "
                    "once on its own.",
                    "**Non-Destructive `HEAD` Liveness Probes (`ping_rtt_ms`)**: During "
                    "SWIM liveness ticks, a witness answers a signed `HEAD /{bucket}` call "
                    "(0 bytes transferred). Check line 534 of `peer.rs`: status codes `200`, "
                    "`204`, *and* `404` all count as alive! Why accept `404`? Because it "
                    "proves the S3 server is reachable and your keys are valid, and the "
                    "bucket just hasn't received its first auto-created shard yet.",
                    "**Not Double-Sending the `host` Header**: `reqwest` fills in the HTTP "
                    "`Host` header from the URL automatically. Adding a second `host` header "
                    "makes strict S3 proxies reject the call with `400 Bad Request`. So "
                    "`s3_witness_put`, `get_shard_raw`, and `ping_rtt_ms` include `host` "
                    "inside the SigV4 calculation while skipping `if k != \"host\"` when "
                    "copying headers onto `reqwest`.",
                    "**Sealed `witnesses.json` (`0o600`) & Redacted API Views**: Witness "
                    "keys never touch disk in plaintext. `save_s3_witnesses` seals the "
                    "whole `BTreeMap<String, S3WitnessConfig>` through "
                    "`seal_secret_file(data_dir, &path, \"s3-witnesses\", &json)` using "
                    "Chapter 5's `S3HIVE-SEALED-V2:` envelope. Meanwhile, `GET /_fly/witnesses` "
                    "converts every entry into an `S3WitnessView` that strips `secret_key` "
                    "completely and trims `access_key` to its first 6 characters (`AKIA4X…`).",
                ]
            ),
            code(
                "bash",
                "Listing 8-6: Attaching a zero-knowledge Backblaze B2 or Cloudflare R2 Cloud Witness via CLI or REST",
                r"""# Option 1: Attach at startup via CLI flag
# Format: id|endpoint|bucket|access_key|secret_key[|region][|zone][|prefix]
s3-fly-server --node-id mac-studio-home \
  --s3-witness "b2-offsite|https://s3.us-west-004.backblazeb2.com|\
hive-witness-shards|004a9f...|K004...|us-west-004|offsite-b2|family"

# Option 2: Hot-attach live via REST API (sealed into 0o600 witnesses.json)
curl -X POST http://127.0.0.1:9000/_fly/witnesses \
  -H 'Content-Type: application/json' \
  -d '{
    "node_id": "r2-offsite",
    "endpoint": "https://<account-id>.r2.cloudflarestorage.com",
    "bucket": "s3hive-parity",
    "region": "auto",
    "zone": "offsite-r2",
    "access_key": "c9f1...",
    "secret_key": "8e4b..."
  }'""",
            ),
            h2("The Quantitative Leap: Breaking the 2-Nine House-Fire Ceiling"),
            p(
                "Before we plug numbers into the equations, let's translate 'nines' into "
                "gut-level human odds. **2 nines** (99%) means roughly a 1-in-100 chance "
                "of losing data in a given year (way too scary for baby photos!). **4 nines** "
                "(99.99%) drops that to 1-in-10,000, a hundred times safer. **11 nines** "
                "(99.999999999%) puts you right alongside enterprise cloud object stores."
            ),
            p(
                "Let's run real topologies through `compute_realistic_durability_report` "
                "(`crates/s3-fly-core/src/durability.rs`) to see how much attaching one "
                "or two offsite Cloud Witnesses boosts both **correlated annual "
                "durability** and **24/7 read availability**. For `D = distinct_failure_domains` "
                "independent locations and an `RS(k, m)` profile (`n = k + m`), S3-Hive "
                "caps realistic durability with an explicit correlated-failure floor:"
            ),
            eq(
                "P<sub>loss,eff</sub> = max(P<sub>Markov,IID</sub>,&nbsp; P<sub>floor</sub>(D)), &nbsp;&nbsp;where&nbsp; "
                "P<sub>floor</sub>(1) = 10<sup>&minus;2</sup>,&nbsp; "
                "P<sub>floor</sub>(2) = 10<sup>&minus;4</sup>,&nbsp; "
                "P<sub>floor</sub>(3..k&minus;1) = 10<sup>&minus;5</sup>,&nbsp; "
                "P<sub>floor</sub>(D &ge; k) = 10<sup>&minus;min(12.5,&nbsp; N<sub>IID</sub> &times; (0.65 + 0.35 &times; D/n))</sup>",
                "Correlated-failure ceiling in durability.rs: adding independent offsite zones unlocks orders-of-magnitude higher effective nines.",
            ),
            p(
                "The availability jump is just as dramatic. Instead of pretending sleepy "
                "laptops act like 99.9%-uptime rack servers, S3-Hive runs an exact "
                "**Poisson-Binomial dynamic program** (`durability.rs` lines 163 to 190). "
                "In plain English, it takes each device's real awake probability "
                "`u₁, u₂, …, uₙ` and asks: *at any random hour of the night, what are "
                "the odds that enough hosts are awake together to hand back at least `k` "
                "shards?*"
            ),
            eq(
                "A<sub>quorum</sub> = 1 &minus; &Sigma;<sub>f = n&minus;k+1</sub><sup>n</sup> P(exactly f of n hosts offline simultaneously), &nbsp;&nbsp; N<sub>avail</sub> = &minus;log<sub>10</sub>(1 &minus; A<sub>quorum</sub>)",
                "Exact Poisson-Binomial quorum read availability across mixed laptops (0.72), desktops (0.99), and Cloud Witnesses (0.999).",
            ),
            table(
                "Table 8-1: Durability, Availability, and Monthly Cloud Cost Across Home Topologies (RS(3, 2) on 1 TB Logical Data)",
                [
                    "Colony Topology",
                    "Distinct Zones (`D`)",
                    "Effective Durability",
                    "24/7 Read Availability",
                    "Witness Cloud Storage & Cost*",
                ],
                [
                    [
                        "5 MacBooks in 1 house (`uptime = 0.72`)",
                        "1",
                        "~2.0 nines (house-fire ceiling!)",
                        "86.2% (0.86 nines: stalls at night!)",
                        "0 GB · $0.00 / mo",
                    ],
                    [
                        "1 Mac mini (`0.99`) + 4 MacBooks in 1 house",
                        "1",
                        "~2.0 nines (still 1 roof!)",
                        "94.0% (1.22 nines)",
                        "0 GB · $0.00 / mo",
                    ],
                    [
                        "1 Mac mini + 3 MacBooks + **1 Cloud Witness (`0.999`)**",
                        "2",
                        "**4.0 nines** (100× safer!)",
                        "98.8% (1.93 nines)",
                        "~333 GB · ~$2.00 / mo (B2)",
                    ],
                    [
                        "1 Mac mini + 2 MacBooks + **2 Cloud Witnesses** (B2 + R2)",
                        "3 (≥ `k = 3`!)",
                        "**> 9.5 nines** (multi-site survival)",
                        "99.95% (3.3 nines)",
                        "~667 GB · ~$4 to $7 / mo",
                    ],
                    [
                        "Multi-home family swarm (3 houses) + **2 Cloud Witnesses** (B2 + Hetzner)",
                        "5 (`D = n`)",
                        "**11 to 12.5 nines** (enterprise SLA!)",
                        "**> 99.999%** (> 5 nines)",
                        "~667 GB · ~$4 to $5 / mo",
                    ],
                ],
            ),
            p(
                "*Cost note*: Under `RS(3, 2)` across 5 nodes, each witness stores only "
                "`1 / k = 1/3` of your dataset (333 GB per 1 TB of photos). Under "
                "`RS(6, 4)` across 10 nodes, it drops to just `1 / 6 = 167 GB` per 1 TB! "
                "At Backblaze B2's $6/TB-month (~$0.006/GB) or Hetzner Object Storage's "
                "~€5/TB-month, one offsite witness guarding an entire 1 TB family archive "
                "under `RS(6, 4)` runs about **$1.00 per month**. And Cloudflare R2 "
                "charges **$0.00 egress** if you ever have to restore after a disaster."
            ),
            h3("Worked Example: A Midnight Private-Vault Read Under Sleeping Laptops"),
            p(
                "Let's watch every piece of Part II click together in one real-world "
                "moment. Suppose you run a 5-node `RS(3, 2)` family hive: 1 always-on "
                "Mac mini at home, 3 MacBooks, and 1 Backblaze B2 Cloud Witness in "
                "`zone = \"offsite-b2\"`. At 1:15 AM from a hotel room, you open your "
                "MacBook Air to grab `taxes/2026-return.pdf` from your **Private Vault**:"
            ),
            bullets(
                [
                    "**1. Identity & Key Resolution**: Your MacBook Air unseals its local "
                    "`vault.phrase` (Argon2id -> `PersonalVaultKey`), passes "
                    "`ViewerContext::can_view_object`, and decrypts `encrypted_key_b64` "
                    "back to `taxes/2026-return.pdf` so it can rebuild the exact stripe "
                    "AAD `my-vault/taxes/2026-return.pdf/v1#s=0`.",
                    "**2. Hedged Quorum Fanout**: Two of the family's three MacBooks are "
                    "closed and asleep at 1:15 AM. Your MacBook Air reads Shard #1 right "
                    "off its own disk (0.3 ms), dials the home Mac mini through two NATs "
                    "over `iroh 1.6` QUIC (`s3-hive/p2p/2`, binary `postcard` frame + "
                    "`PeerAuthKey` MAC) to grab Shard #2 (~24 ms), and fires a signed "
                    "SigV4 `GET /hive-witness-shards/family/shards/ab/ab92...shard` to "
                    "Backblaze B2 to pull Parity Shard #3 (~48 ms).",
                    "**3. Zero-Knowledge Reconstruction**: All three shards pass BLAKE3 "
                    "verification (`blake3_hex(&bytes) == expected_hash`). `erasure::decode` "
                    "rebuilds the ciphertext stripe from 2 data shards plus 1 parity shard, "
                    "AES-256-GCM verifies the tag and AAD, and your tax return opens on "
                    "screen in **under 55 milliseconds**. Meanwhile, Backblaze B2 still "
                    "hasn't the slightest clue whether it just handed you a tax return, "
                    "a baby video, or a Linux ISO.",
                ]
            ),
            table(
                "Table 8-2: Compatible S3 Cloud Witness Providers Tested Against S3-Hive's Pure-Rust SigV4 Engine",
                [
                    "Provider",
                    "Typical Endpoint Pattern",
                    "Region Setting",
                    "Key Advantage for S3-Hive",
                ],
                [
                    [
                        "Backblaze B2",
                        "`https://s3.us-west-004.backblazeb2.com`",
                        "`us-west-004` (match bucket)",
                        "~$6/TB-mo, 3× free egress, rock-solid SigV4",
                    ],
                    [
                        "Cloudflare R2",
                        "`https://<acct>.r2.cloudflarestorage.com`",
                        "`auto`",
                        "10 GB free tier + **$0 egress** during disaster healing",
                    ],
                    [
                        "Hetzner Object Storage",
                        "`https://fsn1.your-objectstorage.com`",
                        "`fsn1` / `nbg1` / `hel1`",
                        "Low flat European pricing, strong GDPR jurisdiction",
                    ],
                    [
                        "AWS S3",
                        "`https://s3.us-east-1.amazonaws.com`",
                        "`us-east-1` (etc.)",
                        "Gold-standard 11-nines underlying infrastructure",
                    ],
                    [
                        "Self-Hosted MinIO / Friend's S3-Hive",
                        "`http://nas.friend.example:9000`",
                        "`us-east-1`",
                        "$0/mo reciprocal offsite witness with a trusted friend!",
                    ],
                ],
            ),
            clever(
                "Reciprocal Friend Witnesses: The Zero-Dollar Offsite Backup Pact",
                "Check out the last row of Table 8-2. Because S3-Hive itself runs an "
                "authentic AWS SigV4 S3 server, **your best friend's S3-Hive node in "
                "another city can act as your `PeerBackend::S3Witness`, and your Mac "
                "mini can act as theirs!**\n\n"
                "Neither of you can read the other's files, filenames, or catalogs. "
                "Each of you simply sets aside a capped slice of spare disk "
                "(`storage_quota_bytes`) to hold encrypted `.shard` blobs in a separate "
                "city for literally zero dollars a month.",
            ),
            h2("Quick Recap"),
            bullets(
                [
                    "**Breaking the single-roof ceiling**: Even ten drives in one home "
                    "cap out near ~2 nines against fire or theft, and sleeping laptops "
                    "hurt nighttime read quorum. Adding one offsite witness jumps "
                    "durability 100× to 4.0 nines (and 2 witnesses push past 9.5 nines).",
                    "**Zero custom cloud servers**: `PeerBackend::S3Witness` talks straight "
                    "to any commodity S3 bucket (B2, R2, AWS, Hetzner, MinIO, or a friend's "
                    "S3-Hive) with `uptime_score = 0.999` and `base_afr = 0.005`, while "
                    "latency-aware reads keep everyday traffic on your free local LAN.",
                    "**Four-layer zero-knowledge guarantee**: `is_gossip_peer() == false` "
                    "keeps catalogs and filenames off the witness completely, leaving only "
                    "sub-quorum, content-addressed `.shard` blobs of AES-256-GCM ciphertext.",
                    "**Pure-Rust AWS SigV4 & smooth operations**: ~110 lines of zero-unsafe "
                    "Rust (`derive_sigv4_signing_key`, `sign_sigv4_headers`) handle both "
                    "outbound witnesses and inbound S3 tools, complete with 404 auto-bucket "
                    "creation, non-destructive `HEAD` probes, and `0o600` sealed `witnesses.json`.",
                ]
            ),
            h2("Part II Retrospect: From Isolated Disks to a Zero-Knowledge Swarm"),
            p(
                "Take a step back and look at what we've built together across Chapters "
                "5 through 8. Every file enters one of three strict lanes (`Common`, "
                "`PrivateVault`, `LocalOnly`). Private Vault phrases pack 128 bits of "
                "bias-free OS entropy stretched through memory-hard Argon2id "
                "(`16 MiB, t=2, p=1`), scrub themselves from RAM via `ZeroizeOnDrop`, "
                "and lock down at rest inside `0o600` `S3HIVE-SEALED-V2:` host keystores."
            ),
            p(
                "Stripes get encrypted *before* Reed-Solomon sharding with exact "
                "context-bound AAD, while private filenames disappear behind "
                "`vault/<24hex>.enc` aliases. Devices join Swarm Groups with `s3fly://join?...` "
                "magnet links or Argon2id passphrases, sync 16 KiB Merkle-verified "
                "`MetadataTorrent` catalogs, welcome guests with tight `PollinatorPass` "
                "badges, and lock out stolen laptops with fresh-entropy `key_epoch` "
                "rotation."
            ),
            p(
                "Down on the wire, packets pierce residential NATs over `iroh 1.6` QUIC "
                "in <1.02× binary `postcard` frames, stay quiet via `CatalogDigest` "
                "delta gossip under ±120s `X-Hive-Auth` MACs, and survive house fires "
                "thanks to zero-knowledge AWS SigV4 Cloud Witnesses."
            ),
            p(
                "Still, a living storage swarm is only as tough as its **autonomous "
                "metabolism** once it's been running for months on end. Hard drives "
                "quietly flip bits, older laptops wear down along the bathtub curve, "
                "popular videos go viral on the home Wi-Fi, and ransomware tries to "
                "wipe whole buckets in milliseconds. In Part III, we step inside "
                "S3-Hive's biological runtime: its Adaptive Immune System, Macrophage "
                "self-healing, LEDBAT repair pacing, Youth Migration, and Neuro-Endocrine "
                "AI Cortex."
            ),
        ],
    }


def get_chapters() -> list[dict]:
    return [
        chapter_5(),
        chapter_6(),
        chapter_7(),
        chapter_8(),
    ]
