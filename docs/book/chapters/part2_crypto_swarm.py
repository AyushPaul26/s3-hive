"""
Part II of "Designing Bio-Distributed Object Storage: Inside S3-Hive":
Zero-Knowledge Cryptography & Peer-to-Peer Swarms (Chapters 5–8).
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
        "title": "The Blind Courier — Three Privacy Lanes & Zero-Knowledge Vaults",
        "epigraph": (
            "Security is not a feature you paint onto a storage system after the "
            "shards have already left the machine; it is the boundary that decides "
            "which bytes are allowed to become legible, and to whom.",
            "Design Principle of S3-Hive",
        ),
        "summary": (
            "Personal and family storage swarms collapse the moment users have to "
            "choose between pooling hardware and keeping private documents private. "
            "This chapter dissects S3-Hive's three strict per-file privacy lanes "
            "(Common, Private Vault, and Local Only), traces 128-bit Argon2id key "
            "derivation inside PersonalVaultKey, proves why encrypt-before-sharding "
            "AES-256-GCM AEAD turns peer laptops into blind couriers, and examines "
            "the sealed 0o600 host keystore alongside S3-Hive's explicit threat model."
        ),
        "blocks": [
            p(
                "In Part I, we taught a collection of ordinary Macs, Linux boxes, and "
                "aging desktops how to behave like a single durable storage organism. "
                "By slicing every object into 4 MiB stripes, encoding each stripe with "
                "Reed-Solomon `RS(6, 4)`, and scattering shards across distinct "
                "failure domains via weighted Rendezvous hashing, we solved the "
                "reliability half of personal cloud storage. Yet the moment you invite "
                "a spouse, a sibling, or a studio teammate to pool their spare disk "
                "space into your hive, you collide head-on with the social half of "
                "the problem: *trust is never uniform*."
            ),
            p(
                "You enthusiastically want your family's vacation videos, shared "
                "recipes, and project media to be browsable on every computer in the "
                "house. You emphatically do *not* want your tax returns, passport "
                "scans, medical records, or SSH private keys appearing in your "
                "teenager's search bar—even though you still desperately want your "
                "teenager's idle 1 TB NVMe drive to hold erasure-coded parity shards "
                "of those exact files so your own laptop dying does not erase your "
                "financial history. Conversely, there are scratch builds, raw browser "
                "caches, and machine-specific secrets that should never cross a "
                "network interface at all, even in ciphertext."
            ),
            p(
                "Most self-hosted storage systems bolt privacy on as an afterthought: "
                "an ACL table in a central SQL database, a boolean `is_private` flag "
                "checked only in a web frontend, or a single cluster-wide encryption "
                "key shared by every node. Every one of those designs fails the moment "
                "a peer device inspects its own disk or runs a modified client. "
                "S3-Hive rejects ACL-only secrecy and replaces it with **cryptographic "
                "lane isolation**—turning fellow colony machines into *blind couriers* "
                "that store, verify, and heal your private bytes without ever knowing "
                "what those bytes say or even what the files are named."
            ),
            analogy(
                "The Community Bulletin Board, the Diplomatic Pouch, and the Desk Drawer",
                "Picture a busy household or small creative studio with three distinct "
                "ways of handling paper documents.\n\n"
                "**Common** is the glass-fronted community bulletin board in the "
                "hallway: everyone in the household has a copy of the hallway key, "
                "can read every pinned flyer, can search through them, and can pin up "
                "new photos for the group. Even invited guests can be handed a "
                "temporary visitor badge to look at the board.\n\n"
                "**Private Vault** is a tamper-evident diplomatic pouch sealed with "
                "your personal wax signet and locked with a cipher only you carry in "
                "your head. You hand copies of torn-up pieces of that pouch to your "
                "family members to keep in their safes so that if your briefcase is "
                "stolen, you can collect six of the ten sealed fragments and "
                "reassemble your documents. Your family members are loyal couriers: "
                "they can weigh each envelope and verify its wax seal hasn't cracked "
                "(BLAKE3), yet they cannot read a single word inside—not even the "
                "title written on the folder.\n\n"
                "**Local Only** is your locked desk drawer bolted to your own study "
                "floor. It never leaves the room, never enters a courier's bag, and "
                "never appears on any household ledger.",
            ),
            h2("Three Strict Per-File Storage Lanes"),
            p(
                "In S3-Hive, privacy is not merely a bucket-level convention; it is a "
                "first-class per-object invariant modeled by the `StorageVisibility` "
                "enum in `crates/s3-fly-core/src/types.rs`. Every bucket declares a "
                "default visibility (`BucketConfig::visibility`), and every individual "
                "`ObjectMetadata` record carries an immutable `storage_scope` lane "
                "assigned at upload time. Uploading a file into one lane keeps it "
                "strictly isolated from the other two lanes across storage encryption, "
                "peer gossip, BitTorrent group sync, folder browsing, and full-text "
                "search."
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
                "Notice the quiet elegance of `replicates_to_group()`. Both `Common` "
                "and `PrivateVault` return `true`, which means both lanes harvest the "
                "full multi-device durability of the colony's Reed-Solomon swarm and "
                "offsite witnesses. Only `LocalOnly` returns `false`, instructing both "
                "SWIM catalog gossip (`export_gossip_catalog_filtered`) and Swarm Group "
                "`MetadataTorrent` serialization (`GroupRegistry::slice_catalog_for_group`) "
                "to drop the object completely before a single byte touches a network "
                "socket."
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
                "A common mistake in distributed systems is treating cryptography and "
                "access control as mutually exclusive—relying solely on API checks "
                "('trust the router') or solely on encryption ('let guests enumerate "
                "opaque blobs and watch decrypt fail'). S3-Hive enforces **both** "
                "layers independently. Cryptography guarantees that a rogue peer "
                "reading its own `shards/` directory or snooping on gossip traffic "
                "cannot recover plaintext bytes or vault filenames. Simultaneously, "
                "the local node's API and Web UI enforce `ViewerContext::can_view_object` "
                "on every read, browse, search, and range-seek path so that a visitor "
                "or secondary viewer cannot even *enumerate* private metadata when "
                "sharing a host's HTTP gateway."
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
                "zero-knowledge private file — only visible & decryptable by its uploader".into()
            }
            StorageVisibility::LocalOnly => {
                "local-only file — restricted to the host device owner".into()
            }
            StorageVisibility::Common => {
                "this Pollinator Pass does not grant access to this space".into()
            }
        }));
    }
    if let Some(owner) = &meta.vault_owner_id {
        if owner != &self.vault_owner_id() {
            return Err(S3FlyError::AccessDenied(
                "zero-knowledge private vault object — owned by another member's personal key".into(),
            ));
        }
    }
    Ok(())
}""",
            ),
            p(
                "Look closely at the second guard inside `enforce_viewer_read_boundary`. "
                "Even if the local device owner (`QueenOwner`) attempts to issue a raw "
                "S3 `GET` against a replicated `vault/<24hex>.enc` object whose "
                "`vault_owner_id` belongs to another family member, the organism "
                "short-circuits with `S3FlyError::AccessDenied` before touching the L1 "
                "hot cache or issuing a single shard fetch. And even if someone "
                "commented out that check and compiled a malicious binary, the local "
                "node still does not possess the uploader's `PersonalVaultKey`—AES-256-GCM "
                "authentication would fail immediately upon decryption."
            ),
            h2("Inside PersonalVaultKey: 128-Bit Phrases and Argon2id Hardening"),
            p(
                "How should a human being back up the master key to their zero-knowledge "
                "vault? A raw 64-character hexadecimal string like `9f4a...7c1b` is "
                "hostile to transcribe onto paper and error-prone to type into a new "
                "MacBook after a house fire. Conversely, letting users pick an arbitrary "
                "password like `FamilyCloud2026!` invites catastrophic offline brute-force "
                "cracking the moment an attacker obtains a single encrypted catalog "
                "entry or shard."
            ),
            p(
                "S3-Hive solves this tension in `crates/s3-fly-core/src/crypto.rs` using "
                "a **curated 256-word phonetic nature vocabulary** (`VAULT_WORDS`: from "
                "`acorn`, `agate`, `alder` through `phoenix`, `pine`, `plover`, `plum`, "
                "`pollen`). Because the vocabulary size is an exact power of two "
                "(`|V| = 256 = 2^8`), mapping a single uniform random byte from the "
                "operating system's CSPRNG (`OsRng`) directly onto `VAULT_WORDS[b as usize]` "
                "introduces **zero modulo bias**. Drawing 16 independent bytes yields "
                "a 16-word hyphenated recovery phrase with full 128-bit cryptographic "
                "entropy:"
            ),
            eq(
                "H = 16 &times; log<sub>2</sub>(256) = 16 &times; 8 = 128 bits &nbsp;&rArr;&nbsp; 2<sup>128</sup> &approx; 3.40 &times; 10<sup>38</sup> possible vaults",
                "Exact uniform entropy of PersonalVaultKey::generate() with zero rejection sampling or modulo bias.",
            ),
            h3("Why Plain SHA-256 or BLAKE3 Alone Is Dangerous for Human Input"),
            p(
                "Wait: if a generated 16-word phrase already holds 128 bits of entropy, "
                "why does S3-Hive stretch it through **Argon2id** instead of a single "
                "fast call to `blake3::derive_key`? The answer lies in the human escape "
                "hatch: `PersonalVaultKey::from_recovery_phrase` (and similarly "
                "`GroupMagnet::from_name_and_passphrase` in Chapter 6) also accepts "
                "legacy 8-word phrases (64 bits of entropy) and human-chosen passphrases "
                "entered by users who prefer a memorable sentence."
            ),
            p(
                "Fast cryptographic hashes like SHA-256 and BLAKE3 are deliberately "
                "engineered to run at *billions of evaluations per second* with almost "
                "zero RAM. On a modern consumer GPU rig (say, eight RTX-class cards), "
                "an offline attacker can evaluate roughly 10¹¹ unsalted "
                "SHA-256 or BLAKE3 guesses per second—meaning a 40-bit human passphrase "
                "falls in **11 seconds**, and even a 50-bit passphrase falls in three "
                "hours. Every bit of hardware parallelism works against the defender."
            ),
            p(
                "Argon2id (winner of the Password Hashing Competition, RFC 9106) flips "
                "the economics of offline cracking by making every single guess "
                "**memory-hard**. In `argon2id_derive_32`, S3-Hive configures Argon2id "
                "version `0x13` (v19) with **m = 16 MiB** (`16 * 1024` KiB) of working "
                "RAM, **t = 2** time-cost passes over memory, and **p = 1** lane, fed "
                "by a 16-byte domain-separated salt derived via "
                "`blake3::derive_key(\"s3-hive-argon2id-salt-v2\", domain_salt)`. "
                "Because each parallel GPU thread must allocate and randomly index "
                "16 MiB of DRAM bandwidth, a 24 GB GPU is physically capped to fewer "
                "than 1,500 concurrent instances—crushing offline guessing throughput "
                "by roughly **six to seven orders of magnitude** compared to SHA-256, "
                "while costing a legitimate MacBook less than ~25 milliseconds once "
                "at startup."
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
                "1. **Whitespace and Case Forgiveness**: When a stressed user types "
                "their recovery phrase from a paper backup onto a brand-new Mac, they "
                "might enter spaces instead of hyphens, trailing newlines, or capital "
                "letters (`Acorn  Agate-Alder`). `from_recovery_phrase` splits on both "
                "whitespace and `'-'`, lowercases, and rejoins with canonical hyphens "
                "before Argon2id ever sees a byte.\n\n"
                "2. **One-Way Public Owner Fingerprint (`vault-<16hex>`)**: Peers need "
                "to know *which* vault owns an encrypted manifest so your MacBook Pro "
                "and your Mac Studio recognize their own synced vault files while "
                "ignoring your spouse's vault files. S3-Hive derives `owner_id` through "
                "a domain-separated one-way PRF (`\"s3hive-vault-owner-id-v2\"`) over "
                "the stretched key, taking 8 bytes (16 hex characters) prefixed with "
                "`vault-`. Exposing `owner_id` in group metadata reveals zero bits of "
                "`sse_key`.\n\n"
                "3. **Automatic RAM Scrubbing (`ZeroizeOnDrop`)**: Both `SseKey`, "
                "`PeerAuthKey`, and `PersonalVaultKey` derive `Zeroize` and "
                "`ZeroizeOnDrop` from the `zeroize` crate. When a key leaves scope or "
                "the user rotates/swaps their vault phrase, volatile writes scrub "
                "`recovery_phrase` and `key_bytes` to zeroes so freed heap pages do "
                "not linger in memory dumps or swap files. Notice `#[zeroize(skip)]` "
                "on `owner_id`—explicitly documenting which field is public metadata "
                "versus secret material.",
            ),
            fig(
                "../diagrams/04-crypto-key-hierarchy.svg",
                "Figure 5-2: S3-Hive v2 cryptographic key hierarchy — from 16-word Argon2id derivation to per-stripe AES-256-GCM AEAD and sealed host keystores.",
                "wide",
            ),
            h2("Encrypt-Before-Sharding AEAD & Metadata Opacity"),
            p(
                "When designing an encrypted erasure-coded storage engine, one "
                "architectural ordering decision changes everything: do you **shard "
                "first and encrypt each shard**, or **encrypt each 4 MiB stripe first "
                "and Reed-Solomon shard the ciphertext**? S3-Hive deliberately chooses "
                "**encrypt-before-sharding**, and the cryptographic payoff is massive."
            ),
            p(
                "Think about what happens under shard-then-encrypt if a peer holds "
                "shards and participates in Macrophage self-healing (Chapter 9). If "
                "each shard had its own encryption envelope wrapped around plaintext RS "
                "fragments, a peer performing shard repair could not validate or "
                "reconstruct parity shards without holding the decryption key! By "
                "contrast, when S3-Hive encrypts each 4 MiB plaintext stripe into "
                "authenticated AES-256-GCM ciphertext *first*, and then runs "
                "`erasure::encode(profile, &payload_to_encode)` over the ciphertext:"
            ),
            bullets(
                [
                    "**Zero-Knowledge Blind Healing**: Every shard on every peer is a "
                    "linear combination over GF(2⁸) of ciphertext bytes. Any colony "
                    "node can verify every shard's BLAKE3 digest, detect bit-rot, fetch "
                    "`k` healthy ciphertext shards, run `erasure::decode` to rebuild a "
                    "missing parity shard, and push the healed shard to a new host—"
                    "*without ever possessing the vault decryption key*.",
                    "**Confidentiality Against Sub-Quorum Compromise**: Even an attacker "
                    "who steals all `k + m` shards from every laptop in the house recovers "
                    "only authenticated AES-256-GCM ciphertext indistinguishable from "
                    "uniform random noise without the 256-bit key.",
                    "**O(1) Independent Stripe Verification**: Because each 4 MiB stripe "
                    "receives its own fresh 96-bit `OsRng` nonce and its own 128-bit GCM "
                    "authentication tag, HTTP `206 Partial Content` range reads can "
                    "decrypt and cryptographically authenticate a single 4 MiB slice in "
                    "the middle of a 10 GB video without touching the rest of the file.",
                ]
            ),
            h3("Binding Stripes Against Cross-Object and Reordering Attacks via AAD"),
            p(
                "Authenticated Encryption with Associated Data (AEAD) does more than "
                "detect flipped bits inside a ciphertext; it binds the ciphertext "
                "inseparably to its *context*. Without Associated Authenticated Data "
                "(AAD), a malicious peer who cannot forge ciphertext could still launch "
                "a **cut-and-paste substitution attack**: swapping Stripe 0 of "
                "`taxes/2025.pdf` with Stripe 0 of `taxes/2026.pdf`, or reordering "
                "Stripe 3 into Stripe 1 of the same video. Both stripes were validly "
                "encrypted under the same key, so raw GCM without AAD would happily "
                "decrypt them!"
            ),
            p(
                "S3-Hive eliminates cut-and-paste, cross-bucket, cross-version, and "
                "stripe-reordering attacks by binding every single stripe's AES-256-GCM "
                "tag to an exact, deterministic AAD string constructed in "
                "`HiveOrganism::encode_and_scatter_stripe` (`crates/s3-fly-swarm/src/organism.rs`):"
            ),
            code(
                "rust",
                "Listing 5-4: Per-stripe AES-256-GCM encrypt-before-sharding with exact AAD (organism.rs)",
                r"""// crates/s3-fly-swarm/src/organism.rs (lines 1305–1317)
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
                "On the read path (`decode_single_stripe`), S3-Hive first reconstructs "
                "the stripe ciphertext via Reed-Solomon, verifies every shard's BLAKE3 "
                "digest, resolves the readable key (`resolved_key`), recomputes the "
                "exact AAD `format!(\"{}/{}/{}#s={}\", meta.bucket, resolved_key, "
                "meta.version_id, stripe.index)`, and calls `key_c.decrypt(aad.as_bytes(), "
                "&outcome.data, nonce)`. If even a single byte of the bucket name, "
                "object path, version ID, or stripe index was tampered with in the "
                "replicated catalog, AES-256-GCM rejects the tag and aborts the read."
            ),
            h3("Hiding Filenames: Opaque Peer Aliases and Encrypted Key Envelopes"),
            p(
                "Encrypting file contents alone is famously leaky. If your spouse's "
                "Mac sees a catalog entry named `oncology/biopsy-results-2026.pdf` or "
                "`divorce-attorney/retainer.docx`, the filename itself has already "
                "destroyed your privacy even if the PDF bytes are AES-256-GCM "
                "ciphertext! S3-Hive therefore encrypts **the filename itself** on "
                "every `PrivateVault` upload and replaces the catalog key with a "
                "deterministic opaque alias before any metadata leaves the host."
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
                "Trace what happens when you upload `taxes/2026-return.pdf` into your "
                "Private Vault on your MacBook Pro and it syncs to both your Mac "
                "Studio (which holds your same recovery phrase) and your sibling's "
                "laptop (which holds *their* own vault phrase, not yours):"
            ),
            bullets(
                [
                    "**At Upload (`put_object_scoped`)**: Your MacBook encrypts the "
                    "string `\"taxes/2026-return.pdf\"` with `PersonalVaultKey::encrypt_key`, "
                    "storing `encrypted_key_b64`, `encrypted_key_nonce`, and your public "
                    "`vault_owner_id` (`vault-8a1c...`) inside `ObjectMetadata`. Each "
                    "4 MiB stripe is encrypted with your vault key using the real key "
                    "in the AAD, then RS-encoded and scattered.",
                    "**At Wire Export (`export_gossip_catalog_filtered` / `slice_catalog_for_group`)**: "
                    "Before serializing the catalog for gossip or a `MetadataTorrent`, "
                    "S3-Hive rewrites `cloned.key` from `taxes/2026-return.pdf` to the "
                    "opaque alias `vault/7b9e41d0a3c2f81904b6e12a.enc` and calls "
                    "`cloned.user_metadata.clear()` and `cloned.tags.clear()`. No "
                    "plaintext filename, folder path, tag, or custom S3 header ever "
                    "crosses the wire.",
                    "**On Your Sibling's Laptop**: Their node stores the opaque entry "
                    "and hosts encrypted RS shards. In their Web UI and Desktop App, "
                    "`ViewerContext::can_view_object` returns `false`; they see only an "
                    "aggregate counter (`peer_vault_shards`, `peer_vault_bytes`) showing "
                    "how much disk space they are altruistically donating to fellow "
                    "colony vaults.",
                    "**On Your Own Mac Studio**: When your second machine receives the "
                    "same opaque `vault/7b9e...enc` entry, `resolve_readable_key` checks "
                    "`meta.vault_owner_id == Some(vault.owner_id())`. Because it matches, "
                    "it calls `vault.decrypt_key(bucket, ct_b64, nonce)` to recover "
                    "`taxes/2026-return.pdf`, reconstructs the exact stripe AAD, and "
                    "displays the file seamlessly in your Private Vault folder tree!",
                ]
            ),
            h2("The Sealed 0o600 Local Keystore"),
            p(
                "Cryptography on the wire means little if the node leaves its crown "
                "jewels lying in world-readable plaintext files on disk. Every S3-Hive "
                "node persists three highly sensitive secrets inside its `data_dir`: "
                "`vault.phrase` (your 16-word Personal Vault recovery phrase), "
                "`iroh.key` (your persistent Ed25519 P2P transport identity), and "
                "`witnesses.json` (your offsite S3 Cloud Witness access and secret "
                "keys). Early prototypes stored these as plain UTF-8 files, which "
                "meant an accidental `tar` backup of `~/.s3-hive`, a permissive `umask`, "
                "or another local user account on a shared Unix host could read every "
                "credential in cleartext."
            ),
            p(
                "S3-Hive v2 wraps all three files in an authenticated, machine-bound "
                "envelope format (`S3HIVE-SEALED-V2:<nonce_b64>:<ciphertext_b64>`) "
                "enforced by `seal_secret_file` and `unseal_secret_file` in "
                "`crates/s3-fly-core/src/crypto.rs`. On first launch, "
                "`local_keystore_sealing_key` creates a random 32-byte `.keystore.salt` "
                "file locked to POSIX `0o600` (owner read/write only), then hashes "
                "`\"s3hive-local-keystore-v2::\" || salt_bytes || USER || HOSTNAME` "
                "with BLAKE3 to produce a 256-bit host-bound AES-256-GCM sealing key. "
                "Each secret is encrypted with a label-specific AAD "
                "(`\"s3hive-keystore:personal-vault\"`, `\"s3hive-keystore:iroh-ed25519\"`, "
                "`\"s3hive-keystore:s3-witnesses\"`) so an attacker cannot swap one "
                "sealed file for another."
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
                "Pay attention to the write ordering inside `seal_secret_file`: it "
                "writes the ciphertext to `path.with_extension(\"seal.tmp\")`, calls "
                "`enforce_private_file_perms(&tmp)` (`chmod 0600`), atomically "
                "renames `seal.tmp` over the target path via `std::fs::rename`, and "
                "re-asserts `0o600` on the final inode. A mid-write power loss never "
                "leaves a half-written truncated key file, and there is never a "
                "window where the sealed file exists at the destination path with "
                "relaxed group or world permissions. Equally thoughtful is the upgrade "
                "path: if an older S3-Hive installation upgrades in place, "
                "`unseal_secret_file` detects the missing `S3HIVE-SEALED-V2:` prefix "
                "and silently re-seals the legacy plaintext file on first read."
            ),
            h2("Honest Security Boundaries: What S3-Hive Protects (and What It Does Not)"),
            p(
                "Serious systems engineering demands radical honesty about threat "
                "models. Claiming 'military-grade unhackable security' is a hallmark "
                "of snake oil; stating precisely *which adversaries are defeated* and "
                "*which adversaries remain out of scope* lets operators deploy a "
                "system safely."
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
                "Notice why `local_keystore_sealing_key` combines `.keystore.salt` "
                "with `USER` and `HOSTNAME` rather than asking for a password on every "
                "daemon restart: S3-Hive is a background storage daemon that must boot "
                "unattended after a power outage so your colony keeps serving reads "
                "and healing shards. Sealing with `0o600` protects against casual "
                "credential leaks, misconfigured backups that copy `vault.phrase` "
                "without `.keystore.salt`, and non-root multi-user snooping. It does "
                "**not** stop root malware running directly on your unlocked machine. "
                "Always pair S3-Hive with macOS FileVault or Linux LUKS and write your "
                "16-word vault phrase onto physical paper stored offline.",
            ),
            p(
                "With our three privacy lanes cryptographically locked down and every "
                "stripe bound to its identity, we are ready to solve the next human "
                "problem: how two or ten devices find each other, join an encrypted "
                "Swarm Group without a centralized server, hand temporary guest passes "
                "to friends, and cleanly slam the door shut when a laptop is stolen."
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
            "between machines; it is onboarding humans without inventing a central "
            "bureaucracy—and revoking a stolen machine without burning down the "
            "whole house.",
            "Distributed Identity Design Note",
        ),
        "summary": (
            "Personal clouds fail when joining a second laptop requires configuring "
            "X.509 certificate authorities, editing YAML inventories, or registering "
            "with a cloud identity broker. This chapter explores S3-Hive's "
            "BitTorrent-inspired Swarm Groups (GroupMagnet links, Argon2id passphrase "
            "groups, BEP-9 MetadataTorrent pieces, rarest-first replication, and PEX), "
            "zero-leakage keyed-BLAKE3 join proofs, revocable Pollinator Guest Passes, "
            "and forward-secret key epoch rotation when a member leaves or a laptop "
            "disappears."
        ),
        "blocks": [
            p(
                "Think back to the last time you tried to share a self-hosted storage "
                "cluster with a non-technical family member. Traditional enterprise "
                "object stores greet you with a wall of ceremony: spin up an identity "
                "provider, create IAM policies, mint access keys, open router ports, "
                "issue TLS certificates, and email a 40-line configuration file. "
                "Compare that experience to BitTorrent: someone pastes a single "
                "`magnet:?` URI into a chat window, the recipient clicks it, and "
                "within seconds machines across continents are verifying cryptographic "
                "Merkle roots and swapping pieces."
            ),
            p(
                "S3-Hive steals the best ideas from twenty years of BitTorrent "
                "engineering—content-addressed `info_hash` verification, BEP-9 "
                "`ut_metadata` piece transfer, rarest-first piece selection, and Peer "
                "Exchange (PEX)—and wraps them in authenticated group cryptography. "
                "The result is a **Swarm Group** (`SwarmGroup` in "
                "`crates/s3-fly-core/src/torrent.rs`): a private, encrypted colony of "
                "devices that requires zero central servers, zero cloud accounts, and "
                "zero manual IP configuration."
            ),
            h2("Frictionless Onboarding: Magnet Links and Passphrase Synthesis"),
            p(
                "S3-Hive supports two equally ergonomic ways to bootstrap a Swarm Group "
                "between devices: pasting an explicit **`s3fly://join?...` Magnet Invite "
                "Link**, or having both devices type the same `(group_name, passphrase)` "
                "pair. Both converge onto the exact same `GroupMagnet` structure:"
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
                "When a user creates a group *without* a passphrase (`SwarmGroup::create`), "
                "S3-Hive draws 32 pure random bytes from `OsRng` for `secret_b64`, then "
                "hashes `\"s3fly-group-id::\" || secret || name` with BLAKE3 and takes "
                "the first 32 hex characters (128 bits) as the `GroupId`. Because the "
                "group ID is cryptographically bound to the secret, two independent "
                "colonies both named `\"Family Cloud\"` can never collide."
            ),
            p(
                "When two people sitting in different cities want to form a group over "
                "a phone call without copy-pasting a long magnet URI, S3-Hive offers "
                "`GroupMagnet::from_name_and_passphrase`. Rather than hashing the "
                "passphrase with a fast hash, it normalizes the group name to lowercase, "
                "binds it into a domain string `\"s3hive-group-passphrase-v2::{norm_name}\"`, "
                "and stretches the passphrase through the same memory-hard **Argon2id** "
                "KDF (`16 MiB, t=2, p=1`) we met in Chapter 5:"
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
                "Look at what that achieves: Alice types `Family Cloud` + "
                "`golden-honey-2026` on her MacBook; Bob types `  family cloud ` + "
                "`golden-honey-2026` on his Linux box. Both independently derive the "
                "exact same 32-hex `group_id` and 256-bit `secret_b64`, so the moment "
                "their machines discover each other via LAN UDP multicast (Chapter 7) "
                "or exchange an `iroh` EndpointId, they already speak the same group "
                "cryptography without ever transmitting the passphrase over the wire."
            ),
            h2("Inside MetadataTorrent: BitTorrent BEP-9 for S3 Catalogs"),
            p(
                "Once devices belong to a Swarm Group, how do they synchronize the "
                "group's buckets, object manifests, and shard maps without hammering a "
                "single primary node? S3-Hive models the group's catalog itself as a "
                "content-addressed **Metadata Torrent** (`MetadataTorrent` in "
                "`crates/s3-fly-core/src/torrent.rs`), directly inspired by BitTorrent's "
                "BEP-9 (`ut_metadata`) extension."
            ),
            p(
                "Whenever a group-owned bucket changes (`HiveOrganism::publish_group_metadata`), "
                "S3-Hive first calls `GroupRegistry::slice_catalog_for_group`. That "
                "slicer enforces the three privacy lanes from Chapter 5: it drops every "
                "`LocalOnly` bucket and object, preserves `Common` objects verbatim, "
                "and rewrites every `PrivateVault` object's key to `vault/<24hex>.enc` "
                "while clearing `user_metadata` and `tags`. Next, it serializes the "
                "sliced `CatalogSnapshot` to JSON and feeds the byte stream into "
                "`build_metadata_torrent`, which chops the catalog into exact "
                "**16 KiB (`METADATA_PIECE_SIZE = 16 * 1024`)** pieces—the identical "
                "piece size standardized by BEP-9—computes the BLAKE3 digest of each "
                "piece, and folds the ordered list of `piece_hashes` into a single "
                "binary BLAKE3 Merkle root called `metadata_info_hash`."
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
                "Why break metadata into 16 KiB content-addressed pieces instead of "
                "shipping one monolithic JSON file? Three reasons jump out immediately:"
            ),
            bullets(
                [
                    "**Unified Piece Storage**: Because every 16 KiB metadata piece is "
                    "indexed by its BLAKE3 hash, `publish_group_metadata` stores metadata "
                    "pieces right inside the same `DiskShardStore` that holds Reed-Solomon "
                    "object shards. Both metadata and file data flow over the exact same "
                    "`GetPiece` / `PutPiece` RPCs and share the same `have_pieces` "
                    "bitfield on each `GroupDevice`.",
                    "**Incremental Reuse & Multi-Seeder Striping**: A joining device "
                    "checks its local `DiskShardStore` first; any unchanged 16 KiB piece "
                    "is reused at zero network cost, while missing pieces can be pulled "
                    "from *any* online group member and verified independently against "
                    "the `metadata_info_hash` Merkle root.",
                    "**Rarest-First Anti-Extinction Replication**: Just as BitTorrent "
                    "prevents the 'last-piece problem' when the original uploader closes "
                    "their laptop lid, `rarest_first_pieces` counts how many online "
                    "devices hold each piece (`d.online && d.have_pieces.contains(h)`) "
                    "and sorts ascending by seeder count. Newly joined or healing devices "
                    "replicate 0-seeder and 1-seeder pieces first—rapidly lifting the "
                    "group's weakest durability link (`rarest_piece_replicas` in "
                    "`GroupOverview`) before pulling already well-replicated shards.",
                ]
            ),
            h3("Decentralized Peer Discovery via PEX (`merge_pex_devices`)"),
            p(
                "Suppose Alice invites Bob, and later Bob invites Carol while Alice's "
                "laptop is asleep on a flight. When Alice lands and wakes up, how does "
                "she learn about Carol's `iroh` EndpointId and piece bitfield without "
                "a central tracker? Every `TorrentSyncMsg` carries the sender's "
                "complete `peers: Vec<GroupDevice>` roster—BitTorrent's **Peer Exchange "
                "(PEX)**. Upon receiving a sync reply, `GroupRegistry::merge_pex_devices` "
                "merges the incoming device table using monotonic `last_seen` timestamps, "
                "unions each peer's `have_pieces` set, preserves both LAN HTTP URLs "
                "and global `iroh_node_id` addresses, and—crucially—**skips any device "
                "present in `group.revoked_devices`** so a stale peer can never "
                "resurrect an evicted laptop through gossip!"
            ),
            p(
                "Trace a complete `join_group_by_magnet` session end-to-end when Bob's "
                "MacBook Pro pastes Alice's `s3fly://join?...` URI from a coffee shop "
                "across town (`organism.rs` lines 3601–3720):"
            ),
            bullets(
                [
                    "**Step 1 — Parse & Prove Without Leaking**: `GroupMagnet::parse` "
                    "validates `xt=urn:s3fly:<id>` (at least 16 hex chars) and `sk`, "
                    "then immediately calls `magnet.compute_join_proof(&self.local_node_id)` "
                    "so the raw `secret_b64` stays strictly in local RAM.",
                    "**Step 2 — Transport Priority (`iroh` QUIC First, LAN HTTP Fallback)**: "
                    "Bob constructs a `TorrentHandshakeReq` carrying his own `iroh_node_id`, "
                    "LAN `addr`, and `join_proof`. He tries every `peer_id` in "
                    "`magnet.iroh_peers` over NAT-traversing QUIC first; only if no QUIC "
                    "seeder responds does he fall back to `POST /_peer/torrent/handshake` "
                    "against `magnet.trackers`.",
                    "**Step 3 — PEX Expansion & Merkle Catalog Pull**: Alice verifies "
                    "Bob's proof, registers Bob in her PEX roster, and returns the live "
                    "`SwarmGroup`. Bob harvests every online member's `iroh_node_id` and "
                    "HTTP URL from the returned PEX roster, fetches each missing 16 KiB "
                    "`MetadataTorrent` piece, verifies `merkle_root(&torrent.piece_hashes) "
                    "== torrent.metadata_info_hash`, merges the catalog into his local "
                    "`redb` store, and starts pulling the rarest-first RS shards.",
                    "**Step 4 — Seeder Promotion**: Once Bob's local `DiskShardStore` "
                    "holds metadata and object pieces, he calls `publish_group_metadata` "
                    "and `push_torrent_sync_to_peers`, advertising his updated "
                    "`have_pieces` bitfield so future joiners can download from *both* "
                    "Alice and Bob simultaneously!",
                ]
            ),
            h2("Zero-Leakage Membership Proofs (compute_join_proof)"),
            p(
                "A naive protocol would authenticate a `TorrentHandshakeReq` or "
                "`GetPiece` RPC by sending `secret_b64` inside the request body. That "
                "is a textbook security bug: if a peer accidentally connects to a "
                "spoofed LAN tracker or logs an HTTP debug trace, the raw 256-bit "
                "group secret leaks in full, granting the attacker permanent decryption "
                "capability over every Common object in the group."
            ),
            p(
                "S3-Hive never puts `secret_b64` on the wire during handshakes, syncs, "
                "or piece transfers. Instead, `GroupMagnet::compute_join_proof` derives "
                "a device-bound keyed BLAKE3 MAC:"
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
                "Observe three essential properties of this handshake. First, the "
                "proof is **device-bound**: if `iphone-16` proves membership, an "
                "attacker who intercepts that proof cannot replay it under "
                "`rogue-device`. Second, comparison uses `ct_eq_str` (`subtle::ConstantTimeEq`), "
                "eliminating byte-by-byte timing side channels. Third, `verify_join_proof` "
                "checks `self.is_device_revoked(device_id)` *before* evaluating the "
                "MAC, ensuring revocation takes precedence over secret knowledge."
            ),
            h2("Pollinator Guest Passes: Controlled Sharing Without Colony Membership"),
            p(
                "Not everyone you want to share a photo album with should become a "
                "permanent storage node in your Swarm Group. When your friend Alex "
                "visits for the weekend and wants to browse the `summer-trip` bucket "
                "and drop in 40 photos from his phone, giving him your full group "
                "magnet link would be wildly over-privileged: he would obtain your "
                "256-bit group secret, join your PEX roster, and retain access forever "
                "unless you rotated the entire group's key."
            ),
            p(
                "S3-Hive models temporary visitors through a biological metaphor that "
                "maps cleanly onto capability-based security: the **Pollinator Guest "
                "Pass** (`PollinatorPass` in `crates/s3-fly-core/src/types.rs`). In a "
                "garden, pollinators visit open blossoms, collect nectar, and drop off "
                "new pollen—they never enter the queen's inner brood chambers. In "
                "S3-Hive, `HiveRole` cleanly separates three identities:"
            ),
            bullets(
                [
                    "**`QueenOwner`** (local host device): Full access to `Common`, "
                    "their own `PrivateVault`, and `LocalOnly` files, plus group "
                    "administration and pass issuance.",
                    "**`ColonyBee`** (peer member device in the same Swarm Group): "
                    "Sees `Common` spaces and their *own* `PrivateVault` (when holding "
                    "their personal key); never sees another Bee's vault or local files.",
                    "**`Pollinator`** (invited guest holding a `pol-<10hex>` pass): "
                    "Strictly constrained to `Common` objects inside `allowed_buckets`, "
                    "with `vault_owner_id: None` hardcoded on every resolved "
                    "`ViewerContext`, optional `can_upload_common`, optional "
                    "`expires_at`, and instant one-click revocation (`revoked = true`).",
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
                "Guest-mode bugs in web storage apps almost always hide in **secondary "
                "code paths**—the main folder listing hides private files, yet the "
                "global search bar leaks private filenames, or a crafted `PUT` header "
                "uploads into a private lane. Let's trace every single entry point in "
                "S3-Hive to verify that a Pollinator presenting `?pass=pol-...` or the "
                "`X-S3Fly-Pass` HTTP header hits an airtight wall:"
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
                        "`resolve_ui_viewer` / `resolve_s3_viewer` → `resolve_viewer_by_pass`",
                        "Checks `!pass.revoked && now < expires_at`. Expired/revoked pass returns `403 Forbidden` or S3 `AccessDenied`. Always sets `vault_owner_id: None`.",
                    ],
                    [
                        "Object Download (`GET`/`HEAD`)",
                        "`get_object_for_viewer` → `enforce_viewer_read_boundary` → `viewer.can_view_object`",
                        "`PrivateVault` and `LocalOnly` return immediate `AccessDenied`; `Common` outside `allowed_buckets` returns `AccessDenied`.",
                    ],
                    [
                        "Object Upload (`PUT`)",
                        "`put_object_scoped` (lines 1123–1141)",
                        "Rejects upload if `!viewer.can_upload_common`, if `effective_scope != StorageVisibility::Common`, or if `bucket` is not in `allowed_buckets`.",
                    ],
                    [
                        "Folder Browser (`browser.rs`)",
                        "`browse_bucket_for_viewer` (lines 220–247)",
                        "Requesting `PrivateVault` or `LocalOnly` lane sets `pollinator_blocked_lane = true` (zero items). Every object checked via `viewer.can_view_object(obj)` *before* `resolve_readable_key`.",
                    ],
                    [
                        "Global Search (`browser.rs`)",
                        "`search_for_viewer` (lines 541–562)",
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
                "Look carefully at lines 559–562 of `crates/s3-fly-swarm/src/browser.rs`: "
                "`viewer.can_view_object(obj)` runs **before** `self.resolve_readable_key(&bcfg.name, obj)` "
                "and **before** `fuzzy_match_score`. That ordering closes a classic "
                "oracle attack where a guest searches for `\"passport\"` or `\"tax\"` "
                "on the host's gateway and infers the existence of private files via "
                "folder counts or response timing. For a Pollinator, Private Vault and "
                "Local Only objects behave as if they do not exist on disk at all.",
            ),
            h2("Forward-Secret Key Epoch Rotation (SwarmGroup::rotate_key)"),
            p(
                "Now consider the darkest day in a personal cloud's life: a family "
                "member leaves the group, or worse, someone's MacBook Pro is stolen "
                "out of a backpack at an airport. That laptop holds the group's "
                "current 256-bit `secret_b64` in its local `groups.json`."
            ),
            p(
                "Let's be cryptographically realistic first: no software on Earth can "
                "retroactively erase plaintext bytes that a compromised machine *already* "
                "downloaded and decrypted before it was stolen. What a well-designed "
                "storage protocol **must** guarantee is **post-compromise forward "
                "secrecy**: from the moment you click Revoke, the stolen laptop must "
                "(1) be permanently barred from handshaking, syncing metadata, or "
                "fetching pieces, and (2) be mathematically incapable of decrypting "
                "any object uploaded after revocation—even if it somehow eavesdrops on "
                "shards stored on a shared peer or Cloud Witness."
            ),
            p(
                "At the same time, rotating keys cannot break *honest* members' access "
                "to the 50,000 family photos uploaded over the previous three years! "
                "Re-encrypting terabytes of existing erasure-coded shards synchronously "
                "on revocation would trigger a catastrophic bandwidth storm. S3-Hive "
                "solves both requirements cleanly with **Key Epochs** "
                "(`key_epoch: u32` and `epoch_secrets: BTreeMap<u32, String>` on "
                "`SwarmGroup`, paired with `key_epoch: u32` stamped on every "
                "`ObjectMetadata`)."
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
                "Trace the exact lifecycle of a revocation event triggered via "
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
                "Notice how `rotate_key` generates `next_secret` from `OsRng.fill_bytes(&mut next_secret)` "
                "instead of merely hashing `BLAKE3(old_secret)`. A deterministic "
                "hash-chain ratchet gives *backward* secrecy (knowing Epoch 2 doesn't "
                "reveal Epoch 1), which is the wrong direction for a stolen laptop! "
                "A stolen laptop already knows Epoch 1—if Epoch 2 were a deterministic "
                "hash of Epoch 1, the thief could compute Epoch 2 offline! Injecting "
                "256 fresh bits from `OsRng` makes Epoch 2 information-theoretically "
                "unpredictable from Epoch 1, guaranteeing true **post-compromise "
                "forward secrecy** while `epoch_secrets` keeps pre-revocation archives "
                "instantly readable for remaining colony members.",
            ),
            p(
                "Observe also the belt-and-suspenders check verified right in S3-Hive's "
                "unit test (`torrent.rs` line 700): even if the stolen laptop somehow "
                "eavesdropped on a newly minted Epoch 2 magnet URI and computed a "
                "mathematically valid Epoch 2 `join_proof`, `verify_join_proof` *still* "
                "rejects it because `self.is_device_revoked(\"stolen-laptop\")` returns "
                "`true` before the MAC is even inspected. And because `merge_pex_devices` "
                "ignores any PEX record whose `device_id` sits in `revoked_devices`, "
                "the evicted device is quarantined across the entire swarm."
            ),
            p(
                "We now have zero-knowledge encryption, frictionless BitTorrent groups, "
                "airtight guest passes, and forward-secret key epochs. Yet none of this "
                "matters if two MacBooks sitting behind residential Wi-Fi routers "
                "cannot actually send a packet to one another across the internet. In "
                "Chapter 7, we descend straight down to the wire."
            ),
        ],
    }


def chapter_7() -> dict:
    return {
        "part": 2,
        "part_title": "Zero-Knowledge Cryptography & Peer-to-Peer Swarms",
        "number": 7,
        "title": "Speaking Wire & Piercing NATs — iroh QUIC v2, Delta Gossip & Mutual Auth",
        "epigraph": (
            "The internet was designed as a symmetrical peer-to-peer mesh, and then "
            "spent thirty years hiding every home computer behind two layers of "
            "stateful firewalls. Modern P2P storage begins by taking the network "
            "back.",
            "Systems Networking Field Note",
        ),
        "summary": (
            "Plain HTTP peer meshes work effortlessly inside a Docker Compose bridge "
            "and fail instantaneously the moment a laptop walks out of the living "
            "room. This chapter dissects S3-Hive's dual-transport wire stack: "
            "NAT-traversing iroh 1.6 QUIC with Ed25519 endpoint identity and DERP "
            "relay fallback, zero-config BEP-14 UDP multicast LAN discovery, the "
            "zero-packet routing-table LAN IP trick, the binary v2 postcard frame "
            "protocol that eliminates >3x JSON bloat, Merkle-delta SWIM gossip with "
            "privacy scrubbing, and constant-time X-Hive-Auth mutual authentication."
        ),
        "blocks": [
            p(
                "Every distributed storage textbook shows a tidy diagram of five nodes "
                "connected by straight arrows labeled `10.0.0.1:9000` through "
                "`10.0.0.5:9000`. That diagram is a comfortable fiction borrowed from "
                "datacenter VPCs. In the real world where S3-Hive lives—apartments, "
                "coffee shops, parents' houses across the country, and cellular "
                "tethers—no two consumer machines have static public IPv4 addresses."
            ),
            p(
                "Your home router performs Network Address Translation (NAT), hiding "
                "your Mac Studio behind `192.168.1.42`. Your mobile carrier stacks a "
                "**second** layer of Carrier-Grade NAT (CGNAT) on top, sharing one "
                "public IPv4 address across thousands of subscribers. Worse, corporate "
                "and hotel Wi-Fi gateways deploy *symmetric NATs* that assign a "
                "brand-new external UDP port for every destination IP, defeating naive "
                "STUN port prediction, while your residential ISP quietly rotates your "
                "public IP every Tuesday at 3:00 AM. Asking a normal user to configure "
                "UPnP port forwarding, Dynamic DNS, and reverse proxies just to back "
                "up family photos is a non-starter."
            ),
            p(
                "S3-Hive solves home networking at the transport layer by layering "
                "**three complementary mechanisms**: global NAT-traversing **`iroh 1.6` "
                "QUIC** for anywhere-on-Earth connectivity, **BEP-14 UDP Multicast LAN "
                "Peer Discovery** for zero-config instant local pairing, and a "
                "**mutually authenticated HTTP `/_peer/*` fallback** for Docker bridges "
                "and high-speed wired LANs."
            ),
            h2("Piercing NATs with iroh 1.6 QUIC and Ed25519 Identity"),
            p(
                "Instead of addressing peers by fragile IP:port tuples that go stale "
                "the moment you close your laptop and walk into a café, S3-Hive "
                "addresses every node by a persistent, self-certifying **Ed25519 "
                "`EndpointId`** managed by `IrohP2pNode` (`crates/s3-fly-swarm/src/p2p.rs`). "
                "On first boot, `load_or_create_secret_key` generates a 32-byte Ed25519 "
                "keypair and seals it into `<data_dir>/iroh.key` using the `0o600` "
                "AES-256-GCM keystore from Chapter 5 (label `\"iroh-ed25519\"`). That "
                "public key *is* the node's permanent global address."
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
                "Notice how much heavy lifting that single line "
                "`Endpoint::builder(presets::N0)` performs beneath the surface. The "
                "`presets::N0` profile wires S3-Hive into `iroh`'s global discovery "
                "(Pkarr/DNS endpoint records) and encrypted DERP (Designated Encrypted "
                "Relay for Packets) relay network:"
            ),
            bullets(
                [
                    "**Step 1 — Mutual TLS 1.3 via Ed25519**: Every QUIC handshake "
                    "authenticates both endpoints directly against their Ed25519 public "
                    "keys—no Certificate Authority, no expired Let's Encrypt certs, and "
                    "no possibility of a MITM impersonating a peer's `EndpointId`.",
                    "**Step 2 — Instant Relay Bootstrap + Parallel UDP Hole-Punching**: "
                    "When your MacBook dials your Mac Studio at home, `iroh` does not "
                    "stall waiting for NAT hole-punching to finish. It immediately opens "
                    "an end-to-end encrypted QUIC stream through the nearest N0 DERP "
                    "relay (which sees *only* opaque TLS 1.3 ciphertext—never plaintext "
                    "or even ALPN payloads) while simultaneously exchanging STUN/ICE "
                    "candidate addresses to punch a direct UDP hole between both routers.",
                    "**Step 3 — Seamless Path Migration**: The instant direct UDP "
                    "packets flow between the two NATs, QUIC Connection Migration "
                    "promotes the live connection off the relay onto the direct peer-to-peer "
                    "UDP path with zero dropped streams. If a ruthless corporate firewall "
                    "blocks all non-443 UDP, the connection transparently stays on the "
                    "HTTPS/DERP relay and still delivers your files!",
                ]
            ),
            h2("Zero-Config LAN Discovery: BEP-14 Multicast & the 8.8.8.8 Socket Trick"),
            p(
                "When two Macs *are* sitting on the same home Wi-Fi network, you want "
                "them to discover each other automatically—even if the home ISP cable "
                "was severed by a backhoe outside! S3-Hive implements a lightweight "
                "BitTorrent **BEP-14 Local Peer Discovery (LPD)** layer in "
                "`crates/s3-fly-swarm/src/lpd.rs`."
            ),
            p(
                "On every group sync tick (`sync_group`), each node broadcasts a tiny "
                "JSON `LpdBeacon` datagram to UDP multicast address "
                "**`239.192.152.143:6772`** (closely echoing BitTorrent's classic "
                "`239.192.152.143:6771` assignment). Every node on the LAN runs a "
                "background listener bound to `0.0.0.0:6772` joined to that multicast "
                "group (`organism.rs` lines 2888–2935). When a Mac receives a beacon "
                "whose `group_id` matches a Swarm Group it already belongs to, it "
                "immediately updates that device's LAN `http_url` and `iroh_node_id` "
                "in its PEX table—without leaking any group secret on the LAN multicast "
                "wire!"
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
                "Enumerating a laptop's active LAN IPv4 address across macOS, Linux, "
                "and Windows is notoriously messy: a typical MacBook exposes `lo0`, "
                "`en0` (Wi-Fi), `en1` (Thunderbolt bridge), `utun0..4` (VPN/Apple "
                "Private Relay), and `bridge100` (Docker). Parsing `ifconfig` output "
                "or pulling in platform-specific `getifaddrs` FFI crates is fragile.\n\n"
                "Look at `detect_lan_ip()` in Listing 7-2—just ten lines of pure Rust "
                "`std::net`. Calling `connect()` on a connectionless **UDP** socket "
                "never transmits a single packet onto the wire! Instead, it asks the "
                "OS kernel's own routing table: *'If I were going to send a UDP datagram "
                "toward the default internet gateway (`8.8.8.8:80`), which local "
                "interface source IP would you pick?'* The kernel instantly binds the "
                "socket to `192.168.1.42` (or `10.0.0.15`), and `sock.local_addr()` "
                "reads back the exact primary Wi-Fi/Ethernet IP in microseconds with "
                "zero external traffic and zero dependencies.",
            ),
            h2("Designing the Binary v2 Wire Protocol (s3-hive/p2p/2)"),
            p(
                "Early S3-Hive builds serialized `P2pRequest` enums directly with "
                "`serde_json`. That worked fine for tiny heartbeats—and proved "
                "disastrous the instant real 4 MiB Reed-Solomon shards crossed the wire! "
                "Why? Because in `serde_json`, a Rust `Vec<u8>` serializes as a **JSON "
                "array of decimal integers** (`[171,171,171,...]`) averaging **3.57 "
                "bytes per raw byte** (each byte `0..255` takes 1–3 ASCII digits plus "
                "a comma!). Even Base64 adds a mandatory 33% bandwidth penalty plus "
                "CPU encode/decode overhead. Shipping a 64 KiB shard as a JSON byte "
                "array explodes to ~260 KiB—an absurd **4× wire bloat**!"
            ),
            p(
                "S3-Hive v2 eliminates JSON bloat completely by introducing a crisp "
                "length-prefixed binary framing protocol negotiated via QUIC ALPN "
                "`\"s3-hive/p2p/2\"` and serialized with **`postcard`**—a compact, "
                "`serde`-native, varint-encoded binary format originally built for "
                "embedded microcontrollers where raw `Vec<u8>` slices are written "
                "verbatim after a varint length prefix."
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
                "Why include the 4-byte `WIRE_MAGIC_V2` header (`SH\\x02\\x00`) when "
                "QUIC already negotiates the ALPN string `s3-hive/p2p/2`? Two practical "
                "defenses: first, the `Flags` byte (`0x00`) reserves room for future "
                "per-frame zstd compression or streaming chunk flags without breaking "
                "ALPN compatibility; second, validating `hdr[0..4] == WIRE_MAGIC_V2` "
                "and `len <= MAX_FRAME_BYTES` (`64 * 1024 * 1024` bytes) *before* "
                "calling `vec![0u8; len]` prevents a malformed or hostile peer from "
                "triggering a 4 GiB out-of-memory allocation on the receiver!"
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
                "Every claim in a systems book deserves a concrete measurement. In "
                "`p2p.rs`'s unit test `binary_postcard_wire_eliminates_json_bloat_on_shards`, "
                "encoding a 65,536-byte (64 KiB) `PutShard` payload containing a "
                "64-char BLAKE3 hash and an `auth_tag` produces **~65,640 bytes** on "
                "the wire—an overhead ratio of **1.0016×** (< 1.02×), saving more than "
                "**3×** bandwidth compared to JSON (~262 KiB) and cutting serialization "
                "CPU overhead to near-`memcpy` speed."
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
                "Notice one intentionally pragmatic hybrid detail in `P2pRequest::Gossip`: "
                "its payload field is `msg_json: Vec<u8>` wrapped *inside* the binary "
                "`postcard` frame. Why? Because binary shard traffic accounts for 99.9% "
                "of bytes moved, whereas `GossipMessage` evolves rapidly across minor "
                "releases (adding optional `#[serde(default)]` telemetry fields). "
                "Keeping `GossipMessage` self-describing JSON inside `msg_json` gives "
                "S3-Hive painless rolling-upgrade forward compatibility without "
                "sacrificing binary efficiency on shard transfers!"
            ),
            h2("SWIM Gossip & Merkle Delta Synchronization"),
            p(
                "Across a living hive of laptops, NAS boxes, and servers, every node "
                "needs two pieces of shared awareness: (1) **liveness** (which peers "
                "are alive, suspect, or dead so Macrophage healing can replace lost "
                "shards), and (2) **catalog convergence** (which buckets, versions, "
                "and shard locations exist across the swarm). S3-Hive combines a "
                "**SWIM-inspired failure detector** with **Merkle-delta catalog "
                "anti-entropy** inside `HiveOrganism::gossip_tick`."
            ),
            h3("The `Alive → Suspect → Dead` State Machine and Incarnation CRDTs"),
            p(
                "Residential Wi-Fi drops packets. A MacBook briefly stalls for 800 ms "
                "while waking from Dark Wake. If a single missed heartbeat immediately "
                "declared a peer `Dead` and kicked off terabytes of Reed-Solomon "
                "re-replication, every Wi-Fi hiccup would trigger a devastating repair "
                "storm. SWIM (Scalable Weakly-consistent Infection-style Process Group "
                "Membership Protocol) prevents false positives by inserting an "
                "intermediate **`Suspect`** quarantine state:"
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
                "How do two peers resolve conflicting rumors during gossip—say, Node A "
                "thinks Node C is `Suspect` while Node B just talked to Node C and "
                "knows it is `Alive`? Every `NodeInfo` carries a monotonic "
                "`incarnation: u64` counter. Whenever a peer recovers from `Suspect` "
                "or `Dead` (`update_peer_rtt`, lines 3078–3081 of `organism.rs`), its "
                "`incarnation` increments (`entry.info.incarnation += 1`). During "
                "`merge_gossip`, S3-Hive applies the classic SWIM CRDT rule: "
                "`if peer.incarnation > existing.info.incarnation { existing.info.state = peer.state; existing.info.incarnation = peer.incarnation; }`. "
                "A higher incarnation always refutes stale suspicion without needing "
                "synchronized wall clocks or Raft consensus."
            ),
            h3("Zero-Waste Merkle Delta Catalog Sync (`CatalogDigest`)"),
            p(
                "Early gossip implementations shipped the entire `CatalogSnapshot` on "
                "every 5-second heartbeat tick. With 50,000 objects across 10 peers, "
                "that burns tens of megabytes per minute just re-confirming that "
                "nothing changed! S3-Hive eliminates idle catalog chatter using a "
                "two-level deterministic BLAKE3 **`CatalogDigest`** computed in "
                "`crates/s3-fly-storage/src/metadata.rs`."
            ),
            p(
                "For each bucket, `MetadataStore::catalog_digest` hashes the bucket "
                "name, every key, every version ID, every object's `blake3_root`, its "
                "Hybrid Logical Clock `(physical_ms, logical)`, and every shard's "
                "`assigned_nodes` list into a 32-hex bucket digest, then rolls all "
                "bucket digests into a `root_hash`. Each node remembers the last "
                "`bucket_digests` map reported by every peer in `self.peer_digests`."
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
                "Trace the steady-state bandwidth cost: once two nodes converge, every "
                "bucket digest in `remote_digests` matches `local_digest.bucket_digests`. "
                "`export_delta_for_digests` returns an empty `CatalogSnapshot`—**zero "
                "objects and zero buckets transmitted**. The gossip tick reduces to a "
                "sub-kilobyte vector of 32-byte bucket hashes plus node liveness stats. "
                "The instant a file is uploaded into bucket `photos`, *only* `photos`'s "
                "digest flips, so *only* `photos` is transmitted on the very next tick, "
                "and `export_gossip_catalog_filtered` scrubs every `LocalOnly` and "
                "`PrivateVault` entry before the reply leaves the node. Finally, "
                "`MetadataStore::merge_snapshot` merges the delta deterministically "
                "using Hybrid Logical Clocks (`HlcTimestamp`) so skewed laptop clocks "
                "never lose a write."
            ),
            h2("Mutual Peer Mesh Authentication (PeerAuthKey)"),
            p(
                "One crucial threat remains on local networks. While `iroh` QUIC "
                "mutually authenticates peers via Ed25519 TLS, S3-Hive also exposes "
                "high-throughput LAN HTTP `/_peer/*` endpoints (`/_peer/ping`, "
                "`/_peer/shard/{hash}`, `/_peer/gossip`) for local Wi-Fi and Docker "
                "deployments—and even over `iroh` QUIC, any node on the internet who "
                "learns your public `EndpointId` can dial your QUIC socket! How do we "
                "stop a random device on your home Wi-Fi or an internet scanner from "
                "pushing fake shards or injecting poisoned gossip?"
            ),
            p(
                "S3-Hive authenticates **every single inter-node RPC**—across both "
                "HTTP (`X-Hive-Auth` header, `PEER_AUTH_HEADER = \"x-hive-auth\"`) and "
                "`iroh` QUIC (`auth_tag` inside `Ping`, `PutShard`, `GetShard`, and "
                "`Gossip`)—using **`PeerAuthKey`** (`crates/s3-fly-core/src/crypto.rs`). "
                "Derived from the cluster secret via domain-separated "
                "`blake3::derive_key(\"s3-hive-peer-mesh-auth-v2\", cluster_secret)`, "
                "`PeerAuthKey::sign` computes a keyed BLAKE3 MAC binding four exact "
                "request dimensions:"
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
                "Both the HTTP gateway (`verify_peer_http_auth` in `router.rs`) and "
                "the `iroh` QUIC accept loop (`handle_p2p_request` in `p2p.rs`) invoke "
                "`hive.peer_auth.verify(..., now_secs, 120)`. That enforces a strict "
                "**±120-second replay window**: if an attacker captures a signed "
                "`PUT /_peer/shard/...` or `POST /_peer/gossip` frame on a shared LAN, "
                "they cannot modify a single byte of the body (`blake3(body)` fails), "
                "cannot re-target the hash path (`path` fails), cannot downgrade a "
                "`GET` to a `PUT` (`method` fails), and cannot replay the captured "
                "packet two minutes later (`(now_secs - ts).abs() > 120` fails). And "
                "because `ct_eq_str` delegates to `subtle::ConstantTimeEq`, comparing "
                "the 64-hex MAC leaks zero timing information about matching prefix "
                "bytes."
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
                "When the receiving node accepts that HTTP request, `peer_put_shard` "
                "computes `blake3_hex(&body)`, checks `X-Hive-Auth` against "
                "`(\"PUT\", \"/_peer/shard/ab92f4...\", body_hash)` within ±120 seconds, "
                "and—only after constant-time MAC verification succeeds—persists the "
                "shard via `store.put_shard(&hash, &body)` (which independently verifies "
                "that `blake3(&body) == hash` before `fsync` + atomic rename). If a "
                "Macrophage repair is overwriting a bit-rotted shard (`?heal=1`), notice "
                "that the MAC still signs the canonical path `/_peer/shard/{hash}` "
                "(`peer.rs` line 348) so both normal writes and healing overwrites "
                "follow the exact same authentication invariant."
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
                        "HTTP/1.1–2 over LAN (`/_peer/*`)",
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
                "Because `PeerAuthKey::verify` rejects timestamps differing by more "
                "than 120 seconds from `Utc::now().timestamp()`, machines joining a "
                "cluster must have reasonably accurate NTP clocks (within two minutes). "
                "On modern macOS, Linux (`systemd-timesyncd`), and Windows hosts, NTP "
                "stays within tens of milliseconds; however, an air-gapped Raspberry "
                "Pi with no RTC battery booting after a blackout will fail peer auth "
                "until NTP syncs. S3-Hive intentionally refuses to widen the replay "
                "window further—preferring loud `401 Unauthorized` diagnostics over "
                "silent replay vulnerability.",
            ),
            p(
                "Look at the bottom row of Table 7-2: `PeerBackend::S3Witness`. Notice "
                "that `SWIM Gossip?` says `No`. Why does S3-Hive intentionally connect "
                "a *dumb, non-gossiping* external S3 bucket to our self-organizing P2P "
                "swarm? To find out, we return to the unresolved cliffhanger from "
                "Chapter 3—the house fire that kills every laptop at once."
            ),
        ],
    }


def chapter_8() -> dict:
    return {
        "part": 2,
        "part_title": "Zero-Knowledge Cryptography & Peer-to-Peer Swarms",
        "number": 8,
        "title": "The Sealed Offsite Witness — Breaking Correlated Failure with S3",
        "epigraph": (
            "Independent failure rates multiply; correlated failure rates collapse "
            "to the single roof above your head. One cheap offsite witness breaks "
            "the spell without handing anyone the keys to your kingdom.",
            "S3-Hive Durability Architecture",
        ),
        "summary": (
            "Remember Chapter 3's uncomfortable mathematical truth: ten laptops "
            "running RS(6, 4) inside a single apartment still suffer a ~2-nine "
            "real-world durability ceiling because fire, theft, power outages, and "
            "closed laptop lids strike all local devices together. This chapter "
            "introduces S3-Hive's Dumb Encrypted Cloud Witness (PeerBackend::S3Witness), "
            "proves its zero-knowledge opacity, walks line-by-line through the "
            "pure-Rust AWS Signature Version 4 engine, explains auto-bucket "
            "provisioning and sealed 0o600 witnesses.json persistence, and quantifies "
            "the dramatic leap in durability and 24/7 read availability."
        ),
        "blocks": [
            p(
                "At the close of Chapter 3, we left you with an unsettling mathematical "
                "verdict from `crates/s3-fly-core/src/durability.rs`. Under naive "
                "textbook Markov math assuming independent failures, `RS(6, 4)` across "
                "ten disks promises an intoxicating **15.9 nines** of annual durability "
                "(`99.99999999999999%`). Yet when `compute_realistic_durability_report` "
                "inspected a realistic home swarm—say, four MacBooks and a Mac mini "
                "all sitting in the same house—it slammed on the brakes and emitted a "
                "blunt warning:"
            ),
            code(
                "text",
                "Listing 8-1: Honest correlated-failure warning from durability.rs",
                r"""All shards share 1 failure domain — correlated site/disk loss caps real
durability near ~2 nines; add an offsite peer or Cloud Witness""",
            ),
            p(
                "Two distinct failure modes conspire against single-house personal "
                "clouds. The first is **catastrophic correlated loss**: a house fire, "
                "a burst pipe, a lightning surge through the breaker panel, or a "
                "burglary does not politely destroy one MacBook while leaving the "
                "other four untouched—it wipes out *every* device in `distinct_failure_domains == 1` "
                "simultaneously, pinning real annual survival near `1 - 10⁻²` (~2 nines). "
                "The second is **diurnal sleep correlation**: at 11:30 PM on a Tuesday "
                "(or during a family weekend trip), everyone closes their laptop lids "
                "at the exact same time. With `MacLaptop` averaging `uptime_score = 0.72` "
                "(`device.rs` line 185), read quorum stalls the moment you try to pull "
                "a boarding pass from your iPhone at the airport!"
            ),
            p(
                "The obvious remedy—moving everything into AWS S3, Google Drive, or "
                "iCloud—forces you right back into the trap that inspired S3-Hive in "
                "the first place: paying recurring cloud rent for 100% of your data "
                "volume and trusting a third-party cloud provider with your family's "
                "filenames, folder trees, and plaintext media. Can we get **24/7 "
                "offsite durability and read quorum for pennies a month** while "
                "trusting the cloud provider with *zero* readable data? Yes. Meet the "
                "**Sealed Offsite Cloud Witness**."
            ),
            analogy(
                "The Safety-Deposit Box That Holds Only Shredded Ciphertext",
                "Suppose you own a priceless manuscript and want protection against "
                "a house fire, yet you refuse to let a bank manager read your book. "
                "Instead of storing the manuscript at the bank, you encrypt every "
                "chapter with AES-256-GCM, run Reed-Solomon `RS(6, 4)` to produce "
                "ten indistinguishable scrambled strips, keep most of them across "
                "your home computers and a relative's Mac across town, and rent a "
                "tiny bank safety-deposit box across the continent to hold just one "
                "or two opaque strips labeled solely with random hex IDs like "
                "`ab/ab92f4...shard`.\n\n"
                "The bank stays open 24 hours a day (`uptime_score = 0.999`) in a "
                "completely different earthquake zone and power grid. Yet even if the "
                "bank is subpoenaed, breached, or run by curious insiders, all they "
                "hold is an anonymous fraction of ciphertext that reveals neither your "
                "filenames, your folder structure, nor a single recoverable bit of "
                "plaintext.",
            ),
            h2("Architecture of PeerBackend::S3Witness"),
            p(
                "One of S3-Hive's cleanest architectural choices is that a Cloud "
                "Witness requires **zero custom server software** to run in the cloud. "
                "You do not need to rent a Linux VPS, patch SSH, configure systemd, "
                "or maintain a remote S3-Hive daemon! Instead, **`PeerBackend::S3Witness`** "
                "(`crates/s3-fly-swarm/src/peer.rs`) turns *any* commodity S3-compatible "
                "object bucket—Backblaze B2, Cloudflare R2, AWS S3, Hetzner Object "
                "Storage, MinIO, or even a friend's S3-Hive node—into a first-class "
                "peer inside the colony's placement ring."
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
                "Inspect the hardware profile assigned to `DeviceClass::CloudWitness` "
                "in `crates/s3-fly-core/src/device.rs`:"
            ),
            bullets(
                [
                    "**`uptime_score = 0.999`** (99.9% continuous availability—never "
                    "closes its lid at midnight, never runs out of battery).",
                    "**`base_afr = 0.005`** (0.5% annual failure rate—the lowest AFR "
                    "of any device class in S3-Hive, beating even `MacDesktop`'s 0.8% "
                    "and `MacLaptop`'s 1.1%).",
                    "**`base_weight = 0.99`** (second only to `MacDesktop`'s `1.00`), "
                    "with `age_years = 0.2` and `storage_eligible = true`.",
                    "**Distinct Failure Zone (`zone`, e.g. `offsite-b2` or `cloud-witness`)**: "
                    "Because `select_placement_nodes` (`placement.rs` Pass 1) strictly "
                    "maximizes **zone diversity first** (picking one node from each "
                    "distinct failure domain before placing a second shard in any zone), "
                    "every striped object automatically places at least one encrypted "
                    "shard into each attached Cloud Witness zone!",
                ]
            ),
            p(
                "Meanwhile, on the **read path** (`rank_peers_for_read` in `placement.rs`), "
                "ant-colony pheromone routing weights peers by "
                "`latency_factor = 1.0 / (1.0 + ewma_rtt_ms / 10.0)`. Because your "
                "local LAN Macs answer in ~1–3 ms while an offsite B2 or R2 bucket "
                "answers in ~35–80 ms, normal day-to-day reads automatically satisfy "
                "their `k`-shard quorum from **free, ultra-fast local LAN peers**—incurring "
                "virtually **zero cloud egress fees**! The Cloud Witness only gets "
                "pulled into a read when local laptops are asleep, dead, or traveling, "
                "or when Macrophage healing needs a pristine parity shard after local "
                "bit-rot."
            ),
            h2("Proving Zero-Knowledge Opacity on the Witness"),
            p(
                "How can you be *mathematically certain* that attaching an AWS S3 or "
                "Backblaze B2 bucket as a witness never leaks your private life to the "
                "cloud provider? Examine the exact protocol boundary enforced by "
                "`PeerHandle` in `crates/s3-fly-swarm/src/peer.rs`:"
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
                "Combine that code with our encrypt-before-sharding pipeline from "
                "Chapter 5 and you obtain a four-layer zero-knowledge proof of opacity:"
            ),
            bullets(
                [
                    "**1. Zero Catalog or Filename Exposure**: Because `is_gossip_peer()` "
                    "returns `false`, `gossip_tick` only ever runs `ping_rtt_ms()` (`HEAD /{bucket}`) "
                    "against the witness and *never* invokes `gossip_exchange`. The "
                    "witness never receives `CatalogSnapshot`, never receives "
                    "`MetadataTorrent` pieces, and never learns a single bucket name, "
                    "folder path, filename, tag, or `ObjectMetadata` field from your hive.",
                    "**2. Content-Addressed Hash Paths Only**: Every object written to "
                    "the witness lands at `/{bucket}/[prefix/]shards/{hash[..2]}/{hash}.shard` "
                    "(256 two-hex-char fanout prefixes mirroring Git and DiskShardStore). "
                    "The hash is the BLAKE3 digest of an *already-encrypted* Reed-Solomon "
                    "shard—leaking zero correlation to plaintext hashes or filenames.",
                    "**3. Sub-Threshold Erasure Fraction**: Under Pass 1 zone-diverse "
                    "placement, a single Cloud Witness zone receives at most **1 of `k + m` "
                    "shards** per stripe (e.g., 1 of 10 shards in `RS(6, 4)`). Even if "
                    "encryption were disabled (which it never is for Private Vaults), "
                    "1 shard of a `k = 6` Reed-Solomon stripe cannot reconstruct a single "
                    "stripe without 5 additional shards from your private home nodes.",
                    "**4. AES-256-GCM Ciphertext Before Sharding**: Every byte inside "
                    "that `.shard` file is a GF(2⁸) linear projection of AES-256-GCM "
                    "ciphertext encrypted under either your Swarm Group epoch key (Common) "
                    "or your 128-bit Argon2id `PersonalVaultKey` (Private Vault). To the "
                    "cloud provider, the witness bucket looks like a flat directory of "
                    "uniformly distributed pseudorandom binary blobs.",
                ]
            ),
            h2("Pure-Rust AWS Signature Version 4 (sign_sigv4_headers)"),
            p(
                "One might expect talking to AWS S3, Backblaze B2, Cloudflare R2, and "
                "Hetzner Object Storage to require pulling in the massive multi-hundred-crate "
                "`aws-sdk-s3` dependency tree. S3-Hive refuses that bloat. Because the "
                "witness only needs three standard REST verbs (`PUT` shard, `GET` shard, "
                "`HEAD` bucket, plus an occasional `PUT` bucket for auto-provisioning), "
                "S3-Hive implements authentic **AWS Signature Version 4 (`AWS4-HMAC-SHA256`)** "
                "from scratch in ~110 lines of audited, zero-unsafe Rust inside "
                "`crates/s3-fly-core/src/crypto.rs`!"
            ),
            p(
                "Even better, the *exact same* SigV4 cryptographic engine powers **both "
                "directions** of S3-Hive: outbound client signing (`sign_sigv4_headers`) "
                "when talking to remote Cloud Witnesses, and inbound server verification "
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
                "Getting SigV4 cryptography right is only half the battle; making "
                "cloud witnesses painless to operate in production requires handling "
                "four gritty real-world edge cases cleanly inside `peer.rs` and `organism.rs`:"
            ),
            bullets(
                [
                    "**Auto-Bucket Creation on HTTP 404 Retry (`s3_witness_put`)**: When "
                    "a user attaches a fresh MinIO, Hetzner, or peer S3-Hive endpoint "
                    "without manually pre-creating the witness bucket, the first shard "
                    "`PUT` returns `404 NoSuchBucket`. Rather than failing the upload, "
                    "`s3_witness_put` signs a `PUT /{bucket}` creation request, fires it, "
                    "re-signs the shard `PUT` with a fresh timestamp, and retries once "
                    "automatically!",
                    "**Non-Destructive `HEAD` Liveness Probes (`ping_rtt_ms`)**: During "
                    "SWIM liveness ticks, a witness responds to a signed `HEAD /{bucket}` "
                    "request (0 bytes transferred). Notice line 534 of `peer.rs`: status "
                    "codes `200`, `204`, *and* `404` all count as alive—because a `404` "
                    "proves the S3 endpoint is reachable and authenticated, and the "
                    "bucket simply hasn't received its first auto-created shard yet!",
                    "**Not Double-Sending the `host` Header**: `reqwest` automatically "
                    "populates the HTTP `Host` header from the URL. Sending a duplicate "
                    "`host` header causes strict S3 proxies to return `400 Bad Request`. "
                    "Therefore `s3_witness_put`, `get_shard_raw`, and `ping_rtt_ms` all "
                    "include `host` inside the SigV4 signature calculation while "
                    "skipping `if k != \"host\"` when attaching headers onto `reqwest`.",
                    "**Sealed `witnesses.json` (`0o600`) & Redacted API Views**: Witness "
                    "credentials are never written to plaintext JSON. `save_s3_witnesses` "
                    "encrypts the entire `BTreeMap<String, S3WitnessConfig>` through "
                    "`seal_secret_file(data_dir, &path, \"s3-witnesses\", &json)` using "
                    "the `S3HIVE-SEALED-V2:` envelope from Chapter 5. Meanwhile, "
                    "`GET /_fly/witnesses` maps every config into `S3WitnessView`, which "
                    "drops `secret_key` completely and truncates `access_key` to its "
                    "first 6 characters (`AKIA4X…`).",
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
                "Let's plug real numbers into `compute_realistic_durability_report` "
                "(`crates/s3-fly-core/src/durability.rs`) to see what attaching one or "
                "more offsite Cloud Witnesses actually buys you—both in **correlated "
                "annual durability** and in **Poisson-Binomial 24/7 read availability**."
            ),
            p(
                "Recall how S3-Hive computes realistic effective durability across "
                "`D = distinct_failure_domains` physical/cloud zones for an `RS(k, m)` "
                "profile (`n = k + m`):"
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
                "Equally dramatic is the availability jump computed by S3-Hive's exact "
                "**Poisson-Binomial dynamic program** (`durability.rs` lines 163–190), "
                "which models heterogeneous device uptime probabilities "
                "`u₁, u₂, …, uₙ` directly instead of pretending sleeping laptops behave "
                "like 99.9%-uptime servers:"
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
                        "86.2% (0.86 nines — stalls at night!)",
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
                        "~667 GB · ~$4–$7 / mo",
                    ],
                    [
                        "Multi-home family swarm (3 houses) + **2 Cloud Witnesses** (B2 + Hetzner)",
                        "5 (`D = n`)",
                        "**11–12.5 nines** (enterprise SLA!)",
                        "**> 99.999%** (> 5 nines)",
                        "~667 GB · ~$4–$5 / mo",
                    ],
                ],
            ),
            p(
                "*Cost note*: With `RS(3, 2)` across 5 nodes, each individual witness "
                "holds only `1 / k = 1/3` of the logical dataset (333 GB per 1 TB of "
                "photos)—or with `RS(6, 4)` across 10 nodes, just `1 / 6 = 167 GB` per "
                "1 TB! At Backblaze B2's $6/TB-month (~$0.006/GB) or Hetzner Object "
                "Storage's ~€5/TB-month, a single witness protecting an entire 1 TB "
                "family archive under `RS(6, 4)` costs roughly **$1.00 per month**, "
                "and Cloudflare R2 charges **$0.00 egress** when you do recover after "
                "a disaster."
            ),
            h3("Worked Example: A Midnight Private-Vault Read Under Sleeping Laptops"),
            p(
                "To watch every mechanism in Part II click together like clockwork, "
                "trace a real midnight scenario on a 5-node `RS(3, 2)` family colony "
                "(1 always-on Mac mini at home, 3 MacBooks, and 1 Backblaze B2 Cloud "
                "Witness in `zone = \"offsite-b2\"`). At 1:15 AM from a hotel room, "
                "you open your MacBook Air to fetch `taxes/2026-return.pdf` from your "
                "**Private Vault**:"
            ),
            bullets(
                [
                    "**1. Identity & Key Resolution**: Your MacBook Air loads its "
                    "unsealed `vault.phrase` (Argon2id → `PersonalVaultKey`), verifies "
                    "`ViewerContext::can_view_object`, and decrypts `encrypted_key_b64` "
                    "back to `taxes/2026-return.pdf` to reconstruct the exact stripe "
                    "AAD `my-vault/taxes/2026-return.pdf/v1#s=0`.",
                    "**2. Hedged Quorum Fanout**: Two of the family's three MacBooks "
                    "have their lids closed at 1:15 AM. Your MacBook Air holds 1 shard "
                    "locally (0.3 ms), dials the home Mac mini through two NATs over "
                    "`iroh 1.6` QUIC (`s3-hive/p2p/2`, binary `postcard` frame + "
                    "`PeerAuthKey` MAC) to collect Shard #2 (~24 ms), and fires a "
                    "signed SigV4 `GET /hive-witness-shards/family/shards/ab/ab92...shard` "
                    "to Backblaze B2 to collect Parity Shard #3 (~48 ms).",
                    "**3. Zero-Knowledge Reconstruction**: All three shards pass "
                    "BLAKE3 digest verification (`blake3_hex(&bytes) == expected_hash`). "
                    "`erasure::decode` recovers the ciphertext stripe from 2 data + 1 "
                    "parity shard, AES-256-GCM authenticates the tag and AAD, and your "
                    "decrypted tax return opens in **under 55 milliseconds**—while "
                    "Backblaze B2 still has no idea whether it just served a tax return, "
                    "a baby video, or a Linux ISO!",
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
                "Look at the final row of Table 8-2: because S3-Hive itself exposes "
                "an authentic AWS SigV4 S3 server, **your best friend's S3-Hive node "
                "in another city can act as your `PeerBackend::S3Witness`—and your "
                "Mac mini can act as theirs!** Neither friend can read the other's "
                "files, filenames, or catalogs; each simply donates a bounded storage "
                "quota (`storage_quota_bytes`) of encrypted `.shard` blobs in a "
                "geographically separate failure domain for literally zero dollars "
                "per month.",
            ),
            h2("Part II Retrospect: From Isolated Disks to a Zero-Knowledge Swarm"),
            p(
                "Pause and look at the cryptographic and networking stack we have "
                "assembled across Chapters 5 through 8. Every file enters one of three "
                "strict lanes (`Common`, `PrivateVault`, `LocalOnly`). Private Vault "
                "phrases carry 128 bits of bias-free OS entropy stretched through "
                "memory-hard Argon2id (`16 MiB, t=2, p=1`), scrubbed on drop via "
                "`ZeroizeOnDrop`, and sealed at rest in `0o600` AES-256-GCM host "
                "keystores. Stripes are encrypted *before* Reed-Solomon sharding with "
                "exact context-bound AAD, while filenames disappear behind "
                "`vault/<24hex>.enc` aliases. Devices join Swarm Groups effortlessly "
                "via `s3fly://join?...` magnet URIs or Argon2id passphrases, share "
                "16 KiB Merkle-verified `MetadataTorrent` catalogs, welcome temporary "
                "friends with airtight `PollinatorPass` badges, and slam the door on "
                "stolen laptops via fresh-entropy `key_epoch` rotation. Bytes pierce "
                "NATs over `iroh 1.6` QUIC using <1.02× binary `postcard` framing, "
                "converge with zero-waste `CatalogDigest` delta gossip under ±120s "
                "`X-Hive-Auth` MACs, and defeat house fires via zero-knowledge AWS "
                "SigV4 Cloud Witnesses."
            ),
            p(
                "Yet a distributed organism is only as resilient as its **autonomous "
                "metabolism** once the cluster has been running for months. Disks "
                "silently flip bits, laptops age along the bathtub wear-out curve, "
                "hot media goes viral across the LAN, and ransomware tries to wipe "
                "buckets in milliseconds. In Part III, we step inside S3-Hive's "
                "biological runtime—its Adaptive Immune System, Macrophage self-healing, "
                "LEDBAT repair pacing, Youth Migration, and Neuro-Endocrine AI Cortex."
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
