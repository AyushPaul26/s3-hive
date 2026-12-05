"""
Part IV (Chapters 13–14) & Part V Appendices (A–D) for:
"Designing Bio-Distributed Object Storage: Inside S3-Hive"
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


def chapter_13() -> dict:
    return {
        "part": 4,
        "part_title": "Ecosystem Compatibility, Folder Sync & Native GPU Craft",
        "part_subtitle": (
            "Dropbox-style conflict-free folder mirroring, authentic AWS S3 XML "
            "compatibility, and 60fps Apple Metal interfaces in pure Rust."
        ),
        "part_plate": "assets/plate_folder_sync_p2p.jpg",
        "number": 13,
        "title": "The Three-Way Detective: Bidirectional Local Folder Sync",
        "epigraph": (
            "Distributed file synchronization is easy right up until the moment "
            "someone deletes a file on Tuesday, boards a plane on Wednesday, and "
            "edits the same file offline over Greenland.",
            "S3-Hive Engineering Notes",
        ),
        "summary": (
            "Object storage APIs excel for backups and applications, yet everyday "
            "people live inside Finder and local directories. This chapter dissects "
            "S3-Hive's bidirectional local folder sync engine (`FolderSyncManager`), "
            "explaining why naive two-way timestamp sync silently destroys work, how "
            "a three-way BLAKE3 ledger resolves every edit, deletion, and offline "
            "conflict without losing a single byte, and how atomic file swaps and "
            "filesystem hygiene guards tame real-world OS hazards."
        ),
        "blocks": [
            h2("The Timestamp Trap: Why Naive Two-Way Sync Destroys Data"),
            p(
                "Ask a hundred software engineers to sketch a Dropbox clone on a "
                "whiteboard and ninety of them will draw the same deceptively simple "
                "algorithm: scan the local folder, list the remote bucket, compare each "
                "file's `mtime` (last-modified timestamp), and copy whichever side looks "
                "newer over the older side. For the first ten minutes of a demo, that "
                "two-way comparison appears magical. On day two in the real world, it "
                "quietly shreds user data."
            ),
            p(
                "Consider the simplest possible failure: you delete `old-tax-draft.pdf` "
                "from your MacBook at breakfast. Five seconds later, a naive two-way "
                "syncer compares the local directory (file absent) against the remote "
                "bucket (file present). Without memory of what *used* to exist, absence "
                "is mathematically indistinguishable from a brand-new remote upload! "
                "The syncer dutifully downloads `old-tax-draft.pdf` right back onto your "
                "desktop like a haunted boomerang. Flip the heuristic so absence wins, "
                "and the moment you attach a fresh laptop with an empty folder, the "
                "syncer helpfully deletes your entire family archive from the cloud."
            ),
            p(
                "Timestamps themselves are equally treacherous across heterogeneous "
                "consumer hardware. macOS APFS stores nanosecond timestamps; external "
                "exFAT or FAT32 drives quantize timestamps to two-second boundaries; "
                "Linux containers and dual-boot Windows PCs regularly drift by seconds "
                "or hours before NTP steps the clock backward; and extracting a `.zip` "
                "archive restores historical `mtime` values from years earlier, causing "
                "a newly unpacked edit to look 'older' than the cloud copy it was meant "
                "to replace. Worse still, when two family members edit `trip-budget.xlsx` "
                "offline on separate flights, 'newest timestamp wins' silently incinerates "
                "the slower typist's entire afternoon of work."
            ),
            analogy(
                "The Three-Way Detective",
                "Imagine walking into a museum gallery and seeing an empty hook on the "
                "wall while the curator's inventory book still lists a painting in the "
                "vault. A **two-way** observer staring only at the hook and the vault "
                "cannot tell whether the painting was newly acquired for the vault "
                "(meaning you should hang it on the hook) or whether someone took it off "
                "the hook to retire it (meaning you should remove it from the vault).\n\n"
                "Now hand a **Three-Way Detective** one extra piece of evidence: a "
                "Polaroid photograph taken the last time the gallery and vault agreed. "
                "If the painting was *not* in the Polaroid, it must be a brand-new "
                "acquisition—hang it immediately. If the painting *was* in the Polaroid "
                "and the vault's copy has not changed since the photo was taken, the "
                "missing hook is an intentional removal—retire the vault copy. And if "
                "the painting was in the Polaroid, vanished from the hook, *and* was "
                "repainted in the vault after the photo was snapped, we have a conflict "
                "where caution wins—restore the repainted canvas instead of destroying "
                "new artwork. In S3-Hive, that Polaroid is `folder_sync.json`: a "
                "cryptographic BLAKE3 ledger of the last synchronized ground truth.",
            ),
            p(
                "By discarding filesystem modification clocks from its decision logic "
                "and comparing cryptographic content hashes across three states—"
                "**Local Now (`L`)**, **Remote Now (`R`)**, and **Last Known Ledger "
                "(`B`, the base state)**—S3-Hive transforms folder synchronization from "
                "a fragile heuristic into a deterministic state machine with zero silent "
                "data loss."
            ),
            h2("Inside FolderSyncManager: Persistent Rules and the Three-Way Ledger"),
            p(
                "The entire local synchronization daemon lives in a single crisp, "
                "auditable module: `crates/s3-fly-swarm/src/folder_sync.rs`. Rather than "
                "relying on brittle platform-specific kernel file-watcher APIs that drop "
                "events during sleep/wake cycles, Docker bind-mount transitions, or "
                "massive `git checkout` bursts, `FolderSyncManager` maintains a durable "
                "rule registry and per-file cryptographic ledger on disk at "
                "`<data_dir>/folder_sync.json`, guarded in memory by a `parking_lot::RwLock`."
            ),
            p(
                "Each synchronized directory is described by a `FolderSyncRule` binding "
                "an absolute OS path (`local_path`) to a target S3-Hive `bucket`, an "
                "optional key `prefix` (normalized to strip leading and trailing slashes), "
                "and a strict `StorageVisibility` privacy lane (`Common`, `PrivateVault`, "
                "or `LocalOnly`). Alongside the rules map, `SyncPersistedState` stores "
                "the three-way base ledger: a nested `BTreeMap` keyed by `rule_id` and "
                "normalized POSIX relative path (`rel_path`), pointing to a "
                "`SyncedFileRecord`."
            ),
            code(
                "rust",
                "Listing 13-1: Persistent sync rules, three-way ledger record, and atomic state commit (crates/s3-fly-swarm/src/folder_sync.rs)",
                """
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FolderSyncRule {
    pub id: String,
    pub local_path: PathBuf,
    pub bucket: String,
    #[serde(default)]
    pub prefix: String,
    #[serde(default)]
    pub scope: StorageVisibility,
    #[serde(default = "default_true")]
    pub enabled: bool,
    pub created_at: DateTime<Utc>,
    pub last_synced_at: Option<DateTime<Utc>>,
    #[serde(default)]
    pub last_uploaded: usize,
    #[serde(default)]
    pub last_downloaded: usize,
    #[serde(default)]
    pub last_deleted: usize,
    #[serde(default)]
    pub last_conflicts: usize,
}

/// Last known synchronized state of one relative file path for 3-way merge.
#[derive(Debug, Clone, Serialize, Deserialize)]
struct SyncedFileRecord {
    local_blake3: String,
    remote_blake3_root: String,
    remote_version_id: String,
    size: u64,
    synced_at: DateTime<Utc>,
}

fn persist_locked(&self, st: &SyncPersistedState) -> Result<()> {
    let json = serde_json::to_vec_pretty(st)
        .map_err(|e| S3FlyError::Serialization(e.to_string()))?;
    let tmp = self.root.join(format!("folder_sync.{}.tmp", Uuid::new_v4()));
    {
        let mut f = File::create(&tmp)?;
        f.write_all(&json)?;
        f.sync_all()?;
    }
    fs::rename(&tmp, &self.state_path)?;
    Ok(())
}
                """,
            ),
            clever(
                "Why SyncedFileRecord Tracks Both local_blake3 and remote_blake3_root",
                "A subtle trap awaits anyone syncing an encrypted, erasure-coded object "
                "store: the hash of the plaintext file on your MacBook (`local_blake3`) "
                "is *never* equal to the encrypted shard Merkle root stored in the "
                "catalog (`remote_blake3_root`), because every `PUT` generates a fresh "
                "96-bit AES-256-GCM nonce per stripe! Two identical plaintexts uploaded "
                "at different times produce completely different ciphertexts and Merkle "
                "roots.\n\n"
                "By recording `local_blake3` (plaintext digest), `remote_blake3_root` "
                "(encrypted shard Merkle root), and `remote_version_id` together in "
                "`SyncedFileRecord`, `FolderSyncManager` can answer 'did local change?' "
                "purely by hashing disk bytes, and 'did remote change?' purely from the "
                "cheap metadata listing (`list_objects_v2`) without downloading a single "
                "remote shard! Remote payload bytes are only fetched when the remote "
                "catalog actually changed—or when both sides diverged and we need to "
                "check whether concurrent edits converged to identical plaintext.",
            ),
            h3("The 5-Second Autonomous Background Loop"),
            p(
                "When `HiveOrganism::spawn_background_loops()` boots (in "
                "`crates/s3-fly-swarm/src/organism.rs`), loop #7 wakes every **5 seconds** "
                "on the Tokio runtime and executes `folder_sync.sync_all_enabled(&org7)`. "
                "Every 6th tick (30 seconds), the same lightweight scheduler piggybacks "
                "`refresh_local_telemetry()` to update live OS disk free space and uptime "
                "metrics. Operators and automated tests can also trigger an immediate "
                "synchronization pass on demand via `POST /_fly/sync-folders/{id}/run` or "
                "pause a rule temporarily without discarding its ledger via "
                "`POST /_fly/sync-folders/{id}/toggle`."
            ),
            p(
                "Notice a vital async-engineering detail inside `sync_rule_once`: reading "
                "and BLAKE3-hashing every local file is synchronous disk and CPU I/O. "
                "Running `scan_local_dir` directly on a Tokio worker thread would starve "
                "concurrent S3 HTTP handlers and SWIM gossip heartbeats. Therefore, step 1 "
                "offloads the entire recursive directory walk onto Tokio's dedicated "
                "blocking thread pool via `tokio::task::spawn_blocking(move || scan_local_dir(&local_root)).await`, "
                "returning a deterministic `BTreeMap<String, (String, u64)>` mapping "
                "relative paths to `(blake3_hex, size_bytes)`."
            ),
            p(
                "Step 2 snapshots the remote state from `hive.list_objects_v2(&rule.bucket, \"\", None, 1000, None)`, "
                "skipping `is_delete_marker` tombstones and `.s3fly_folder` directory "
                "placeholders, filtering strictly to `obj.storage_scope == rule.scope` "
                "and `viewer.can_view_object(&obj)`, and stripping any configured "
                "`rule.prefix`. Step 3 forms the sorted union of every path known to any "
                "of the three worlds and evaluates the reconciliation algebra."
            ),
            h2("The Six-Case, Eight-Scenario Reconciliation Algebra"),
            p(
                "Let `L` denote the current local filesystem snapshot, `R` denote the "
                "current remote S3-Hive catalog snapshot for `(bucket, scope, prefix)`, "
                "and `B` denote the previous synchronized ledger persisted in "
                "`folder_sync.json`. For every relative path `p` in the universe of "
                "candidate paths, the reconciler evaluates a pure total function over "
                "the triple `(L[p], R[p], B[p])`:"
            ),
            eq(
                "P = keys(L) &cup; keys(R) &cup; keys(B) &nbsp;&nbsp;&rArr;&nbsp;&nbsp; "
                "&Delta;(p) = Reconcile( L[p], R[p], B[p] ) &nbsp; &forall; p &isin; P",
                "Where `local_changed` = (`L[p].blake3 != B[p].local_blake3`) and "
                "`remote_changed` = (`R[p].blake3_root != B[p].remote_blake3_root` OR "
                "`R[p].version_id != B[p].remote_version_id`).",
            ),
            fig(
                "../diagrams/08-bidirectional-folder-sync-and-p2p.svg",
                "Figure 13-1: Bidirectional 3-way BLAKE3 local folder sync reconciler, iroh QUIC v2 binary framing, and complete conflict decision matrix.",
                "wide",
            ),
            p(
                "Because each element of the triple `(local_opt, remote_opt, prev_opt)` "
                "is an `Option`, Rust's exhaustive `match` compiler enforces that every "
                "combinatorial state is explicitly handled. Expanding `Case C`, `Case D`, "
                "and `Case E` by their `local_changed` and `remote_changed` predicates "
                "yields the complete six-case, eight-scenario truth table codified in "
                "Table 13-1."
            ),
            table(
                "Table 13-1: Complete Three-Way Reconciliation Decision Matrix (`FolderSyncManager::sync_rule_once`)",
                [
                    "Case",
                    "Local (`L`)",
                    "Remote (`R`)",
                    "Ledger (`B`)",
                    "Condition & Semantic Meaning",
                    "Action Taken & Ledger Update",
                ],
                [
                    [
                        "**A**",
                        "Present",
                        "Absent",
                        "Absent",
                        "Brand-new local file created since last sync.",
                        "Encrypt & RS-upload via `put_object_scoped`; insert new `SyncedFileRecord` (`uploaded += 1`).",
                    ],
                    [
                        "**B**",
                        "Absent",
                        "Present",
                        "Absent",
                        "Brand-new remote object uploaded from another device.",
                        "Download via `get_object_for_viewer`, swap atomically onto disk; insert ledger record (`downloaded += 1`).",
                    ],
                    [
                        "**C1**",
                        "Absent",
                        "Present",
                        "Present",
                        "**Delete vs. Edit Conflict**: Local deleted, but `remote_changed == true`.",
                        "Safety wins! Pull new remote version atomically to disk instead of deleting remote edits (`downloaded += 1`).",
                    ],
                    [
                        "**C2**",
                        "Absent",
                        "Present",
                        "Present",
                        "**Clean Local Delete**: Local deleted and `remote_changed == false`.",
                        "Propagate deletion to Hive (`delete_object(..., \"folder-sync\")`); remove ledger entry (`deleted_remote += 1`).",
                    ],
                    [
                        "**D1**",
                        "Present",
                        "Absent",
                        "Present",
                        "**Edit vs. Delete Conflict**: Remote deleted, but `local_changed == true`.",
                        "Safety wins! Preserve local edit by re-uploading to Hive; refresh ledger record (`uploaded += 1`).",
                    ],
                    [
                        "**D2**",
                        "Present",
                        "Absent",
                        "Present",
                        "**Clean Remote Delete**: Remote deleted and `local_changed == false`.",
                        "Remove local file (`fs::remove_file`); remove ledger entry (`deleted_local += 1`).",
                    ],
                    [
                        "**E1**",
                        "Present",
                        "Present",
                        "Present",
                        "`(local_changed=false, remote_changed=false)` — Steady state.",
                        "Zero I/O, zero network traffic (`unchanged += 1`).",
                    ],
                    [
                        "**E2**",
                        "Present",
                        "Present",
                        "Present",
                        "`(local_changed=true, remote_changed=false)` — Unilateral local edit.",
                        "Push updated local bytes to Hive; advance ledger (`uploaded += 1`).",
                    ],
                    [
                        "**E3**",
                        "Present",
                        "Present",
                        "Present",
                        "`(local_changed=false, remote_changed=true)` — Unilateral remote edit.",
                        "Pull updated remote bytes atomically to disk; advance ledger (`downloaded += 1`).",
                    ],
                    [
                        "**E4**",
                        "Present",
                        "Present",
                        "Present / Absent",
                        "Both modified (or first-time join), **identical plaintext BLAKE3**.",
                        "Convergent edit! Refresh ledger with remote root/version; no conflict copy created (`unchanged += 1`).",
                    ],
                    [
                        "**E5**",
                        "Present",
                        "Present",
                        "Present / Absent",
                        "**True Offline Conflict**: Both modified (or first-join) with *different* plaintext.",
                        "Copy local edit to `<stem>.sync-conflict-<node>.<ext>`, atomically write remote bytes to canonical path (`conflicts_preserved += 1`).",
                    ],
                    [
                        "**F**",
                        "Absent",
                        "Absent",
                        "Present",
                        "Both sides deleted independently while offline.",
                        "Prune stale ledger entry (`next_ledger.remove(&rel)`).",
                    ],
                ],
            ),
            h3("Why Edit Always Beats Delete (Cases C1 and D1)"),
            p(
                "Pay close attention to the asymmetry baked into Cases C1 and D1. "
                "Suppose Alice deletes `roadmap.md` on her Studio Mac at 10:00 AM while "
                "Bob is offline editing `roadmap.md` on a train. When Bob reconnects, "
                "his local syncer sees `(Some(bob_hash), None, Some(prev))`. Because "
                "`bob_hash != prev.local_blake3`, Case D1 fires: rather than obeying "
                "Alice's deletion and wiping out two hours of Bob's writing, S3-Hive "
                "re-uploads Bob's modified version into the Hive so Alice receives it "
                "on her next 5-second pass. Symmetrically, if Bob deleted the file on "
                "the train while Alice edited it at home, Case C1 observes "
                "`remote_changed == true` and pulls Alice's updated file back to Bob's "
                "disk. Deletions *only* propagate when the opposite side is verifiably "
                "untouched since the last ledger checkpoint."
            ),
            h3("Zero-Data-Loss Offline Conflicts and Convergent Short-Circuiting (Case E)"),
            p(
                "The hardest case in distributed synchronization is **Case E5**: both "
                "devices edited the exact same path independently while partitioned, or "
                "a user links a non-empty local folder to an already-populated bucket "
                "for the very first time (`prev_opt == None`). Before creating a conflict "
                "artifact, `FolderSyncManager` performs a clever deduplication check: "
                "it downloads the remote plaintext bytes and computes "
                "`let remote_plain_hash = blake3_hex(&remote_bytes)`. If "
                "`&remote_plain_hash == l_hash` (for instance, both machines ran the same "
                "code formatter, or the user copied a folder via USB before enabling "
                "sync), Case E4 fast-forwards the ledger silently with zero spurious "
                "conflict files!"
            ),
            p(
                "Only when the two plaintext digests genuinely diverge does S3-Hive "
                "invoke `make_conflict_path(&abs_local, &hive.local_node_id)`. The "
                "helper preserves the file extension so macOS Quick Look, Excel, and "
                "Photoshop still open the conflict copy effortlessly, slugifying the "
                "local node ID into `<stem>.sync-conflict-<slugified_node>.<ext>` "
                "(for example, `notes.sync-conflict-hive-node-1.txt`). First it copies "
                "the local edit safely to the conflict sibling; next it atomically swaps "
                "the canonical remote bytes into `abs_local` and updates the ledger to "
                "track the canonical file. On the *very next* 5-second tick, the newly "
                "created `.sync-conflict-*` sibling looks like a brand-new local file "
                "(Case A!) and automatically uploads into S3-Hive so every other device "
                "in the family or team can inspect and merge both versions."
            ),
            code(
                "rust",
                "Listing 13-2: True offline conflict preservation and extension-safe conflict naming (crates/s3-fly-swarm/src/folder_sync.rs)",
                """
(true, true) => {
    // TRUE CONFLICT: BOTH sides edited offline!
    // Check if contents actually ended up identical first.
    if let Ok((_, remote_bytes)) = hive
        .get_object_for_viewer(&rule.bucket, r_key, None, &viewer)
        .await
    {
        let remote_plain_hash = blake3_hex(&remote_bytes);
        if &remote_plain_hash == l_hash {
            next_ledger.insert(rel, SyncedFileRecord {
                local_blake3: l_hash.clone(),
                remote_blake3_root: r_root.clone(),
                remote_version_id: r_ver.clone(),
                size: *l_size,
                synced_at: Utc::now(),
            });
            report.unchanged += 1;
        } else {
            // Preserve local edit in `<stem>.sync-conflict-<node>.<ext>`
            // and write remote version cleanly to `abs_local` — ZERO DATA LOSS!
            let conflict_path =
                make_conflict_path(&abs_local, &hive.local_node_id);
            let _ = fs::copy(&abs_local, &conflict_path);
            if write_file_atomic(&abs_local, &remote_bytes).is_ok() {
                next_ledger.insert(rel, SyncedFileRecord {
                    local_blake3: remote_plain_hash,
                    remote_blake3_root: r_root.clone(),
                    remote_version_id: r_ver.clone(),
                    size: remote_bytes.len() as u64,
                    synced_at: Utc::now(),
                });
                report.conflicts_preserved += 1;
            }
        }
    }
}

fn make_conflict_path(orig: &Path, node_id: &str) -> PathBuf {
    let tag = s3_fly_core::slugify_bucket(node_id);
    let stem = orig.file_stem()
        .map(|s| s.to_string_lossy().to_string())
        .unwrap_or_else(|| "file".to_string());
    let name = match orig.extension().map(|e| e.to_string_lossy().to_string()) {
        Some(ext) if !ext.is_empty() => format!("{stem}.sync-conflict-{tag}.{ext}"),
        _ => format!("{stem}.sync-conflict-{tag}"),
    };
    orig.with_file_name(name)
}
                """,
            ),
            h2("Crash-Safe Atomic Swaps & Real-World Filesystem Hazards"),
            p(
                "Writing a sync engine that passes unit tests on synthetic in-memory "
                "trees is straightforward. Surviving a real macOS Finder directory or "
                "Linux workstation requires defending against four relentless filesystem "
                "hazards: torn writes during power loss, OS clutter storms, infinite "
                "symlink recursion, and privacy-lane leakage."
            ),
            h3("Atomic Download Swaps (`write_file_atomic`)"),
            p(
                "Never truncate and stream downloaded bytes directly into a user's live "
                "document path. If the laptop battery dies halfway through writing a "
                "40 MiB Keynote deck—or if macOS Spotlight or Preview opens the file "
                "while only half its bytes have landed—the user experiences corrupted "
                "reads or a zero-byte file. S3-Hive avoids torn writes entirely via "
                "POSIX atomic replacement in `write_file_atomic`:"
            ),
            code(
                "rust",
                "Listing 13-3: Crash-safe atomic swap and filesystem hazard guards (crates/s3-fly-swarm/src/folder_sync.rs)",
                """
fn write_file_atomic(target: &Path, data: &[u8]) -> Result<()> {
    if let Some(parent) = target.parent() {
        fs::create_dir_all(parent)?;
    }
    let tmp = target.with_extension(
        format!("s3hive-tmp-{}", &Uuid::new_v4().to_string()[..6])
    );
    {
        let mut f = File::create(&tmp)?;
        f.write_all(data)?;
        f.sync_all()?;
    }
    fs::rename(&tmp, target)?;
    Ok(())
}

fn should_ignore_rel_path(rel: &str) -> bool {
    for seg in rel.split('/') {
        if seg.is_empty()
            || seg == ".DS_Store"
            || seg == ".git"
            || seg == "Thumbs.db"
            || seg.starts_with("._")
            || seg.ends_with(".tmp")
            || seg.ends_with(".part")
            || seg.ends_with(".s3hive-tmp")
        {
            return true;
        }
    }
    false
}
                """,
            ),
            p(
                "Because `tmp` is created in the exact same parent directory as `target` "
                "(guaranteeing the same filesystem mount point), `f.sync_all()` flushes "
                "the file's data blocks and inode metadata to non-volatile NAND before "
                "`fs::rename(&tmp, target)` atomically flips the directory entry pointer. "
                "Any concurrent reader sees either the complete old file or the complete "
                "new file—never a half-written intermediate state. Notice too that the "
                "exact same `write -> sync_all -> rename` discipline protects "
                "`folder_sync.json` itself in `persist_locked` (Listing 13-1)."
            ),
            h3("OS Clutter Filters, Symlink Loops & Cross-Platform Paths"),
            p(
                "Desktop operating systems scatter hidden metadata files into folders the "
                "instant a user opens them in Finder or Explorer. Syncing those artifacts "
                "across machines causes endless ping-pong conflicts and pollutes S3 "
                "buckets. `should_ignore_rel_path` inspects every path segment (so nested "
                "clutter inside subdirectories is also caught) and drops:"
            ),
            bullets([
                "**macOS Finder & Resource Forks (`.DS_Store`, `._*`)**: Finder rewrites `.DS_Store` merely for scrolling a window; AppleDouble `._*` sidecars contain extended attributes meaningless on Linux.",
                "**Windows Explorer Thumbnails (`Thumbs.db`)**: Locked database caches that generate constant false modifications.",
                "**Git Metadata Directories (`.git`)**: Synchronizing `.git/index` and loose packfiles asynchronously across two machines is notorious for corrupting repositories when `HEAD` updates before pack objects arrive. Excluding `.git` prevents silent repository destruction while still syncing working-tree source files.",
                "**In-Flight Partial Downloads (`*.tmp`, `*.part`, `*.s3hive-tmp`)**: Prevents uploading Chrome/Safari half-finished `.part` downloads or S3-Hive's own staging files.",
            ]),
            warning(
                "Why Symlinks Are Strictly Skipped (ft.is_symlink)",
                "During `scan_recursive`, S3-Hive inspects `entry.file_type()?` (which "
                "uses `lstat` rather than following links) and executes "
                "`if ft.is_symlink() { continue; }`. Following symbolic links creates "
                "two severe failure modes: (1) an accidental cyclic link (`ln -s .. loop`) "
                "traps the 5-second scanner in infinite recursion until the process hits "
                "`ENAMETOOLONG` or exhausts RAM, and (2) a malicious archive unpacked into "
                "a synced folder containing a symlink to `~/.ssh/id_ed25519` or "
                "`/etc/passwd` would silently exfiltrate host secrets into a shared family "
                "bucket. Refusing to traverse symlinks shuts down both hazards completely.",
            ),
            p(
                "Finally, `scan_recursive` normalizes Windows backslashes via "
                "`rel_path.to_string_lossy().replace('\\\\', \"/\")` so S3 keys always "
                "use canonical POSIX forward slashes regardless of host OS, and "
                "`guess_content_type` maps extensions (`.png`, `.jpg`, `.webp`, `.mp4`, "
                "`.mov`, `.pdf`, `.json`, `.md`, `.txt`, `.rs`) to accurate MIME types "
                "so synced files preview natively in browsers and the S3-Hive Web UI."
            ),
            h3("Scope-Aware Zero-Knowledge Syncing (`Common`, `PrivateVault`, `LocalOnly`)"),
            p(
                "Every `FolderSyncRule` carries a `scope: StorageVisibility`. This makes "
                "Dropbox-style local mirroring work seamlessly with S3-Hive's three "
                "privacy lanes from Part II:"
            ),
            bullets([
                "**`Common` Sync Rules**: Mirror a shared folder such as `~/FamilyPhotos` into a shared bucket (`family-cloud`). Every device in the Swarm Group receives the files via SWIM catalog gossip + encrypted Reed-Solomon shards.",
                "**`PrivateVault` Sync Rules**: Mirror a sensitive local folder such as `~/Taxes-2026` with zero-knowledge privacy. When scanning remote objects, `sync_rule_once` checks `obj.storage_scope == rule.scope && viewer.can_view_object(&obj)` and decrypts each opaque vault object key back to its plaintext path via `hive.resolve_readable_key(&rule.bucket, &obj)`. On your MacBook, you see clean filenames like `w2-2026.pdf`; on your brother's NAS hosting your Reed-Solomon shards, the catalog holds only an encrypted key and opaque ciphertext shards!",
                "**`LocalOnly` Sync Rules**: Provide versioned, crash-safe local archival into the node's own `DiskShardStore` without replicating a single byte to peers.",
            ]),
            h2("Worked Trace: An Offline Airplane Edit & Conflict-Free Recovery"),
            p(
                "To see all three layers working together—the 3-way BLAKE3 ledger, "
                "atomic file swaps, conflict preservation, and NAT-traversing P2P "
                "replication—let us trace a realistic family trip planning file, "
                "`quarterly-plan.md`, mirrored between **Laptop A** (`macbook-pro`) and "
                "**Studio Mac B** (`mac-studio`) in bucket `family-cloud` (scope `Common`)."
            ),
            table(
                "Table 13-2: Chronological End-to-End Trace of Concurrent Offline Editing & Zero-Data-Loss Resolution",
                ["Time", "Event", "Laptop A State `(L, R, B)`", "Reconciler Action & Resulting Files"],
                [
                    [
                        "**T0**",
                        "Laptop A creates `quarterly-plan.md` (`h0`) while online.",
                        "`(Some(h0), None, None)` -> **Case A**",
                        "Laptop A encrypts, RS-encodes, and uploads `v1` (`root1`). Ledger records `(h0, root1, v1)`. Studio Mac B runs **Case B** 5s later and atomically pulls `h0`.",
                    ],
                    [
                        "**T1**",
                        "Laptop A boards a flight (offline). User A edits file -> `hA`. Meanwhile at home, User B edits file -> `hB`.",
                        "Laptop A unreachable; Studio B sees `(Some(hB), Some(root1,v1), Some(h0,root1,v1))` -> **Case E2**",
                        "Studio B uploads `v2` (`root2`) across the hive and updates its ledger to `(hB, root2, v2)`.",
                    ],
                    [
                        "**T2**",
                        "Laptop A lands and connects to hotel Wi-Fi. `iroh 1.6` QUIC punches through hotel NAT and gossips catalog delta (`v2`, `root2`).",
                        "Laptop A scans disk (`hA`) and catalog (`root2, v2`) vs ledger (`h0, root1, v1`). Both `local_changed` and `remote_changed` are `true` -> **Case E5**.",
                        "Laptop A downloads `v2` plaintext (`hB`), confirms `hB != hA`, copies `hA` to `quarterly-plan.sync-conflict-macbook-pro.md`, and atomically swaps `hB` into `quarterly-plan.md`.",
                    ],
                    [
                        "**T3**",
                        "5 seconds later (next sync tick on Laptop A).",
                        "`quarterly-plan.sync-conflict-macbook-pro.md` has `(Some(hA), None, None)` -> **Case A**.",
                        "Conflict sibling automatically uploads to Hive; Studio Mac B downloads it via **Case B** so both people see both edits!",
                    ],
                    [
                        "**T4**",
                        "User A merges both edits into `quarterly-plan.md` (`hM`) and deletes the `.sync-conflict` file.",
                        "`quarterly-plan.md`: **Case E2** (upload `hM`). Conflict sibling: `(None, Some(unchanged), Some(prev))` -> **Case C2**.",
                        "Merged `hM` replicates cleanly to Studio Mac B (**Case E3**); clean deletion of the conflict sibling propagates (**Case D2**), leaving both folders spotless.",
                    ],
                ],
            ),
            note(
                "How Sync Traffic Crosses Hotel Firewalls Without Port Forwarding",
                "Look closely at step **T2** in Table 13-2 and the lower half of Figure 13-1. "
                "When Laptop A wakes up behind hotel carrier-grade NAT, `FolderSyncManager` "
                "never opens a single custom socket: it simply calls `hive.put_object_scoped` "
                "and `hive.get_object_for_viewer`. Beneath `HiveOrganism`, S3-Hive's "
                "`iroh 1.6` QUIC v2 transport (`ALPN = b\"s3-hive/p2p/2\"`) encapsulates "
                "binary `postcard`-encoded `P2pRequest` frames prefixed with the 4-byte "
                "magic header `SH\\x02\\x00` (up to `MAX_FRAME_BYTES = 64 MiB`), punching "
                "UDP holes directly to home peers or transparently relaying through "
                "encrypted N0 DERP relays when symmetrical NAT blocks direct UDP. Folder "
                "sync inherits global zero-config NAT traversal automatically.",
            ),
        ],
    }


def chapter_14() -> dict:
    return {
        "part": 4,
        "part_title": "Ecosystem Compatibility, Folder Sync & Native GPU Craft",
        "part_subtitle": (
            "Dropbox-style conflict-free folder mirroring, authentic AWS S3 XML "
            "compatibility, and 60fps Apple Metal interfaces in pure Rust."
        ),
        "number": 14,
        "title": "Speaking Native S3 & Painting 60 FPS Honeycombs on Apple Metal",
        "epigraph": (
            "A storage engine nobody's tools can talk to is a science project; "
            "a storage engine nobody's family wants to open is an abandoned science project.",
            "S3-Hive Design Manifesto",
        ),
        "summary": (
            "This chapter bridges the two outward faces of S3-Hive: machines and "
            "humans. Part A dissects the `s3-fly-server` HTTP gateway built on "
            "`axum 0.8`, showing how authentic AWS S3 XML serialization, SigV4 "
            "verification, streaming multipart uploads, and O(1) stripe-selective "
            "HTTP 206 range seeks let `aws s3`, `restic`, and `rclone` work untouched. "
            "Part B steps inside `s3-fly-desktop`, exploring Discord's *Project "
            "Phoenix* pure-Rust GPUI architecture, the non-blocking Tokio ↔ GPUI "
            "async bridge, 60 FPS isometric 3D Metal honeycomb rendering, and "
            "progressive-disclosure Apple HIG Daylight design across native desktop "
            "and the zero-CDN embedded Web PWA."
        ),
        "blocks": [
            h2("Part A: Speaking Authentic AWS S3 REST XML (s3-fly-server)"),
            p(
                "One of the quietest traps in storage engineering is inventing a bespoke "
                "REST JSON API and promising to write CLI tools, backup integrations, "
                "and mobile SDKs 'later.' The real world already standardized on a "
                "universal object-storage lingua franca twenty years ago: the **Amazon "
                "S3 REST XML protocol**. By speaking S3 faithfully down to its XML "
                "namespace (`http://s3.amazonaws.com/doc/2006-03-01/`), ETag quoting "
                "conventions, query-string subresource dispatch, and AWS Signature "
                "Version 4 (`AWS4-HMAC-SHA256`) cryptography, S3-Hive instantly unlocks "
                "decades of battle-tested ecosystem tools—`aws s3`, `restic`, `rclone`, "
                "`boto3`, `s5cmd`, Cyberduck, and every modern media player—with zero "
                "custom plugins or kernel FUSE drivers."
            ),
            h3("Unified Router Architecture on `axum 0.8`"),
            p(
                "In `crates/s3-fly-server/src/router.rs`, `build_router_with_options` "
                "mounts four distinct protocol planes onto a single `axum 0.8` router "
                "wrapped in `tower_http::cors::CorsLayer` and a generous "
                "`DefaultBodyLimit::max(2 * 1024 * 1024 * 1024)` (2 GiB per request, "
                "allowing large single-shot PUTs and huge multipart chunks without "
                "axum's default 2 MiB ceiling):"
            ),
            bullets([
                "**Human Web UI & Mobile PWA (`/ui`, `/ui/manifest.json`)**: Plus clever browser content negotiation on `GET /`—when a browser sends `Accept: text/html` with no S3 query parameters, `s3_list_buckets` issues an HTTP `307 Temporary Redirect` straight to `/ui`, while `aws s3 ls` and `curl` receive pure `ListAllMyBucketsResult` XML.",
                "**Organism Control & Telemetry Plane (`/_fly/*`)**: JSON endpoints powering the Web UI, CLI operators, Pollinator passes, encrypted S3 Cloud Witnesses, local folder sync rules, AI Cortex evolution, and chaos-testing triggers.",
                "**Mutually Authenticated Mesh RPC Plane (`/_peer/*`)**: Peer-to-peer shard replication, SWIM gossip deltas, and BitTorrent Swarm Group piece exchange protected by `X-Hive-Auth` BLAKE3 MACs.",
                "**Standard AWS S3 Path-Style REST Plane (`/`, `/{bucket}`, `/{bucket}/{*key}`)**: Dispatched dynamically by HTTP verb and query-string subresource (`?versioning`, `?encryption`, `?lifecycle`, `?tagging`, `?policy`, `?cors`, `?versions`, `?uploads`, `?delete`, `?uploadId=...&partNumber=...`).",
            ]),
            p(
                "XML responses are generated through `crates/s3-fly-server/src/xml.rs` "
                "(alongside `quick-xml 0.37` in the workspace dependencies), with strict "
                "RFC entity escaping (`xml_escape` converting `&`, `<`, `>`, `\"`, `'`) "
                "so filenames containing apostrophes or ampersands never produce malformed "
                "XML that crashes `aws-sdk` or `restic`. Notice how every `s3_err_response` "
                "returns an authentic `<Error><Code>...</Code><Message>...</Message>"
                "<Resource>...</Resource><RequestId>...</RequestId></Error>` payload with "
                "an `x-amz-request-id` UUID header and exact HTTP status codes (`404 NoSuchKey`, "
                "`403 AccessDenied`, `403 SignatureDoesNotMatch`, `412 PreconditionFailed`, "
                "`416 InvalidRange`, `503 SlowDown`)."
            ),
            h3("The Unified Security & SigV4 Admission Gate"),
            p(
                "Before any S3 bucket or object handler touches storage, it passes "
                "through `check_immune_and_presign` (Listing 14-1). This single gate "
                "unifies three defenses in under 90 lines of Rust: per-client adaptive "
                "rate limiting via `ImmuneSystem::check_rate_limit`, full query-string "
                "presigned URL verification (`X-Amz-Algorithm=AWS4-HMAC-SHA256`), and "
                "full `Authorization: AWS4-HMAC-SHA256` header verification—including "
                "cryptographic validation of `x-amz-content-sha256` against the actual "
                "request body bytes while honoring `UNSIGNED-PAYLOAD` and "
                "`STREAMING-*` markers sent by AWS SDKs."
            ),
            code(
                "rust",
                "Listing 14-1: Unified Immune rate-limiter and AWS SigV4 verification gate (crates/s3-fly-server/src/router.rs)",
                """
fn check_immune_and_presign(
    state: &AppState,
    method: &Method,
    uri: &Uri,
    headers: &HeaderMap,
    query: &BTreeMap<String, String>,
    body: &[u8],
) -> std::result::Result<(), Response> {
    let client = client_key_from_headers(headers);
    if let Err(wait_ms) = state.hive.immune.check_rate_limit(&client) {
        return Err(s3_err_response(
            S3FlyError::SlowDown(format!("retry after {wait_ms}ms")),
            uri.path(),
        ));
    }

    let mut authenticated = false;

    if query.contains_key("X-Amz-Algorithm") {
        let host = headers.get("host").and_then(|v| v.to_str().ok())
            .unwrap_or(&state.hive.bind_addr);
        verify_presigned_query(
            method.as_str(), uri.path(), host, query, &state.hive.creds, Utc::now(),
        ).map_err(|e| s3_err_response(e, uri.path()))?;
        authenticated = true;
    } else if let Some(auth_hdr) = headers
        .get("authorization")
        .and_then(|v| v.to_str().ok())
    {
        if auth_hdr.starts_with("AWS4-HMAC-SHA256 ") {
            let mut hdr_map = BTreeMap::new();
            for (k, v) in headers.iter() {
                if let Ok(s) = v.to_str() {
                    hdr_map.insert(k.as_str().to_ascii_lowercase(), s.to_string());
                }
            }
            let declared_sha = hdr_map.get("x-amz-content-sha256")
                .map(String::as_str).unwrap_or("");
            let actual_sha = sha256_hex(body);
            let payload_hash = if declared_sha == "UNSIGNED-PAYLOAD"
                || declared_sha.starts_with("STREAMING-")
            {
                declared_sha
            } else {
                if !declared_sha.is_empty() && declared_sha != actual_sha {
                    return Err(s3_err_response(
                        S3FlyError::SignatureDoesNotMatch(
                            "x-amz-content-sha256 mismatch with request body".into()
                        ),
                        uri.path(),
                    ));
                }
                actual_sha.as_str()
            };
            verify_sigv4_header(
                method.as_str(), uri.path(), uri.query().unwrap_or(""),
                &hdr_map, payload_hash, auth_hdr, &state.hive.creds,
            ).map_err(|e| s3_err_response(e, uri.path()))?;
            authenticated = true;
        }
    }

    if state.require_s3_auth && !authenticated {
        let is_ui_session =
            state.web_auth.is_enabled() && state.web_auth.is_authorized(headers);
        let has_pass =
            headers.get("x-s3fly-pass").is_some() || query.contains_key("pass");
        if !is_ui_session && !has_pass {
            return Err(s3_err_response(
                S3FlyError::AccessDenied(
                    "S3 request requires AWS SigV4 header or presigned URL".into(),
                ),
                uri.path(),
            ));
        }
    }
    Ok(())
}
                """,
            ),
            h3("O(1) Stripe-Selective Range Reads & Ecosystem Feature Matrix"),
            p(
                "One feature deserves special applause when streaming 4K home videos or "
                "restoring single files from multi-gigabyte `restic` packfiles: **HTTP "
                "206 Byte-Range reads** (`Range: bytes=start-end` or suffix `bytes=-N`). "
                "In naive erasure-coded stores, answering a 64 KiB range request in the "
                "middle of a 2 GiB movie requires downloading and Reed-Solomon decoding "
                "all 2 GiB just to slice out 64 KiB! In `s3_object_dispatch`, S3-Hive "
                "parses the `Range` header via `parse_byte_range`, calls "
                "`hive.get_object_range_for_viewer`, and decodes **only the stripes "
                "intersecting `[start, end]`**, returning `206 Partial Content`, "
                "`Content-Range: bytes start-end/total`, and an observability header "
                "`x-hive-stripes-decoded: 1`. Seeking to minute 42 of a 4 GiB video "
                "decodes a single 4 MiB stripe in O(1) time and O(1) RAM!"
            ),
            table(
                "Table 14-1: S3 Wire-Compatibility Matrix Across Production Ecosystem Clients",
                ["S3 Feature", "Wire Contract (`s3-fly-server`)", "Real-World Ecosystem Consumer"],
                [
                    [
                        "**Hierarchical Listing**",
                        "`GET /{b}?list-type=2&prefix=&delimiter=/&continuation-token=` -> `<ListBucketResult>` with `<Contents>` & `<CommonPrefixes>`",
                        "`aws s3 ls`, `rclone lsd/lsf`, Cyberduck folder tree browsing",
                    ],
                    [
                        "**Versioning & Time Travel**",
                        "`PUT/GET /{b}?versioning`, `GET /{b}?versions`, `GET /{b}/{k}?versionId=`, `x-amz-delete-marker: true`",
                        "Ransomware rollback, accidental overwrite recovery, S3 versioned backups",
                    ],
                    [
                        "**Lifecycle, CORS, Tags & Policy**",
                        "`?lifecycle`, `?cors`, `?tagging` (bucket & object), `?policy` (JSON), `?encryption` (`SSEAlgorithm=AES256`)",
                        "Automated 30-day retention reaping (background loop #4), web browser media playback",
                    ],
                    [
                        "**Server-Side Copy**",
                        "`PUT /{dst_b}/{dst_k}` with percent-encoded `x-amz-copy-source: /{src_b}/{src_k}` -> `<CopyObjectResult>`",
                        "`aws s3 mv`, `aws s3 cp`, `rclone moveto` without client round-trip",
                    ],
                    [
                        "**Conditional Caching**",
                        "`If-None-Match` -> `304 Not Modified`; `If-Match` mismatch -> `412 Precondition Failed`",
                        "Browsers, CDNs, optimistic-concurrency `rclone` / `restic` lock updates",
                    ],
                    [
                        "**Streaming Multipart**",
                        "`POST ?uploads` -> `PUT ?partNumber=N&uploadId=U` (returns `ETag`) -> `POST ?uploadId=U` / `DELETE ?uploadId=U`",
                        "`aws s3 cp` (>8 MiB auto-multipart), `rclone` parallel chunked uploads",
                    ],
                    [
                        "**O(1) Byte-Range Seek**",
                        "`Range: bytes=start-end` -> `206 Partial Content`, `Accept-Ranges: bytes`, `x-hive-stripes-decoded`",
                        "HTML5 `<video>` scrubbing, `restic` packfile index reads, resumable `curl -C -`",
                    ],
                    [
                        "**SigV4 Header & Presign**",
                        "`AWS4-HMAC-SHA256` header + `x-amz-content-sha256` body hash, or `?X-Amz-Algorithm=...` presigned URLs",
                        "`aws` CLI v2, `restic`, `rclone`, time-limited 5-minute share/download links",
                    ],
                ],
            ),
            h2("Part B: Why Pure Rust + GPUI (The Project Phoenix Pattern)"),
            p(
                "Building a fast, cryptographically sound storage daemon in Rust is only "
                "half the journey. Most modern cross-platform desktop apps wrap their "
                "native daemon in **Electron**—shipping a 300 MB copy of Chromium, V8, "
                "and Node.js just to draw a sidebar and a file list. For a background "
                "storage utility meant to live permanently in a user's macOS Dock or "
                "menu bar, the Electron tax is painful: 400–800 MB of idle resident RAM, "
                "hundreds of millisecond cold-start lag, battery-draining JavaScript GC "
                "pauses, and a brittle JSON-over-HTTP or IPC serialization boundary "
                "separating the UI from the actual Rust storage state."
            ),
            p(
                "S3-Hive rejects that split by adopting the architectural pattern "
                "popularized by Discord's *Project Phoenix* rewrite and Zed Industries' "
                "GPU-accelerated editor: **one unified Rust application core driving a "
                "native Metal GPU UI directly in process**. `crates/s3-fly-desktop` "
                "depends directly on `gpui = { version = \"0.2.2\", features = [\"runtime_shaders\"] }` "
                "alongside the exact same workspace crates (`s3-fly-swarm`, `s3-fly-server`, "
                "`s3-fly-core`) that power headless Linux containers. There is zero "
                "JavaScript runtime, zero Chromium process tree, and zero IPC marshaling "
                "between the UI and `HiveOrganism`: reading a live cluster snapshot is "
                "an in-memory `Arc` method call measured in microseconds."
            ),
            p(
                "On macOS, `main()` in `crates/s3-fly-desktop/src/main.rs` opens a native "
                "`1280 × 820` Cocoa window backed directly by Apple Metal with "
                "`appears_transparent: true` and custom `traffic_light_position: Some(point(px(16.0), px(22.0)))`, "
                "enabling seamless full-bleed Apple HIG titlebar chrome, native Finder "
                "drag-and-drop via GPUI's `.on_drop(|this, paths: &ExternalPaths, ...|)` "
                "handler, and global `Cmd+K` instant search across every bucket and "
                "unlocked privacy lane."
            ),
            h2("The Non-Blocking Tokio ↔ GPUI Async Bridge (state.rs)"),
            p(
                "Unifying a multi-threaded Tokio storage organism with a 60 FPS GPU "
                "rendering loop introduces one classic engineering trap: **thread-pool "
                "impedance mismatch**. GPUI runs its UI state mutations, layout passes, "
                "and Metal command encoding on the main application thread (backed by "
                "macOS's Grand Central Dispatch / `AppKit` run loop), whereas "
                "`HiveOrganism`, `axum 0.8`, `iroh 1.6`, and `reqwest` require a Tokio "
                "multi-threaded reactor."
            ),
            warning(
                "Never Call rt.block_on() Inside a GPUI Click Handler",
                "If a desktop button handler calls `self.core.rt.block_on(hive.put_object(...))` "
                "directly while encrypting and Reed-Solomon encoding a 500 MiB video, "
                "the macOS main thread stalls for seconds. The Metal honeycomb stops "
                "spinning, window resize events queue up, macOS flashes the spinning "
                "beachball cursor, and the user assumes the application has crashed.",
            ),
            clever(
                "The Zero-Freeze Async Bridge: rt.spawn, oneshot, and Weak Entities",
                "`DesktopCore` (`crates/s3-fly-desktop/src/state.rs`) solves this cleanly "
                "using a three-piece bridge that guarantees the Metal render thread never "
                "blocks for even a single millisecond:\n\n"
                "1. **Dedicated Embedded Tokio Runtime**: `DesktopCore::boot()` builds a "
                "4-worker Tokio runtime (`worker_threads(4)`), binds the live S3 REST + "
                "Web UI HTTP server on `0.0.0.0:9000` (falling back to ephemeral port "
                "`0.0.0.0:0` if port 9000 is busy), spawns `axum::serve` and all 7 "
                "biological background loops + `iroh 1.6` P2P on Tokio.\n\n"
                "2. **Fire-and-Observe Transfer Channel**: Every heavy action "
                "(`spawn_upload_local_paths`, `spawn_download_object`, `spawn_heal_swarm`, "
                "`spawn_youth_migration`, `spawn_preview_object`, `spawn_join_group_passphrase`) "
                "creates a `tokio::sync::oneshot::channel()`, spawns the work onto "
                "`self.rt`, and publishes live progress snapshots (`title`, `detail`, "
                "`fraction`) into a shared `Arc<RwLock<Option<TransferProgress>>>` "
                "using `parking_lot::RwLock`. File reads/writes inside those tasks are "
                "further offloaded via `tokio::task::spawn_blocking`.\n\n"
                "3. **Weak Entity Re-Entry**: Back on GPUI, the UI listener awaits the "
                "`oneshot::Receiver` inside `cx.spawn(...)` holding only a **weak handle** "
                "(`let entity = cx.entity().downgrade()`). When Tokio finishes, "
                "`entity.update(cx, |this, cx| { ... this.refresh(); cx.notify(); })` "
                "safely updates the view on the UI thread—and cleanly no-ops if the "
                "window was already closed!",
            ),
            code(
                "rust",
                "Listing 14-2: The Tokio ↔ GPUI async bridge and 60 FPS Metal frame driver (state.rs & main.rs)",
                """
// crates/s3-fly-desktop/src/state.rs
pub struct DesktopCore {
    pub rt: Arc<Runtime>,
    pub hive: Arc<HiveOrganism>,
    pub web_auth: Arc<WebUiAuth>,
    pub endpoint_url: String,
    pub transfer: Arc<RwLock<Option<TransferProgress>>>,
    // ... sequence counters
}

pub fn spawn_youth_migration(&self) -> oneshot::Receiver<Result<String, String>> {
    let (tx, rx) = oneshot::channel();
    let hive = Arc::clone(&self.hive);
    let transfer = Arc::clone(&self.transfer);
    self.rt.spawn(async move {
        *transfer.write() = Some(TransferProgress {
            title: "Autonomous Youth Migration...".into(),
            detail: "Moving RS shards off aging hosts (>=4yr)...".into(),
            fraction: 0.5,
        });
        let res = hive.migrate_from_aging_devices().await
            .map(|rep| format!("Migrated {} shard(s)", rep.shards_migrated))
            .map_err(|e| e.to_string());
        *transfer.write() = None;
        let _ = tx.send(res);
    });
    rx
}

// crates/s3-fly-desktop/src/main.rs
pub fn action_youth_migration(&mut self, cx: &mut Context<Self>) {
    let rx = self.core.spawn_youth_migration();
    self.set_toast("Migrating shards off aging hardware...", false);
    cx.notify();
    let entity = cx.entity().downgrade();
    cx.spawn(async move |_, cx| {
        if let Ok(res) = rx.await {
            let _ = entity.update(cx, |this, cx| {
                match res {
                    Ok(msg) => this.set_toast(msg, false),
                    Err(e) => this.set_toast(e, true),
                }
                this.refresh();
                cx.notify();
            });
        }
    }).detach();
}

// Continuous 60 FPS vsync animation loop inside `impl Render for S3FlyDesktopApp`
fn render(
    &mut self,
    window: &mut Window,
    cx: &mut Context<Self>,
) -> impl IntoElement {
    window.request_animation_frame();
    cx.on_next_frame(window, |_, _, cx| {
        cx.notify();
    });
    // ... build Apple HIG layout + 3D Metal Hive canvas
}
                """,
            ),
            p(
                "Notice a second background cadence in `S3FlyDesktopApp::new`: a "
                "lightweight GPUI timer wakes every **2 seconds** "
                "(`cx.background_executor().timer(Duration::from_secs(2)).await`) via "
                "a downgraded weak entity handle to pull fresh cluster telemetry, SWIM "
                "node states, and recent organism events via `this.refresh()`. Meanwhile, "
                "`window.request_animation_frame()` plus `cx.on_next_frame` drives the "
                "isometric Metal honeycomb and orbiting bees smoothly at display refresh "
                "rate without recomputing `redb` catalog queries on every 16.6 ms frame."
            ),
            h2("Painting 60 FPS Isometric 3D Honeycombs & Bees on Apple Metal (hive_canvas.rs)"),
            p(
                "Distributed cluster telemetry is notoriously dry when trapped inside "
                "scrolling JSON tables. Yet embedding a full game engine like Bevy or a "
                "WebGL canvas just to visualize ten storage nodes would bloat compile "
                "times and binary size dramatically. Instead, `crates/s3-fly-desktop/src/hive_canvas.rs` "
                "renders an interactive, Apple-Arcade-inspired **3D Isometric Aurora "
                "Stage** directly through GPUI's GPU-tessellated `canvas(...)` element "
                "and `PathBuilder` vector primitives—compiled into pure Apple Metal draw "
                "calls in 859 lines of dependency-free Rust."
            ),
            h3("1. Axial Isometric Projection & The 37-Slot Honeycomb Spiral"),
            p(
                "Nodes in the swarm are converted into lightweight `HiveCellSnapshot` "
                "structs—placing the local Queen node first at axial coordinate `(0, 0)` "
                "and spiraling peers outward through `HEX_SPIRAL: [(i32, i32); 37]` "
                "(three full concentric hexagonal rings supporting up to 37 visible cells, "
                "or a 15-slot horizontal `WIDE` ribbon when rendered in `compact` header "
                "mode). Each axial hex grid coordinate `(q, r)` projects onto the "
                "isometric tabletop plane using the vertical foreshortening constant "
                "`ISO_Y = 0.56`:"
            ),
            eq(
                "x = c<sub>x</sub> + s &middot; (&radic;3 &middot; q + (&radic;3 / 2) &middot; r)"
                "&nbsp;&nbsp;&nbsp;&nbsp;"
                "y<sub>floor</sub> = c<sub>y</sub> + s &middot; (1.5 &middot; r) &middot; 0.56",
                "Axial-to-isometric projection (`axial_iso_to_pixel`), where `s = hex_r * 1.18` "
                "is cell spacing and `ISO_Y = 0.56` creates a ~34-degree tabletop viewing angle.",
            ),
            h3("2. Feathered Aurora Sky & Vanishing-Point Floor Grid"),
            p(
                "Before a single honeycomb cell is drawn, `paint_3d_hive_stage` builds "
                "atmospheric depth in two passes. First, four slowly drifting 5-layer "
                "feathered `paint_soft_bloom` ellipses paint an atmospheric aurora sky "
                "above `horizon_y` (`0.34·h`): deep violet (`0x6d28d9`), magenta "
                "(`0xc026d3`), honey-amber (`0xf59e0b`), and a warm golden floor pool "
                "(`0xfbbf24`) directly beneath the hive whose alpha swells dynamically "
                "with `burst_intensity` whenever an upload or Macrophage heal fires. "
                "Second, 18 converging perspective rays fan outward from the horizon "
                "seam toward the viewport floor, intersected by 8 horizontal depth lines "
                "foreshortened with a power-law perspective curve:"
            ),
            eq(
                "y<sub>grid</sub>(j) = y<sub>horizon</sub> + H<sub>floor</sub> &middot; "
                "( j / N<sub>h</sub> )<sup>2.05</sup> &nbsp;&nbsp;&nbsp; for j = 1 &hellip; 8",
                "Non-linear perspective spacing (`p.powf(2.05)`) packs distant grid lines "
                "tightly near the horizon while expanding foreground tiles naturally toward the viewer.",
            ),
            h3("3. Painter's Algorithm Depth-Sorted 3D Hexagonal Prisms"),
            p(
                "Because GPUI's `PathBuilder` draws 2D GPU-antialiased paths without a "
                "hardware Z-buffer, true 3D occlusion is achieved using the classic "
                "**Painter's Algorithm**: every placed hexagonal column is sorted strictly "
                "back-to-front by its floor coordinate `y_floor` (`draw_order.sort_by(|&a, &b| placed[a].y_floor.total_cmp(&placed[b].y_floor))`). "
                "Each prism's vertical extrusion height `extrude_h` encodes live cluster "
                "state—Queen prisms tower tallest (`26 px` base), `Alive` peers rise in "
                "proportion to their stored `shard_count` plus a gentle sinusoidal breath "
                "(`(t * 2.2 + phase).sin()`), `Suspect` cells crouch (`10 px`), `Dead` "
                "cells collapse (`5 px`) with a rose fracture X, and `Quarantined` "
                "Byzantine peers glow beneath a levitating violet containment halo."
            ),
            p(
                "For each flat-front hexagon with vertices at `0°, 60°, 120°, 180°, 240°, "
                "300°`, exactly three vertical side walls face the camera: left (`3→2`), "
                "front-center (`2→1`), and right (`1→0`). Shading those three quads with "
                "decreasing directional luminance (e.g., for the Queen: bright honey-gold "
                "`0xd97706dd` left, warm amber `0x92400eee` front, deep espresso `0x451a03ff` "
                "right), adding crisp 1 px specular vertical bevels, capping with an "
                "inner glowing honey pool proportional to `shard_count`, and casting a "
                "translucent black floor polygon beneath yields unmistakably solid 3D "
                "geometry at a tiny GPU vertex cost."
            ),
            code(
                "rust",
                "Listing 14-3: Painter's Algorithm depth sorting and 3D extruded prism geometry (crates/s3-fly-desktop/src/hive_canvas.rs)",
                """
// Painter's algorithm: sort cells back-to-front by `y_floor` so closer
// 3D prisms cleanly overlap farther ones!
let mut draw_order: Vec<usize> = (0..placed.len()).collect();
draw_order.sort_by(|&a, &b| placed[a].y_floor.total_cmp(&placed[b].y_floor));

for idx in draw_order {
    let p = &placed[idx];
    let r_cell = if p.cell.is_queen { hex_r * 1.06 } else { hex_r * 0.90 };
    paint_3d_hex_prism(
        window, p.x, p.y_floor, r_cell, p.extrude_h,
        p.cell.state, p.cell.is_queen, p.breath, burst, p.cell.shard_count,
    );
}

// Inside paint_3d_hex_prism:
// 1. Cast shadow on 3D floor grid
paint_poly(window, &hex_pts(y_floor + 3.0, radius * 1.08), 0x00000066);

let bot = hex_pts(y_floor, radius);
let top = hex_pts(y_top, radius);

// 2. Paint 3 visible 3D front vertical prism side facets
paint_poly(window, &[top[3], top[2], bot[2], bot[3]], left_col);
paint_poly(window, &[top[2], top[1], bot[1], bot[2]], mid_col);
paint_poly(window, &[top[1], top[0], bot[0], bot[1]], right_col);

// Subtle vertical specular bevel highlights on front prism edges
paint_line(window, f32::from(top[2].x), f32::from(top[2].y),
           f32::from(bot[2].x), f32::from(bot[2].y), 1.0, 0xffffff28);
paint_line(window, f32::from(top[1].x), f32::from(top[1].y),
           f32::from(bot[1].x), f32::from(bot[1].y), 1.0, 0xffffff18);

// 3. Lit Top Hexagonal Cap + inner glowing honey pool + luminous rim
paint_poly(window, &top, top_base);
                """,
            ),
            h3("4. Volumetric 3D Orbiting Bees with Floor Shadows"),
            p(
                "Finally, `paint_3d_hive_stage` populates the airspace above the prisms "
                "with three biological bee species mapped directly to live organism "
                "telemetry: **Golden Forager Bees** (11 in full mode, 6 compact) flying "
                "curved quadratic Bézier trajectories (`eval_quad_bezier`) between `Alive` "
                "hosts with parabolic altitude lift `sin(u·π)·32` and glowing pollen "
                "trails; **Cyan Macrophage Healer Bees** diving into tight elliptical "
                "orbits around `Dead` or `Suspect` prisms; and **Violet Immune Guard "
                "Bees** patrolling `Quarantined` Byzantine nodes. Every bee's heading "
                "angle is derived from the finite-difference tangent of its 3D projected "
                "velocity (`atan2`) so it banks naturally into turns, its scale grows as "
                "it approaches the foreground (`0.78 + depth_factor * 0.42`), its double "
                "wings flutter at `(t * 28.0 + phase).sin()`, and—crucial for optical "
                "grounding—all bees are Painter-sorted by `y_floor` and cast altitude-"
                "faded dark ovals onto the floor grid directly below them so the eye "
                "instantly perceives their height in 3D space."
            ),
            h2("Human-Centered Design: Everyday, Standard & Pro in Apple HIG Daylight"),
            p(
                "Engineers love dashboards packed with Reed-Solomon polynomials, "
                "BLAKE3 Merkle digests, SWIM incarnation numbers, and UCB1 bandit "
                "exploitation scores. Parents, designers, and family members backing up "
                "baby photos do not. One of S3-Hive's hardest-won architectural lessons "
                "is that **cryptographic durability means nothing if everyday users are "
                "intimidated by the interface** and quietly drift back to unencrypted "
                "consumer clouds."
            ),
            analogy(
                "The Cockpit vs. the Dashboard",
                "A modern commercial airliner contains thousands of hydraulic pressures, "
                "bleed-air temperatures, and inertial navigation registers—all essential "
                "when an engineer diagnoses a fault. Yet when you rent a family SUV, "
                "nobody bolts an Airbus overhead panel above your windshield; you get "
                "a calm speedometer, a fuel gauge, and a warning light only if something "
                "needs attention.\n\n"
                "S3-Hive applies the exact same **progressive disclosure** principle via "
                "a single three-way segmented pill (`Everyday | Standard | Pro`) sitting "
                "in the top bar of both the native Metal app (`UserMode` in `main.rs`) "
                "and the Web UI. All three modes operate on the exact same live "
                "encrypted `HiveOrganism`—only the cognitive altitude changes.",
            ),
            p(
                "Both interfaces share a unified **Apple HIG Daylight** design language "
                "defined in `crates/s3-fly-desktop/src/theme.rs` and mirrored verbatim as "
                "CSS custom properties in `crates/s3-fly-server/src/web_ui.html`: "
                "alabaster canvas (`#f5f5f7`), translucent off-white sidebar rail "
                "(`#fbfbfd`), pure white `16px`-rounded cards (`#ffffff`) elevated by "
                "soft dual-layer diffuse shadows (`light_card_shadows()`), graphite "
                "primary typography (`#1d1d1f`), and Apple System Blue (`#0071e3`) "
                "accents. Raw S3 bucket slugs like `family-cloud` or `dna-backups` are "
                "converted automatically into friendly Title Case (`Family Cloud`, "
                "`Dna Backups`) via `humanize_space_name`, and technical storage scopes "
                "translate cleanly into plain human concepts in Everyday mode."
            ),
            table(
                "Table 14-2: Progressive Disclosure Across S3-Hive's Three Operating Modes",
                ["Dimension", "Everyday Mode (Default)", "Standard (`Simple`) Mode", "Pro Workbench (`Tech`) Mode"],
                [
                    [
                        "**Target Persona**",
                        "Family members, non-technical teammates, daily iCloud-style file access",
                        "Power consumers managing multi-Mac / iPhone family clouds",
                        "Distributed-systems engineers, SREs, backup & S3 power users",
                    ],
                    [
                        "**Navigation Tabs**",
                        "3 calm tabs: *Files*, *Sharing*, *Safety & Devices*",
                        "4 tabs: *Spaces*, *Groups*, *Live 3D Hive*, *Settings*",
                        "Full 7 tabs: *Buckets*, *Groups*, *Hive*, *Cortex*, *Immune*, *S3 API*, *Settings*",
                    ],
                    [
                        "**Privacy Lane Copy**",
                        "*Shared Drive*, *Private Lockbox*, *This Mac*",
                        "*Common*, *Private Vault*, *Local Only*",
                        "Raw `StorageVisibility` enums + scope headers (`X-S3Fly-Scope`)",
                    ],
                    [
                        "**Upload Feedback**",
                        "\"Saved 'photo.jpg' safely across your hive\"",
                        "\"Encrypting & distributing across your 10-cell hive\"",
                        "\"AES-256-GCM + RS(6,4) across 10 hosts • BLAKE3 9f3a...\"",
                    ],
                    [
                        "**Exposed Controls**",
                        "Drag-and-drop upload, preview, 5-min share link, guest pass, vault recovery",
                        "Live 3D Metal Honeycomb, Youth Migration, fresh Mac onboarding, LAN passcode",
                        "Bit-rot chaos injection, Macrophage heal, AI Cortex evolve, Ransomware sim, SigV4 curl snippets, bottom status bar",
                    ],
                ],
            ),
            h3("Zero-CDN Embedded Web PWA & Argon2id LAN Passcode (`web_ui.html`, `web_auth.rs`)"),
            p(
                "Not every device in a household runs macOS. An iPhone on kitchen Wi-Fi, "
                "an iPad, or a Windows laptop needs the exact same clean experience "
                "without installing an App Store binary. S3-Hive compiles its entire "
                "3,043-line HTML/CSS/Canvas Web UI directly into the Rust binary via "
                "`pub const INDEX_HTML: &str = include_str!(\"web_ui.html\");` "
                "(`crates/s3-fly-server/src/web_ui.rs`). Because it carries **zero "
                "external CDN links**—no Google Fonts, no unpkg scripts, no third-party "
                "analytics—`/ui` loads instantaneously even on a completely air-gapped "
                "cabin Wi-Fi router! Alongside `/ui`, `serve_pwa_manifest` serves a "
                "standards-compliant `/ui/manifest.json` (`\"display\": \"standalone\"`) "
                "with an inline SVG honeycomb icon so iOS Safari and Android Chrome "
                "install S3-Hive as a full-screen home-screen app. Users working late at "
                "night can flip any mode—Everyday, Standard, or Pro—between Apple HIG "
                "Daylight and **Apple Dark Studio** (`body.theme-dark`, `#0d0e12` canvas, "
                "`#16181f` elevated cards) with a single click."
            ),
            p(
                "Exposing `/ui` on `0.0.0.0:9000` makes iPhone access effortless, but "
                "shared apartment or office Wi-Fi networks require an optional lock on "
                "the door. `WebUiAuth` (`crates/s3-fly-server/src/web_auth.rs`) implements "
                "a thoughtfully asymmetric threat posture: when a passcode is configured, "
                "it hashes the secret with a random 128-bit salt through memory-hard "
                "**Argon2id** (`v19`, 16 MiB RAM, 2 iterations) and writes the hash "
                "(`v2:<salt>:<hash>`) to `<data_dir>/web_ui_passcode.hash` with private "
                "`0600` permissions. Requests originating from `localhost` / `127.0.0.1` / "
                "`[::1]` remain frictionless for the Mac's own user, while any remote "
                "Wi-Fi/LAN browser must authenticate via `POST /_fly/ui/auth/login` to "
                "receive an `HttpOnly; SameSite=Lax` session cookie (`s3fly_ui_session`) "
                "or `X-S3Fly-Token` header verified in constant time."
            ),
            code(
                "rust",
                "Listing 14-4: Localhost-friendly Argon2id LAN passcode authentication (crates/s3-fly-server/src/web_auth.rs)",
                """
pub fn verify_and_issue_token(&self, passcode: &str) -> Option<String> {
    let guard = self.passcode_hash.read();
    let expected = guard.as_deref()?;
    if !verify_passcode_hash(passcode, expected) {
        return None;
    }
    drop(guard);
    let token = format!("s3f-{}", Uuid::new_v4().simple());
    self.sessions.write().insert(token.clone());
    Some(token)
}

pub fn is_localhost_request(headers: &HeaderMap) -> bool {
    let host = headers.get("host").and_then(|v| v.to_str().ok())
        .unwrap_or("").to_ascii_lowercase();
    let host_only = host.split(':').next().unwrap_or("");
    matches!(host_only, "127.0.0.1" | "localhost" | "[::1]" | "::1" | "")
}

pub fn is_authorized(&self, headers: &HeaderMap) -> bool {
    if !self.is_enabled() {
        return true;
    }
    if Self::is_localhost_request(headers) {
        return true;
    }
    if let Some(tok) = extract_token(headers) {
        return self.sessions.read().contains(&tok);
    }
    false
}
                """,
            ),
            note(
                "Zero-Flicker HTML5 Canvas Scaling",
                "Notice in Test #14 of S3-Hive's E2E suite (`scripts/docker_e2e_test.py`) "
                "an explicit regression guard checking `\"c.dataset.h\" in html` and "
                "`\"getAttribute('height')\" not in html`. Early browser builds suffered "
                "from subtle 2D/3D canvas flicker on high-DPI Retina iPhones whenever a "
                "2-second telemetry poll re-read the DOM `height` attribute instead of "
                "caching logical CSS height in `dataset.h` before scaling by "
                "`window.devicePixelRatio`. Pinning logical dimensions in `dataset.h` "
                "keeps the Web UI's isometric honeycomb every bit as tear-free as the "
                "native Apple Metal canvas.",
            ),
        ],
    }


def appendix_a() -> dict:
    return {
        "part": 5,
        "part_title": "Appendices & Operational Reference",
        "part_subtitle": (
            "Complete API contracts, Docker chaos testing playbooks, security "
            "threat modeling, and bio-distributed glossary."
        ),
        "number": "A",
        "title": "Complete S3 REST, /_fly/* Control & /_peer/* Wire API Reference",
        "epigraph": (
            "Good architectures are explained in chapters; great operations depend "
            "on an accurate wire contract you can grep at 2:00 AM.",
            "S3-Hive Operational Reference",
        ),
        "summary": (
            "This appendix documents every HTTP endpoint, custom header, peer RPC "
            "contract, CLI flag, and `S3_HIVE_*` environment variable exposed by "
            "`s3-fly-server` (`crates/s3-fly-server/src/router.rs` and `main.rs`) "
            "and `s3-fly-swarm` (`p2p.rs`)."
        ),
        "blocks": [
            h2("AWS S3 REST XML API Endpoints"),
            p(
                "All S3 endpoints use path-style addressing (`http://<host>:<port>/<bucket>/<key>`), "
                "enforce a 2 GiB request body limit, support CORS, pass through the "
                "Immune token-bucket rate limiter, and verify AWS SigV4 (`AWS4-HMAC-SHA256`) "
                "headers or presigned URL query parameters."
            ),
            table(
                "Table A-1: AWS S3-Compatible Service, Bucket, Object & Multipart Endpoints",
                ["Method & Path", "Query / Header Trigger", "Status & Response Contract"],
                [
                    [
                        "`GET /`",
                        "No query + `Accept: text/html` vs. S3 client",
                        "`307` redirect to `/ui` for browsers; `200` `<ListAllMyBucketsResult>` XML for S3 clients",
                    ],
                    [
                        "`PUT /{bucket}`",
                        "Standard bucket creation",
                        "`200 OK` with `location: /{bucket}` (creates Common bucket)",
                    ],
                    [
                        "`DELETE /{bucket}`",
                        "Bucket must be empty",
                        "`204 No Content` (or `409 BucketNotEmpty`)",
                    ],
                    [
                        "`HEAD /{bucket}`",
                        "Bucket existence & metadata probe",
                        "`200 OK` with `x-amz-bucket-region` and `x-fly-erasure-profile`",
                    ],
                    [
                        "`GET /{bucket}`",
                        "`prefix`, `delimiter`, `max-keys` (default 1000), `continuation-token` / `marker`",
                        "`200` `<ListBucketResult>` XML (`ListObjectsV2`) with `<Contents>` & `<CommonPrefixes>`",
                    ],
                    [
                        "`GET / PUT /{bucket}?versioning`",
                        "`<VersioningConfiguration><Status>Enabled|Suspended</Status></VersioningConfiguration>`",
                        "`200` `<VersioningConfiguration>` XML / `200 OK`",
                    ],
                    [
                        "`GET / PUT / DELETE /{bucket}?encryption`",
                        "`<SSEAlgorithm>AES256</SSEAlgorithm>`",
                        "`200` `<ServerSideEncryptionConfiguration>` / `200 OK` / `204`",
                    ],
                    [
                        "`GET / PUT / DELETE /{bucket}?lifecycle`",
                        "`<LifecycleConfiguration>` (`ID`, `Prefix`, `Status`, `Days`, `NoncurrentDays`)",
                        "`200` XML / `200 OK` / `204 No Content`",
                    ],
                    [
                        "`GET / PUT / DELETE /{bucket}?tagging`",
                        "`<Tagging><TagSet><Tag><Key>...</Key><Value>...</Value></Tag></TagSet></Tagging>`",
                        "`200` XML / `204 No Content`",
                    ],
                    [
                        "`GET / PUT / DELETE /{bucket}?policy`",
                        "Raw JSON bucket policy document",
                        "`200 application/json` / `204 No Content`",
                    ],
                    [
                        "`GET / PUT / DELETE /{bucket}?cors`",
                        "`<CORSConfiguration>` (`AllowedOrigin`, `AllowedMethod`, `AllowedHeader`, `ExposeHeader`, `MaxAgeSeconds`)",
                        "`200` XML / `200 OK` / `204 No Content`",
                    ],
                    [
                        "`GET /{bucket}?versions`",
                        "Optional `prefix`",
                        "`200` `<ListVersionsResult>` XML (`<Version>` and `<DeleteMarker>` entries)",
                    ],
                    [
                        "`GET /{bucket}?uploads`",
                        "List active multipart uploads",
                        "`200` `<ListMultipartUploadsResult>` XML",
                    ],
                    [
                        "`POST /{bucket}?delete`",
                        "Batch delete XML containing `<Key>` elements",
                        "`200` `<DeleteResult>` XML listing deleted keys",
                    ],
                    [
                        "`PUT /{bucket}/{*key}`",
                        "Optional `x-amz-copy-source`, `x-amz-meta-*`, `x-s3fly-scope` / `?scope=`",
                        "`200` `<CopyObjectResult>` (on copy) or `200 OK` with `etag`, `x-amz-version-id`, `x-fly-*`, `x-amz-server-side-encryption`",
                    ],
                    [
                        "`GET /{bucket}/{*key}`",
                        "`Range: bytes=s-e`, `If-None-Match`, `If-Match`, `?versionId=`, `?download`, `?response-content-disposition=`",
                        "`206 Partial Content` (+ `x-hive-stripes-decoded`), `304`, `412`, or `200 OK` with object bytes & headers",
                    ],
                    [
                        "`HEAD /{bucket}/{*key}`",
                        "Optional `?versionId=`, `?download`",
                        "`200 OK` with `content-length`, `etag`, `accept-ranges: bytes`, `x-fly-*`, `x-amz-meta-*`",
                    ],
                    [
                        "`DELETE /{bucket}/{*key}`",
                        "Optional `?versionId=` (blocked `403` for Pollinator guests)",
                        "`204 No Content` with `x-amz-delete-marker` & `x-amz-version-id` when versioned",
                    ],
                    [
                        "`GET / PUT / DELETE /{bucket}/{*key}?tagging`",
                        "Object-level `<Tagging>` XML + optional `?versionId=`",
                        "`200` XML / `200 OK` / `204 No Content`",
                    ],
                    [
                        "`POST /{bucket}/{*key}?uploads`",
                        "Initiate streaming multipart upload (`content-type`, `x-amz-meta-*`)",
                        "`200` `<InitiateMultipartUploadResult>` with `<UploadId>`",
                    ],
                    [
                        "`PUT / POST / DELETE / GET /{bucket}/{*key}?uploadId=U`",
                        "`PUT` requires `?partNumber=N`; `POST` body is `<CompleteMultipartUpload>`",
                        "`PUT`: `200` + `etag`; `POST`: `200` `<CompleteMultipartUploadResult>`; `DELETE`: `204`; `GET`: `<ListPartsResult>`",
                    ],
                ],
            ),
            h2("Custom `x-fly-*`, `x-hive-*`, `x-s3fly-*` & AWS Headers"),
            table(
                "Table A-2: HTTP Request & Response Headers Recognized or Emitted by `s3-fly-server`",
                ["Header Name", "Dir", "Purpose & Value Format"],
                [
                    [
                        "`x-fly-erasure-profile`",
                        "Resp",
                        "Active Reed-Solomon coding label on bucket HEAD or object PUT/GET/HEAD (e.g., `RS(3,2)`, `RS(6,4)`).",
                    ],
                    [
                        "`x-fly-blake3-root`",
                        "Resp",
                        "Hex-encoded 256-bit BLAKE3 Merkle root across all encrypted shards of the object.",
                    ],
                    [
                        "`x-fly-storage-scope`",
                        "Resp",
                        "Effective privacy lane persisted on `PUT` (`common`, `private_vault`, or `local_only`).",
                    ],
                    [
                        "`x-fly-client`",
                        "Req",
                        "Optional client identifier fallback (after `x-forwarded-for`) for Immune rate limiting and ransomware attribution.",
                    ],
                    [
                        "`x-hive-stripes-decoded`",
                        "Resp",
                        "Exact number of 4 MiB stripes decoded to satisfy an HTTP `206` byte-range seek (proves O(1) seek efficiency).",
                    ],
                    [
                        "`x-hive-auth`",
                        "Req",
                        "Mutual cluster peer authentication MAC on `/_peer/*` RPCs (`PEER_AUTH_HEADER`), verified with a 120-second replay window.",
                    ],
                    [
                        "`x-s3fly-scope`",
                        "Req",
                        "Per-object privacy lane override on S3 `PUT` (`common`, `private_vault`, `local_only`; also accepted via `?scope=`).",
                    ],
                    [
                        "`x-s3fly-pass`",
                        "Req",
                        "Pollinator Guest Pass token (`pol-...`; also accepted via `?pass=`) scoping a visitor strictly to permitted `Common` files with zero delete rights.",
                    ],
                    [
                        "`x-s3fly-token`",
                        "Req",
                        "Session token (`s3f-...`) issued by `POST /_fly/ui/auth/login` when LAN Web UI Argon2id passcode is enabled (alternatively sent via `s3fly_ui_session` cookie).",
                    ],
                    [
                        "`x-group-id`, `x-device-id`, `x-group-proof`",
                        "Req",
                        "BitTorrent Swarm Group proof-of-membership triplet authorizing `GET /_peer/torrent/piece/{hash}` when `X-Hive-Auth` is absent.",
                    ],
                    [
                        "`x-amz-*`",
                        "Both",
                        "Standard AWS headers: `x-amz-date`, `x-amz-content-sha256`, `x-amz-copy-source`, `x-amz-meta-*`, `x-amz-version-id`, `x-amz-delete-marker`, `x-amz-server-side-encryption: AES256`, `x-amz-storage-class`, `x-amz-bucket-region`, `x-amz-request-id`.",
                    ],
                ],
            ),
            h2("Organism Control, Telemetry, Witness, Sync, Group & Pollinator API (/_fly/*)"),
            p(
                "All mutating `/_fly/*` endpoints enforce `web_auth.is_authorized` when a "
                "LAN passcode is active (returning `401 Unauthorized` to external LAN "
                "clients until logged in). Endpoints marked *Viewer-Scoped* accept a "
                "Pollinator Guest Pass via `X-S3Fly-Pass` or `?pass=pol-...` and restrict "
                "visibility accordingly."
            ),
            table(
                "Table A-3: Complete `/_fly/*` JSON Control & Web UI Endpoint Reference",
                ["Subsystem", "Method & Route", "Payload / Query & Behavior"],
                [
                    [
                        "**Web UI & Auth**",
                        "`GET /ui`, `GET /ui/manifest.json`",
                        "Serves zero-CDN embedded Aero Hive 3D Web UI HTML and standalone Mobile PWA manifest.",
                    ],
                    [
                        "**Web UI & Auth**",
                        "`GET /_fly/ui/auth/status`",
                        "Returns `{ passcode_enabled, authenticated, is_localhost }`.",
                    ],
                    [
                        "**Web UI & Auth**",
                        "`POST /_fly/ui/auth/login`",
                        "`{ passcode }` -> verifies Argon2id hash in constant time, sets `HttpOnly` cookie + returns `{ ok, token }`.",
                    ],
                    [
                        "**Web UI & Auth**",
                        "`POST /_fly/ui/auth/passcode`",
                        "`{ passcode: string | null }` -> sets new Argon2id LAN passcode or clears passcode when `null`.",
                    ],
                    [
                        "**Identity & Guests**",
                        "`GET /_fly/viewer`, `POST /_fly/viewer/name`",
                        "*Viewer-Scoped*. Inspects current Owner/Pollinator `ViewerContext`, or renames local Bee display name (`{ display_name }`).",
                    ],
                    [
                        "**Identity & Guests**",
                        "`GET / POST /_fly/pollinators`",
                        "Lists active/revoked passes or issues a new pass (`{ guest_name, allowed_buckets?, can_upload_common?, expires_hours? }`). Owner only (`403` for guests).",
                    ],
                    [
                        "**Identity & Guests**",
                        "`POST /_fly/pollinators/{id}/revoke`",
                        "Immediately revokes Pollinator Guest Pass `{id}` (`403` on all subsequent requests).",
                    ],
                    [
                        "**Browser & Vault**",
                        "`GET /_fly/search?q=`",
                        "*Viewer-Scoped*. Instant search across visible buckets, folders, and objects.",
                    ],
                    [
                        "**Browser & Vault**",
                        "`GET / POST /_fly/buckets`",
                        "*Viewer-Scoped* `GET` lists `BucketSummary` lane counts; `POST` creates slugified space (`{ name, visibility?, group_id? }`).",
                    ],
                    [
                        "**Browser & Vault**",
                        "`POST /_fly/buckets/{b}/visibility`, `.../settings`",
                        "Updates space default visibility (`common|private_vault|local_only`) or toggles `{ versioning?, encryption? }`.",
                    ],
                    [
                        "**Browser & Vault**",
                        "`GET /_fly/browse/{b}?prefix=&scope=`",
                        "*Viewer-Scoped*. Folder-folded directory listing with lane counts and `peer_vault_shards_hosted`.",
                    ],
                    [
                        "**Browser & Vault**",
                        "`POST /_fly/folders/{b}`",
                        "`{ path, scope? }` -> creates scoped virtual folder placeholder.",
                    ],
                    [
                        "**Browser & Vault**",
                        "`GET /_fly/preview/{b}/{*key}`",
                        "*Viewer-Scoped*. Reconstructs & decrypts preview metadata / text snippet for UI inspector.",
                    ],
                    [
                        "**Browser & Vault**",
                        "`GET /_fly/presign?bucket=&key=&method=&expires=`",
                        "Generates SigV4 inline `url` and attachment `download_url` (clamped `10..=604800` seconds, default `300`).",
                    ],
                    [
                        "**Browser & Vault**",
                        "`GET /_fly/vault`, `POST /_fly/vault/recover`",
                        "Inspects Personal Vault metadata / 16-word phrase, or restores vault key from `{ phrase }` (`128-bit` Argon2id).",
                    ],
                    [
                        "**Browser & Vault**",
                        "`GET /_fly/p2p`",
                        "Returns `iroh` NodeId, active relay/NAT status, local Web UI URL, and LAN IP Web UI URL.",
                    ],
                    [
                        "**Cluster & Devices**",
                        "`GET /_fly/status`, `GET /_fly/nodes`",
                        "Returns `OrganismStatus` (alive/total nodes, honest correlated durability report, heal totals) and full `NodeInfo` list.",
                    ],
                    [
                        "**Cluster & Devices**",
                        "`POST /_fly/nodes/join`, `POST /_fly/nodes/add-device`",
                        "Joins a remote/virtual peer (`{ id, addr?, zone?, virtual_host? }`) or registers a typed hardware node (`{ name?, device_class?, model_name?, age_years?, zone? }`).",
                    ],
                    [
                        "**Cluster & Devices**",
                        "`POST /_fly/nodes/migrate-youth`",
                        "Triggers Autonomous Youth Migration off aging (`>=4yr`, SMART `>=75%`, disk `>=90%`) hosts onto fresh targets.",
                    ],
                    [
                        "**Cluster & Devices**",
                        "`POST /_fly/nodes/quota`, `POST /_fly/nodes/telemetry`",
                        "Sets local hard disk cap (`{ quota_bytes }`, `0` = unlimited) or triggers live OS disk/uptime probe.",
                    ],
                    [
                        "**Cluster & Devices**",
                        "`POST /_fly/nodes/{id}/smart-wear`, `.../kill`, `.../revive`",
                        "Reports NVMe SMART wear (`{ wear_percent: 0..100 }`), simulates node failure, or revives a Dead/Quarantined node.",
                    ],
                    [
                        "**Cloud Witnesses**",
                        "`GET / POST /_fly/witnesses`, `POST /_fly/witnesses/{id}/remove`",
                        "Lists configured witnesses (with `secret_key` redacted), attaches an encrypted S3 witness (`S3WitnessConfig`, sealed in `witnesses.json`), or detaches one.",
                    ],
                    [
                        "**Folder Sync**",
                        "`GET / POST /_fly/sync-folders`",
                        "Lists all `FolderSyncRule` entries or registers a new bidirectional local folder (`{ local_path, bucket, prefix?, scope? }`).",
                    ],
                    [
                        "**Folder Sync**",
                        "`POST /_fly/sync-folders/{id}/run|toggle|remove`",
                        "Executes an immediate 3-way sync pass (returning `FolderSyncReport`), pauses/resumes (`{ enabled }`), or deletes a rule.",
                    ],
                    [
                        "**Healing, GC & AI**",
                        "`POST /_fly/heal`, `POST /_fly/gc?min_age=0`",
                        "Runs Macrophage parity repair + gossip tick, or safe orphan shard garbage collection (default `min_age=0` manual, `120s` background).",
                    ],
                    [
                        "**Healing, GC & AI**",
                        "`POST /_fly/stripe-size`, `POST /_fly/gossip`, `POST /_fly/cache/clear`",
                        "Updates streaming stripe size (`{ stripe_size_bytes }`), forces an immediate SWIM gossip round, or flushes L1 hot cache.",
                    ],
                    [
                        "**Healing, GC & AI**",
                        "`GET /_fly/cortex`, `POST /_fly/cortex/evolve`",
                        "Inspects `OrganismGenome` & UCB1 bandit arm stats, or runs one evolutionary optimization generation.",
                    ],
                    [
                        "**Healing, GC & AI**",
                        "`GET /_fly/immune`, `GET /_fly/events`, `POST /_fly/chaos/corrupt`",
                        "Inspects `ImmuneStatus` & recent organism events, or flips a byte inside a real local shard on disk for chaos testing.",
                    ],
                    [
                        "**Swarm Groups**",
                        "`GET / POST /_fly/groups`",
                        "Lists `GroupOverview` objects or creates a BitTorrent Swarm Group (`{ name, passphrase?, bucket? }`).",
                    ],
                    [
                        "**Swarm Groups**",
                        "`POST /_fly/groups/join`, `POST /_fly/groups/join-passphrase`",
                        "Joins via `s3fly://join?...` magnet URI (`{ magnet_uri }`) or Argon2id passphrase (`{ name, passphrase, peer_hint? }`).",
                    ],
                    [
                        "**Swarm Groups**",
                        "`GET /_fly/groups/{id}/torrent`, `POST .../sync|devices|revoke`",
                        "Inspects `MetadataTorrent`, forces PEX/piece sync, registers local device (`{ device_name }`), or revokes a compromised device (`{ device_id }`) rotating `key_epoch`.",
                    ],
                ],
            ),
            h2("Authenticated Peer-to-Peer Swarm Mesh RPC (/_peer/* & iroh QUIC v2)"),
            p(
                "Every inter-node RPC runs identically over LAN HTTP (`/_peer/*`) or "
                "NAT-traversing `iroh 1.6` QUIC (`ALPN = \"s3-hive/p2p/2\"`, 4-byte wire "
                "magic `SH\\x02\\x00`, 4-byte big-endian length prefix, `postcard` binary "
                "body up to `64 MiB`). HTTP requests missing a valid `X-Hive-Auth` MAC "
                "(computed over `method`, `path`, `blake3(body)`, and timestamp within "
                "±120 seconds) are immediately rejected with `401 Unauthorized`."
            ),
            table(
                "Table A-4: Peer-to-Peer Mesh HTTP & `iroh` QUIC v2 Wire RPC Contracts",
                ["HTTP Endpoint", "QUIC v2 `P2pRequest`", "Authentication", "Behavior"],
                [
                    [
                        "`GET /_peer/ping`",
                        "`Ping { auth_tag }`",
                        "`X-Hive-Auth` MAC",
                        "SWIM liveness heartbeat; returns `200` with remote `local_node_id` (or `P2pResponse::Pong`).",
                    ],
                    [
                        "`PUT /_peer/shard/{hash}?heal=0|1`",
                        "`PutShard { hash, heal, auth_tag, bytes }`",
                        "`X-Hive-Auth` MAC",
                        "Writes an encrypted Reed-Solomon shard into remote `DiskShardStore`; `heal=1` invokes `overwrite_healed_shard` to repair bit-rot.",
                    ],
                    [
                        "`GET /_peer/shard/{hash}`",
                        "`GetShard { hash, auth_tag }`",
                        "`X-Hive-Auth` MAC",
                        "Returns raw on-disk shard bytes (`200` or `404`) so caller verifies BLAKE3 integrity and detects Byzantine tampering.",
                    ],
                    [
                        "`POST /_peer/gossip`",
                        "`Gossip { auth_tag, msg_json }`",
                        "`X-Hive-Auth` MAC",
                        "Merges incoming delta `GossipMessage` (SWIM memberships, HLC catalog deltas, bucket digests) and returns reciprocal delta reply.",
                    ],
                    [
                        "`POST /_peer/torrent/handshake`",
                        "`Handshake(TorrentHandshakeReq)`",
                        "Group `join_proof`",
                        "Authenticates a joining Swarm Group device and exchanges `MetadataTorrent` manifest + peer endpoints.",
                    ],
                    [
                        "`POST /_peer/torrent/sync`",
                        "`Sync(TorrentSyncMsg)`",
                        "Group `join_proof`",
                        "Exchanges BitTorrent PEX peer lists, piece bitfields, and key-epoch updates.",
                    ],
                    [
                        "`GET /_peer/torrent/piece/{hash}`",
                        "`GetPiece` / `PutPiece`",
                        "`X-Hive-Auth` OR `x-group-id` + `x-device-id` + `x-group-proof`",
                        "Fetches (or pushes over QUIC) an encrypted group content piece across NAT or LAN (`401` if unauthenticated).",
                    ],
                ],
            ),
            h2("s3-fly-node CLI Flags & S3_HIVE_* Environment Variables"),
            p(
                "Every CLI option in `crates/s3-fly-server/src/main.rs` falls back to its "
                "corresponding `S3_HIVE_*` environment variable, making Docker Compose, "
                "systemd, and Kubernetes manifests clean and declarative. CLI flags "
                "always take precedence over environment variables."
            ),
            table(
                "Table A-5: Complete `s3-fly-node` Command-Line Flag & Environment Variable Reference",
                ["CLI Flag", "Environment Variable", "Default", "Operational Meaning"],
                [
                    ["`--node-id`", "`S3_HIVE_NODE_ID`", "`bee-queen-01`", "Unique Bee host identifier in the swarm."],
                    ["`--bind`", "`S3_HIVE_BIND`", "`0.0.0.0:9000`", "TCP bind address for S3 API, `/_fly/*`, `/_peer/*`, and `/ui`."],
                    ["`--advertise-addr`", "`S3_HIVE_ADVERTISE_ADDR`", "`http://<bind>`", "Reachable peer URL advertised during SWIM gossip (e.g., `http://hive-node-1:9000`)."],
                    ["`--zone`", "`S3_HIVE_ZONE`", "`az-alpha`", "Availability zone / physical failure domain label used by HRW placement & durability math."],
                    ["`--data-dir`", "`S3_HIVE_DATA_DIR`", "`./.s3-fly-data`", "Local directory storing `catalog.redb`, disk shards, sealed keystores, and `folder_sync.json`."],
                    ["`--virtual-peers`", "`S3_HIVE_VIRTUAL_PEERS`", "`9`", "Local simulated hosts spawned on disk (`0` for real multi-host / Docker clusters)."],
                    ["`--join`", "`S3_HIVE_JOIN`", "None", "Single seed peer URL to bootstrap into an existing hive."],
                    ["`--peers`", "`S3_HIVE_PEERS`", "None", "Comma-separated static peer mesh (`id=http://host:port=zone` or `http://host:port`)."],
                    ["`--join-group`", "`S3_HIVE_JOIN_GROUP`", "None", "BitTorrent Swarm Group magnet URI (`s3fly://join?...`) joined automatically on boot."],
                    ["`--device-class`", "`S3_HIVE_DEVICE_CLASS`", "Auto / `linux_server_nas`", "Hardware tier: `mac_desktop`, `mac_laptop`, `linux_server_nas`, `cloud_witness`, `phone`, `windows_desktop`, `edge_virtual`."],
                    ["`--device-model`", "`S3_HIVE_DEVICE_MODEL`", "Class label", "Human-readable hardware model label (e.g., `Mac Studio M4`)."],
                    ["`--device-age`", "`S3_HIVE_DEVICE_AGE`", "`0.5`", "Estimated hardware age in years (`>=4.0` triggers Youth Migration)."],
                    ["`--erasure-data`", "`S3_HIVE_ERASURE_DATA`", "Auto (`6`)", "Override Reed-Solomon data shard count `k` (must be `>=1`)."],
                    ["`--erasure-parity`", "`S3_HIVE_ERASURE_PARITY`", "Auto (`4`)", "Override Reed-Solomon parity shard count `m` (must be `>=1`)."],
                    ["`--disable-iroh`", "`S3_HIVE_DISABLE_IROH`", "`false`", "Disables external `iroh 1.6` N0 DERP relay startup (useful in offline Docker bridges)."],
                    ["`--storage-quota-mb`", "`S3_HIVE_QUOTA_MB`", "`0` (unlimited)", "Hard local disk storage cap in MiB enforced by `DiskShardStore`."],
                    ["`--stripe-size-kb`", "`S3_HIVE_STRIPE_SIZE_KB`", "`4096` (4 MiB)", "Independent streaming Reed-Solomon stripe size in KiB."],
                    ["`--repair-budget-mbps`", "`S3_HIVE_REPAIR_BUDGET_MBPS`", "`16`", "LEDBAT background Macrophage & Youth Migration bandwidth cap in MiB/s."],
                    ["`--cluster-secret`", "`S3_HIVE_CLUSTER_SECRET`", "`s3-fly-organism-secret`", "Shared cluster secret deriving AES-256-GCM SSE-S3 keys and `X-Hive-Auth` peer MACs. **Always change in production!**"],
                    ["`--access-key`", "`S3_HIVE_ACCESS_KEY`", "`s3flyadmin`", "AWS SigV4 Access Key ID."],
                    ["`--secret-key`", "`S3_HIVE_SECRET_KEY`", "`s3flysecretkey`", "AWS SigV4 Secret Access Key. **Always rotate in production!**"],
                    ["`--require-s3-auth`", "`S3_HIVE_REQUIRE_S3_AUTH`", "`false`", "Enforces mandatory AWS SigV4 header or presigned URL on all S3 requests (`403` otherwise)."],
                    ["`--sync-folder`", "`S3_HIVE_SYNC_FOLDER`", "Empty (repeatable)", "Auto-register bidirectional folder sync (`local_path:bucket[:scope[:prefix]]`; comma-separated in env)."],
                    ["`--s3-witness`", "`S3_HIVE_S3_WITNESS`", "Empty (repeatable)", "Auto-attach encrypted S3 Cloud Witness (`id|endpoint|bucket|ak|sk[|region][|zone][|prefix]`)."],
                ],
            ),
        ],
    }


def appendix_b() -> dict:
    return {
        "part": 5,
        "part_title": "Appendices & Operational Reference",
        "part_subtitle": (
            "Complete API contracts, Docker chaos testing playbooks, security "
            "threat modeling, and bio-distributed glossary."
        ),
        "number": "B",
        "title": "Running & Chaos-Testing the Live 5-Node Docker Cluster",
        "epigraph": (
            "Durability that has never survived `docker kill` and a flipped byte on "
            "a live filesystem is merely a hypothesis.",
            "S3-Hive Verification Playbook",
        ),
        "summary": (
            "Unit tests prove individual algorithms; multi-container chaos tests "
            "prove the living distributed system. This appendix walks through "
            "S3-Hive's heterogeneous 5-container Docker Compose lab (`docker-compose.yml`), "
            "every check in the 22-test live verification suite (`scripts/docker_e2e_test.py`), "
            "manual chaos drills, and drop-in recipes for `aws s3`, `restic`, and `rclone`."
        ),
        "blocks": [
            h2("Topology of the 5-Container Heterogeneous Cluster (docker-compose.yml)"),
            p(
                "Whereas local developer runs often use `--virtual-peers 9` on a single "
                "machine, the repository's `docker-compose.yml` launches **five genuine, "
                "independently networked Linux containers** (`s3hive-node-1` through "
                "`s3hive-node-5`) with `S3_HIVE_VIRTUAL_PEERS: \"0\"`. Every shard write, "
                "SWIM gossip heartbeat, Youth Migration move, and Macrophage repair "
                "travels across a real Docker bridge network (`s3hive-net`) using mutual "
                "`X-Hive-Auth` MACs and persists into five isolated named Docker volumes "
                "(`hive-data-1`..`hive-data-5`)."
            ),
            p(
                "Configured with `RS(3,2)` (`S3_HIVE_ERASURE_DATA: \"3\"`, "
                "`S3_HIVE_ERASURE_PARITY: \"2\"`) spanning five distinct availability "
                "zones (`az-1` through `az-5`), the cluster tolerates **two simultaneous "
                "container deaths** with zero data loss and zero read/write downtime. "
                "Crucially, the five containers intentionally model a realistic mixed-"
                "generation household or small-studio fleet:"
            ),
            table(
                "Table B-1: Heterogeneous 5-Container Docker Lab Topology (`docker-compose.yml`)",
                ["Container & Host Port", "Zone", "Device Class & Model", "Age", "Strategic Role in Chaos Lab"],
                [
                    ["`s3hive-node-1` (`:9101`)", "`az-1`", "`mac_desktop` · Mac Studio M4", "`0.3 yr`", "Primary S3 gateway, Prime Youth Migration target, host for sync & witness tests."],
                    ["`s3hive-node-2` (`:9102`)", "`az-2`", "`mac_laptop` · MacBook Pro M4", "`0.5 yr`", "Cold-cache cross-container reader, Private Vault recovery target, SMART-wear test target."],
                    ["`s3hive-node-3` (`:9103`)", "`az-3`", "`linux_server_nas` · Home NAS NVMe", "`1.0 yr`", "Bit-rot injection victim (Test #6) and Swarm Group passphrase joiner (Test #10)."],
                    ["`s3hive-node-4` (`:9104`)", "`az-4`", "`cloud_witness` · Cloud Witness EU", "`0.2 yr`", "Gracefully stopped (`docker stop`) during 2/5-dead quorum chaos (Test #4) and acts as SigV4 Cloud Witness endpoint (Test #19)."],
                    ["`s3hive-node-5` (`:9105`)", "`az-5`", "`windows_desktop` · Aging PC 2019", "`6.5 yr`", "Hard-killed (`docker kill`) in Test #3 and intentionally flagged `Aging` (`>=4yr`) to drive live Youth Migration (Test #11)."],
                ],
            ),
            code(
                "text",
                "Listing B-1: Shared RS(3,2) mesh anchor and heterogeneous node definitions (docker-compose.yml)",
                """
x-common-env: &common-env
  RUST_LOG: info
  S3_HIVE_BIND: "0.0.0.0:9000"
  S3_HIVE_DATA_DIR: "/data"
  S3_HIVE_VIRTUAL_PEERS: "0"
  S3_HIVE_ERASURE_DATA: "3"
  S3_HIVE_ERASURE_PARITY: "2"
  S3_HIVE_DISABLE_IROH: "true"
  S3_HIVE_CLUSTER_SECRET: "s3-hive-docker-5node-secret"
  S3_HIVE_PEERS: "hive-node-1=http://hive-node-1:9000=az-1,..."

services:
  hive-node-1:
    container_name: s3hive-node-1
    ports: ["9101:9000"]
    volumes: ["hive-data-1:/data"]
    environment:
      <<: *common-env
      S3_HIVE_NODE_ID: "hive-node-1"
      S3_HIVE_ADVERTISE_ADDR: "http://hive-node-1:9000"
      S3_HIVE_ZONE: "az-1"
      S3_HIVE_DEVICE_CLASS: "mac_desktop"
      S3_HIVE_DEVICE_MODEL: "Mac Studio M4"
      S3_HIVE_DEVICE_AGE: "0.3"
  # ... hive-node-2..4 (MacBook Pro M4, Home NAS NVMe, Cloud Witness EU)
  hive-node-5:
    container_name: s3hive-node-5
    ports: ["9105:9000"]
    environment:
      <<: *common-env
      S3_HIVE_NODE_ID: "hive-node-5"
      S3_HIVE_ZONE: "az-5"
      S3_HIVE_DEVICE_CLASS: "windows_desktop"
      S3_HIVE_DEVICE_MODEL: "Aging PC 2019"
      S3_HIVE_DEVICE_AGE: "6.5"
                """,
            ),
            code(
                "bash",
                "Listing B-2: Launching, inspecting, and tearing down the 5-container RS(3,2) cluster",
                """
# 1. Build the multi-stage Rust release image and launch all 5 containers
docker compose up -d --build

# 2. Verify all 5 nodes are listening on ports 9101..9105
for p in 9101 9102 9103 9104 9105; do
  curl -sf http://127.0.0.1:$p/_fly/status \\
    | jq '{node: .local_node_id, alive: .alive_nodes}'
done

# 3. Run the complete 22-check live chaos & hardening E2E suite
python3 scripts/docker_e2e_test.py

# 4. Open Node 1's Apple HIG Daylight Web UI in your browser
open http://127.0.0.1:9101/ui

# 5. Clean teardown (wipe persistent Docker volumes for a fresh lab)
docker compose down -v
                """,
            ),
            h2("Inside the 22-Check Live Docker E2E & Chaos Suite (docker_e2e_test.py)"),
            p(
                "Rather than mocking sockets or simulating crashes in memory, "
                "`scripts/docker_e2e_test.py` executes 22 sequential end-to-end tests "
                "against the live containers—issuing real `docker kill`, `docker stop`, "
                "`docker start`, and `docker exec` filesystem inspections between HTTP "
                "and SigV4 requests. Every single test flushes L1 caches (`POST /_fly/cache/clear`) "
                "before verifying reads so reconstruction is guaranteed to pull real "
                "erasure-coded shards across the container network."
            ),
            table(
                "Table B-2: Complete 22-Check Live Docker Verification & Chaos Test Matrix",
                ["#", "Test Name", "What It Proves Against Real Containers"],
                [
                    ["**01**", "5-Container Boot & SWIM Mesh", "All 5 nodes converge to `Alive` with heterogeneous hardware profiles (`Mac Studio M4` 0.3yr .. `Aging PC 2019` 6.5yr)."],
                    ["**02**", "Cross-Container RS(3,2) Scatter", "128 KiB random binary PUT on Node 1 places >=1 physical shard on all 5 containers; cold-cache GET on Node 2 matches SHA-256."],
                    ["**03**", "CHAOS: Hard-Kill 1 Container", "`docker kill s3hive-node-5` (SIGKILL) -> Node 3 still reads 128 KiB file & Node 1 accepts new PUTs across 4 survivors."],
                    ["**04**", "CHAOS: Stop 2nd Container (2/5 Dead)", "`docker stop s3hive-node-4` -> with 40% of the cluster dead, Nodes 1, 2, 3 still reconstruct all reads and hit 3/3 write quorum!"],
                    ["**05**", "RECOVERY: SWIM Auto-Revive & Heal", "`docker start` Nodes 4 & 5 -> SWIM automatically revives 5/5 `Alive`, Macrophage `POST /_fly/heal` re-homes shards onto recovered nodes."],
                    ["**06**", "CHAOS: Live Disk Bit-Rot & Repair", "`POST /_fly/chaos/corrupt` flips real shard bytes inside Container 3 -> Node 1 catches BLAKE3 mismatch, bypasses corrupt shard, and heals it."],
                    ["**07**", "Strict Per-File Privacy Lanes", "`Common`, `PrivateVault`, and `LocalOnly` remain strictly isolated; Node 2 hosts opaque Private shards (0 filenames leaked) and never sees `LocalOnly` (`404`)."],
                    ["**08**", "16-Word Private Vault Recovery", "Restoring Node 1's 16-word (128-bit) Argon2id recovery phrase onto Node 2 immediately decrypts `my-passport.txt` and its plaintext."],
                    ["**09**", "Pollinator Guest Passes & Revocation", "Guest pass `pol-...` views & uploads `Common` (attributed `Alex (Pollinator)`), receives `403` on Private/Local/Delete, and revokes instantly."],
                    ["**10**", "BitTorrent Swarm Group Passphrase", "Container 3 joins `Friends Club` via Argon2id passphrase (`honey-amber-2026`), syncs 100% of torrent pieces, and serves decrypted group files."],
                    ["**11**", "Device Weightage & Youth Migration", "`POST /_fly/nodes/migrate-youth` moves live shards over HTTP off 6.5yr `Aging PC 2019` onto younger Macs/NAS/Witness with zero read corruption."],
                    ["**12**", "Multipart + Range 206 + Presign", "3-part ~480 KiB S3 Multipart Upload, `Range: bytes=100-599` HTTP `206`, and SigV4 presigned `attachment` download URL verified."],
                    ["**13**", "Versioning & AI Cortex Evolution", "Enables bucket versioning, retrieves both historical `versionId`s intact, and verifies AI Cortex advances a generation."],
                    ["**14**", "Web UI, PWA & Argon2id Passcode", "Verifies zero-flicker `c.dataset.h` canvas, standalone PWA manifest, and Argon2id LAN passcode blocking remote `Host` (`401` -> `200`)."],
                    ["**15**", "Peer Mutual MAC & Sealed Keystore", "Unauthenticated `/_peer/*` returns `401`; 16-word vault phrase on disk begins with `S3HIVE-SEALED-V2:` (zero plaintext leakage)."],
                    ["**16**", "Multi-Stripe O(1) Range Seek", "64 KiB stripes split 240 KiB into 4 stripes; cold-cache `Range` seek into stripe #2 returns `x-hive-stripes-decoded: 1`!"],
                    ["**17**", "Orphan Shard GC & Key Epoch Rotation", "Deleting an object in a non-versioned bucket + `POST /_fly/gc?min_age=0` reclaims disk shards; revoking a laptop rotates `key_epoch >= 2` while retaining epoch-1 reads."],
                    ["**18**", "`redb`, Correlated Durability & Phone", "Verifies `/data/catalog/catalog.redb` exists (zero `catalog.json`), 5 distinct zones yield `>=8.0` effective nines, and `iPhone 16 Pro` defaults to `storage_eligible: false`."],
                    ["**19**", "Encrypted S3 Cloud Witness (SigV4)", "Attaches Container 4 as an S3 Cloud Witness, verifies `witnesses.json` is `S3HIVE-SEALED-V2:`, redacts `secret_key` in API, and writes opaque `.shard` blobs over SigV4."],
                    ["**20**", "Bidirectional Folder Sync & Conflict", "Syncs `/data/sync-demo` inside Container 1, ignores `.DS_Store`, pulls remote files atomically, and preserves concurrent offline edits as `.sync-conflict-*`."],
                    ["**21**", "Live OS Telemetry & SMART Migration", "Reads live Linux `disk_free_bytes` & `/proc/uptime`; reporting `88%` NVMe SMART wear on young Node 2 flags it aging and triggers Youth Migration."],
                    ["**22**", "Authentic AWS SigV4 & Tamper Check", "Signed `AWS4-HMAC-SHA256` PUT & GET return `200`; flipping 1 hex digit of the signature or mutating 1 body byte returns `403`."],
                ],
            ),
            h3("Interactive Manual Chaos Drills"),
            p(
                "You can also play chaos engineer interactively while watching the 3D "
                "honeycomb in `http://127.0.0.1:9101/ui` react in real time:"
            ),
            code(
                "bash",
                "Listing B-3: Hands-on chaos commands against the running 5-node Docker cluster",
                """
# 1. Kill container 5 abruptly and verify reads continue on node 1
docker kill s3hive-node-5
curl -sf -X POST http://127.0.0.1:9101/_fly/cache/clear
curl -sf http://127.0.0.1:9101/family-cloud/hero/archive-128k.bin \\
  | shasum -a 256

# 2. Inject real disk bit-rot inside container 3 & inspect Macrophage heal
curl -sf -X POST http://127.0.0.1:9103/_fly/chaos/corrupt | jq .
curl -sf -X POST http://127.0.0.1:9101/_fly/heal | jq .
curl -sf http://127.0.0.1:9101/_fly/immune \\
  | jq '{rot: .bit_rot_neutralized, quarantined: .quarantined_nodes}'

# 3. Inspect sealed on-disk keystores inside container 1 (never plaintext!)
docker exec s3hive-node-1 head -c 48 /data/vault.phrase && echo
docker exec s3hive-node-1 ls -lh /data/catalog/catalog.redb

# 4. Restart container 5 and watch SWIM gossip restore 5/5 Alive
docker start s3hive-node-5
                """,
            ),
            h2("Drop-In Ecosystem Recipes: aws s3, restic, and rclone"),
            p(
                "Because every container exposes the standard AWS S3 REST XML API with "
                "authentic SigV4 authentication, existing cloud tools connect in seconds "
                "using the default development credentials (`s3flyadmin` / `s3flysecretkey`) "
                "or your production `S3_HIVE_ACCESS_KEY` / `S3_HIVE_SECRET_KEY` pair."
            ),
            code(
                "bash",
                "Listing B-4: Production-ready recipes for AWS CLI v2, restic backups, and rclone",
                """
# --- 1. Official AWS CLI v2 ---
export AWS_ACCESS_KEY_ID=s3flyadmin
export AWS_SECRET_ACCESS_KEY=s3flysecretkey
export AWS_DEFAULT_REGION=us-east-1
EP="http://127.0.0.1:9101"

aws --endpoint-url $EP s3 mb s3://studio-archive
aws --endpoint-url $EP s3 cp ./project.tar.zst s3://studio-archive/
aws --endpoint-url $EP s3 ls s3://studio-archive/ --human-readable
aws --endpoint-url $EP s3api put-bucket-versioning \\
  --bucket studio-archive --versioning-configuration Status=Enabled

# --- 2. restic Encrypted Deduplicating Backups ---
export RESTIC_REPOSITORY="s3:http://127.0.0.1:9101/restic-backups"
export RESTIC_PASSWORD="choose-a-strong-restic-passphrase"

restic init
restic backup ~/Documents ~/Pictures
restic snapshots
restic check --read-data-subset=10%

# --- 3. rclone Sync & Mount ---
# Save in ~/.config/rclone/rclone.conf:
#   [s3hive]
#   type = s3
#   provider = Other
#   access_key_id = s3flyadmin
#   secret_access_key = s3flysecretkey
#   endpoint = http://127.0.0.1:9101
#   region = us-east-1
#   force_path_style = true

rclone lsd s3hive:
rclone sync ~/Photos s3hive:studio-archive/photos --progress --transfers 8
                """,
            ),
        ],
    }


def appendix_c() -> dict:
    return {
        "part": 5,
        "part_title": "Appendices & Operational Reference",
        "part_subtitle": (
            "Complete API contracts, Docker chaos testing playbooks, security "
            "threat modeling, and bio-distributed glossary."
        ),
        "number": "C",
        "title": "Threat Model, Failure Modes & Production Tuning Cheat Sheet",
        "epigraph": (
            "Honest engineering separates what your cryptography guarantees from "
            "what physics, human passwords, and compromised kernels can still break.",
            "S3-Hive Security & Operations Guide",
        ),
        "summary": (
            "This operational cheat sheet summarizes S3-Hive's honest security threat "
            "model (explicitly stating residual risks and out-of-scope boundaries), "
            "provides a rapid failure-mode incident runbook for real household and "
            "studio deployments, and prescribes Reed-Solomon, stripe-size, and LEDBAT "
            "repair-budget parameters across small, medium, and multi-zone colonies."
        ),
        "blocks": [
            h2("Honest Engineering Threat Model"),
            p(
                "A security architecture is only as trustworthy as its stated boundaries. "
                "Table C-1 maps eleven concrete adversaries and operational threats to "
                "the exact mechanisms implemented in S3-Hive alongside the residual risks "
                "that operators must handle operationally."
            ),
            table(
                "Table C-1: S3-Hive Security Threat Model & Explicit Trust Boundaries",
                ["Threat Scenario", "S3-Hive Cryptographic / Runtime Control", "Residual Risk / Out-of-Scope Boundary"],
                [
                    [
                        "**1. Passive WAN/Internet Sniffing**",
                        "`iroh 1.6` QUIC enforces TLS 1.3 transport encryption + every object is AES-256-GCM encrypted before sharding.",
                        "Plain HTTP LAN traffic (`0.0.0.0:9000`) between browser and node is unencrypted unless fronted by Tailscale/WireGuard or a local TLS reverse proxy.",
                    ],
                    [
                        "**2. Rogue Peer Probing `/_peer/*`**",
                        "`X-Hive-Auth` BLAKE3 keyed MAC covering `(method, path, body_hash, ts)` with ±120s replay window; unauthenticated requests get `401`.",
                        "Operators who leave the default dev `--cluster-secret` unchanged expose peer auth to anyone who knows the default string; always generate a 256-bit secret.",
                    ],
                    [
                        "**3. Byzantine Peer Serving Corrupt Shards**",
                        "Every shard read is verified against its catalog BLAKE3 digest; mismatches decay peer trust and isolate the peer into `Quarantined`.",
                        "A malicious peer can still consume bandwidth until quarantined; Immune rate limits cap request rates.",
                    ],
                    [
                        "**4. Cloud Witness Provider Snooping**",
                        "Client-side AES-256-GCM encryption + RS sharding before SigV4 upload; witness bucket sees only opaque `<hash>.shard` blobs (zero filenames or keys).",
                        "The cloud provider still observes total encrypted byte volume, request timing, and source IP metadata.",
                    ],
                    [
                        "**5. Family Member Inspecting Private Vault**",
                        "Per-owner 16-word (128-bit) Argon2id vault key encrypts both file payloads and object keys with AAD `vault-key:<owner>:<bucket>`; peers host opaque shards only.",
                        "True zero-knowledge trade-off: if the owner loses their 16-word recovery phrase and all unlocked devices fail, Private Vault files are mathematically unrecoverable.",
                    ],
                    [
                        "**6. Stolen or Compromised Laptop**",
                        "On-disk keystores sealed with `S3HIVE-SEALED-V2:` (`0600` perms); `POST /_fly/groups/{id}/revoke` adds device to revocation list and rotates `key_epoch` for forward secrecy.",
                        "Cannot retroactively erase plaintext files the laptop already downloaded before theft; full-disk OS encryption (FileVault / LUKS) remains mandatory.",
                    ],
                    [
                        "**7. Pollinator Guest Abuse**",
                        "Guest passes (`pol-...`) restrict reads/uploads to `Common` + `allowed_buckets`, block all `DELETE` (`403`), support TTL expiry, and revoke instantaneously.",
                        "An authorized guest can still copy or screenshot permitted `Common` files while their pass is active.",
                    ],
                    [
                        "**8. Ransomware Mass-Delete Burst**",
                        "`ImmuneSystem::evaluate_delete_burst` (default threshold `12` deletes/window) trips Ransomware Shield and auto-enables Bucket Versioning so deletes become recoverable `DeleteMarker`s.",
                        "Slow-drip ransomware encrypting files below the burst rate—or deleting in a non-versioned bucket before the 12th delete—is mitigated best by enabling Bucket Versioning upfront.",
                    ],
                    [
                        "**9. Offline Passcode / Passphrase Brute Force**",
                        "Memory-hard Argon2id (`v19`, 16 MiB RAM, 2 iterations, 128-bit random salt) + constant-time `subtle::ConstantTimeEq` verification.",
                        "Very weak 4-digit PINs remain vulnerable to online guessing if `/ui` is exposed directly to the public internet without a reverse-proxy lockout.",
                    ],
                    [
                        "**10. Forged or Tampered S3 API Calls**",
                        "Full `AWS4-HMAC-SHA256` signature + `x-amz-content-sha256` body verification when `--require-s3-auth` is enabled (`403` on tamper).",
                        "Defaults to `require_s3_auth=false` for local dev convenience; production & multi-user LAN nodes **must** set `S3_HIVE_REQUIRE_S3_AUTH=true`.",
                    ],
                    [
                        "**11. Compromised Local OS Root / Kernel**",
                        "`zeroize` scrubs sensitive key buffers on drop to narrow exposure windows.",
                        "**Explicitly Out of Scope**: an attacker with live root memory access on an actively running unlocked host can dump in-RAM keys.",
                    ],
                ],
            ),
            h2("Operational Failure-Mode Runbook"),
            p(
                "Real personal and team storage fleets fail in mundane, messy ways: "
                "lids close, SSDs silently age, breakers trip, and siblings edit the "
                "same spreadsheet on separate continents. Use Table C-2 as a first-"
                "response guide."
            ),
            table(
                "Table C-2: Production Failure-Mode Diagnosis & Automated Response Runbook",
                ["Failure Mode", "Telemetry Signal & Diagnosis", "Automated S3-Hive Response", "Operator Action"],
                [
                    [
                        "**Sleeping Laptops**",
                        "`GET /_fly/nodes` shows `Suspect`/`Dead` on `mac_laptop`; p99 read latency rises slightly.",
                        "Speculative hedged reads race fastest `k` alive peers; SWIM auto-revives node on wake and Macrophage catches up missed shards.",
                        "None required if `alive_nodes >= k`. Avoid placing all nodes on battery-powered laptops; include at least one always-on NAS or Cloud Witness.",
                    ],
                    [
                        "**Single-House Power / Fire Loss**",
                        "`GET /_fly/status` shows `durability.distinct_failure_domains == 1` and `quorum_warning != null`.",
                        "Honest durability engine caps reported `effective_durability_nines` at `<= 2.1` so the UI never displays misleading 11-nines claims.",
                        "Attach an offsite S3 Cloud Witness (`POST /_fly/witnesses`) or pair a family member's machine in a different city (`--zone az-remote`).",
                    ],
                    [
                        "**Local Disk > 90% Full**",
                        "`POST /_fly/nodes/telemetry` shows `disk_used_percent >= 90%` (`is_aging() == true`, `disk_mult = 0.35`).",
                        "HRW placement slashes incoming shard weight; Youth Migration begins draining shards off the full disk onto peers with `<85%` utilization.",
                        "Run `POST /_fly/gc?min_age=0` to reclaim orphan shards, configure `--storage-quota-mb`, or expand local disk.",
                    ],
                    [
                        "**SMART SSD Wear >= 75%**",
                        "`device_profile.smart_wear_percent >= 75` (`wear_mult = 0.45`, or `0.25` at `>=90%`); badge switches to `Aging · Migrate`.",
                        "28-second Youth Migration loop proactively evacuates shards onto healthy `is_youth_target()` nodes (`<=2.5yr`, weight `>=0.65`).",
                        "Trigger immediate drain via `POST /_fly/nodes/migrate-youth`, verify shard count reaches 0, then replace the dying NVMe drive.",
                    ],
                    [
                        "**Stolen Family Laptop**",
                        "Device lost/stolen; check group roster via `GET /_fly/groups`.",
                        "Once revoked, node is rejected from future group syncs and new writes encrypt under incremented `key_epoch`.",
                        "Immediately call `POST /_fly/groups/{id}/revoke` with stolen `device_id`, rotate `--cluster-secret` & `--secret-key`, and trigger remote OS wipe (Find My).",
                    ],
                    [
                        "**Ransomware Mass-Delete**",
                        "`GET /_fly/immune` shows `ransomware_shields_triggered >= 1` and alert records rogue client key.",
                        "Ransomware Shield forces `VersioningState::Enabled` on the targeted bucket, preserving objects behind `DeleteMarker`s.",
                        "Isolate infected workstation, list historical versions via `GET /{bucket}?versions`, and delete the malicious `DeleteMarker` version IDs to restore files.",
                    ],
                    [
                        "**Offline Concurrent Edits**",
                        "`GET /_fly/sync-folders` reports `last_conflicts >= 1`; sibling `<stem>.sync-conflict-<node>.<ext>` appears.",
                        "Case E5 preserves local offline edit in `.sync-conflict-*` and atomically writes canonical remote version (zero bytes lost).",
                        "Diff the canonical file against `.sync-conflict-*`, merge changes into the canonical file, and delete the conflict sibling (propagates cleanly via Case C2).",
                    ],
                    [
                        "**Silent On-Disk Bit-Rot**",
                        "`GET /_fly/immune` increments `bit_rot_neutralized`; `GET /_fly/events` logs shard hash mismatch.",
                        "Read path discards corrupt shard, reconstructs clean payload from healthy `k` peers, quarantines repeat offenders, and Macrophage overwrites shard (`?heal=1`).",
                        "Inspect host disk SMART health if bit-rot recurs on the same machine; run `POST /_fly/heal` and `POST /_fly/nodes/{id}/revive` once hardware is verified.",
                    ],
                ],
            ),
            h2("Production Tuning Cheat Sheet by Cluster Size"),
            p(
                "Choosing the right Reed-Solomon `(k, m)` profile, stripe size, and "
                "LEDBAT background repair ceiling balances three physical forces: raw "
                "disk efficiency `(k+m)/k`, simultaneous failure survival (`m`), and "
                "Mean Time To Repair (MTTR) when a host dies. Table C-3 distills "
                "battle-tested defaults for three real-world cluster tiers."
            ),
            table(
                "Table C-3: Recommended Erasure Profile, Stripe Size & LEDBAT Repair Budget by Cluster Size",
                [
                    "Cluster Tier",
                    "Erasure Profile `RS(k,m)`",
                    "Storage Overhead",
                    "Max Dead Nodes (`m`)",
                    "`--stripe-size-kb`",
                    "`--repair-budget-mbps`",
                    "Failure-Domain & Witness Strategy",
                ],
                [
                    [
                        "**Small Starter**\n(2–3 Devices)",
                        "`RS(2,1)` (3 nodes) or `RS(2,2)` (3 nodes + Witness)",
                        "`1.50×` (`2,1`) or `2.00×` (`2,2`)",
                        "`1` or `2`",
                        "`4096` (4 MiB)",
                        "`8–12` MiB/s",
                        "Attach **1 Encrypted S3 Cloud Witness** (Backblaze B2 / Cloudflare R2) so a 3-device apartment gains a 2nd independent failure domain & survives a laptop sleep + drive failure.",
                    ],
                    [
                        "**Family / Studio**\n(5–6 Devices)",
                        "`RS(3,2)` (5 nodes) or `RS(4,2)` (6 nodes)",
                        "`1.67×` (`3,2`) or `1.50×` (`4,2`)",
                        "`2` simultaneous",
                        "`4096` (or `1024–2048` for heavy 4K scrubbing)",
                        "`16` MiB/s (default)",
                        "Spread across >=2 physical sites + 1 Cloud Witness (`az-1..az-5`). Matches the verified `docker-compose.yml` topology; phones stay `ClientOnly`.",
                    ],
                    [
                        "**Multi-Zone Colony**\n(10+ Devices)",
                        "`RS(6,4)` (>11 nines) or `RS(6,3)` (9+ nodes)",
                        "`1.67×` (`6,4`) or `1.50×` (`6,3`)",
                        "`4` (`6,4`) or `3` (`6,3`)",
                        "`4096–8192` (4–8 MiB)",
                        "`24–48` MiB/s (GbE LAN) / `12–16` MiB/s (WAN)",
                        "Distribute across >=4 distinct zones (homes, studio NAS, offsite cloud witnesses) so an entire city outage removes at most 1–2 shards out of 10.",
                    ],
                ],
            ),
            note(
                "Tuning LEDBAT Repair Budget vs. MTTR & Correlated Domains",
                "Raising `--repair-budget-mbps` shrinks Mean Time To Repair (MTTR) after "
                "a drive failure—directly boosting annual durability—but setting it "
                "unbounded on a residential uplink can saturate Zoom calls during a "
                "multi-terabyte Youth Migration. On 1 Gbps LAN clusters, `24–48 MiB/s` "
                "heals rapidly while leaving generous headroom; over asymmetric home "
                "cable internet, cap repairs at `8–16 MiB/s`. Above all, remember the "
                "golden rule of Part I: **ten disks under one roof share one power strip "
                "and one fire alarm**. Adding even a $0.006/GB offsite Cloud Witness "
                "multiplies true disaster durability far more than adding three extra "
                "local parity disks in the same closet.",
            ),
        ],
    }


def appendix_d() -> dict:
    return {
        "part": 5,
        "part_title": "Appendices & Operational Reference",
        "part_subtitle": (
            "Complete API contracts, Docker chaos testing playbooks, security "
            "threat modeling, and bio-distributed glossary."
        ),
        "number": "D",
        "title": "Glossary of Bio-Distributed Storage Terms",
        "epigraph": (
            "Precision of language is the first precondition for precision of "
            "distributed protocols.",
            "S3-Hive Technical Lexicon",
        ),
        "summary": (
            "An authoritative alphabetical reference defining 38 cryptographic, "
            "erasure-coding, biological-systems, networking, and UI engineering "
            "terms used throughout S3-Hive and this monograph."
        ),
        "blocks": [
            h2("A – G"),
            bullets([
                "**AAD (Additional Authenticated Data)**: Unencrypted context bytes cryptographically bound into an AES-256-GCM authentication tag so ciphertext cannot be transplanted across buckets, keys, versions, or stripes (e.g., `bucket/key/version/stripe_index`, `vault-key:<owner>:<bucket>`, or `s3hive-keystore:<label>`).",
                "**AES-256-GCM**: Authenticated Encryption with Associated Data (AEAD) cipher used across S3-Hive for SSE-S3 object encryption, Private Vault filenames/payloads, and sealed on-disk keystores, using fresh OS-random 96-bit nonces per stripe.",
                "**Argon2id**: Memory-hard password-based key derivation function (`v19`, 16 MiB RAM, 2 iterations, 1 lane in `s3-fly-core::crypto`) resisting GPU/ASIC brute-force attacks when stretching 16-word Vault recovery phrases, Swarm Group passphrases, and LAN Web UI passcodes.",
                "**Atomic Swap (`write -> sync_all -> rename`)**: Crash-safe file replacement protocol used by `DiskShardStore`, `FolderSyncManager`, and `folder_sync.json` so power loss or concurrent readers never observe truncated or half-written files.",
                "**Bathtub Wear Curve (`age_factor`)**: Reliability model in `DeviceProfile` weighting newer hardware (`<=1.5 yr`) at `1.00` while decaying aging devices (`>=4 yr`) and SMART-worn SSDs steeply down toward `0.15`.",
                "**BEP-14 LPD (Local Peer Discovery)**: BitTorrent-inspired UDP multicast beacon listener (background loop #5) enabling S3-Hive Swarm Group devices on the same Wi-Fi/LAN to discover and sync automatically without manual IP entry.",
                "**Bit-Rot**: Silent corruption of stored bits on magnetic platters or NAND flash cells without returning an OS I/O error; detected on every shard read and Macrophage scrub via 256-bit BLAKE3 verification.",
                "**BLAKE3 Merkle Root (`blake3_root`)**: Deterministic binary Merkle tree digest computed over an object's ordered shard hashes, returned in `x-fly-blake3-root` and used by both integrity checks and 3-way folder sync.",
                "**Byzantine Quarantine (`NodeState::Quarantined`)**: Immune isolation state triggered when a peer repeatedly serves corrupted or forged shards; quarantined nodes are excluded from HRW placement and hedged reads and rendered under a violet containment halo in the 3D Hive.",
                "**ClientOnly Role (`storage_eligible = false`)**: Default hardware policy for mobile phones (`DeviceClass::Phone`) so iPhones and Android devices browse, upload, and preview files without hosting Reed-Solomon parity shards that would drain battery or flash storage.",
                "**Cloud Witness (`S3WitnessConfig`)**: A zero-knowledge offsite S3-compatible bucket (AWS S3, Backblaze B2, Cloudflare R2, MinIO, or another S3-Hive node) storing opaque encrypted `<hash>.shard` blobs over AWS SigV4 to break single-house correlated failure domains.",
                "**Common Lane (`StorageVisibility::Common`)**: Default shared privacy lane replicated across Swarm Group devices and optionally accessible (read + upload, never delete) to invited Pollinator guests.",
                "**DeleteMarker**: Non-destructive tombstone inserted by `DELETE` on a versioned bucket (and forced automatically by the Ransomware Shield), hiding an object from current listings while retaining all previous versions for point-in-time recovery.",
                "**Epoch Rotation (`key_epoch`)**: Forward-secret group key advancement triggered by `POST /_fly/groups/{id}/revoke`; revoked devices cannot decrypt newly uploaded objects encrypted under the incremented epoch while honest members retain historical epoch keys to read older files.",
                "**Folder Sync Ledger (`folder_sync.json`)**: Persistent per-rule map of `SyncedFileRecord { local_blake3, remote_blake3_root, remote_version_id, size, synced_at }` serving as the third point of comparison in `FolderSyncManager`'s 3-way reconciliation.",
                "**Galois Field `GF(2^8)`**: Finite 256-element algebraic field in which `reed-solomon-erasure` performs exact byte-level matrix arithmetic to encode `k` data shards into `k+m` shards and reconstruct any `m` missing or corrupted shards without rounding error.",
                "**GPUI (`gpui 0.2.2`)**: Zed Industries' GPU-accelerated Rust UI framework rendering `s3-fly-desktop` directly on Apple Metal with zero Electron/Chromium runtime overhead.",
            ]),
            h2("H – P"),
            bullets([
                "**Hedged Read**: Speculative quorum read strategy issuing parallel shard fetches to `k + hedged_read_fanout` peers and canceling stragglers the instant `k` verified shards arrive, slashing p99 tail latency caused by sleeping laptops or slow disks.",
                "**HLC (Hybrid Logical Clock)**: Monotonic timestamp combining physical wall-clock time with a logical counter so CRDT catalog merges during SWIM gossip achieve deterministic conflict resolution even across slightly skewed host clocks.",
                "**iroh QUIC v2 (`s3-hive/p2p/2`)**: NAT-traversing internet P2P transport powered by `iroh 1.6` (TLS 1.3 QUIC, UDP hole-punching, N0 DERP relays, and sealed Ed25519 identity in `iroh.key`) using binary `postcard` frames prefixed by 4-byte magic `SH\\x02\\x00`.",
                "**LEDBAT Repair Budget (`--repair-budget-mbps`)**: Low-Extra-Delay Background Transport–inspired bandwidth ceiling (default `16 MiB/s`) pacing Macrophage healing and Youth Migration transfers so background maintenance never starves interactive uploads or home Wi-Fi.",
                "**LocalOnly Lane (`StorageVisibility::LocalOnly`)**: Strict device-bound privacy lane stored exclusively on the local host's `DiskShardStore` and never gossiped to peers or exposed to Pollinator guests.",
                "**Macrophage Scrubber**: Autonomous self-healing daemon (background loop #2, cadence tuned by the AI Cortex) that audits shard availability and BLAKE3 hashes across the swarm, reconstructs missing or bit-rotted shards via Reed-Solomon, and writes healed replacements (`?heal=1`).",
                "**MetadataTorrent**: Compact BitTorrent-inspired signed manifest (`metadata_info_hash`, `revision`, piece inventory) synchronized across Swarm Group devices via handshake and PEX.",
                "**Multipart Upload**: S3-standard protocol (`?uploads`, `?partNumber=&uploadId=`, `CompleteMultipartUpload`) allowing clients like `aws s3` and `rclone` to stream huge files in parallel chunks before atomic assembly into striped Reed-Solomon objects.",
                "**Organism Genome (`OrganismGenome`)**: Live mutable hyperparameter vector (`hedged_read_fanout`, `hot_cache_mb`, `mitosis_access_threshold`, `scrub_interval_secs`, `rate_limit_rps`, `recommended_profile`) evolved online by the AI Cortex.",
                "**Painter's Algorithm**: Back-to-front depth-sorting technique used in `hive_canvas.rs` (`sort_by y_floor`) to render solid-looking 3D extruded hexagonal prisms and flying bees on GPUI's 2D vector Metal canvas with accurate occlusion.",
                "**Pheromone Routing**: Bio-inspired peer preference score combining live latency, uptime, and transfer success so healthy, responsive nodes attract read traffic while sluggish or degraded nodes naturally cool down.",
                "**Pollinator Pass (`pol-...`)**: Scoped, time-limited, revocable guest visitor token (`X-S3Fly-Pass` / `?pass=`) granting a friend or collaborator browser/S3 access strictly to permitted `Common` buckets with attribution (`Name (Pollinator)`) and zero delete or Private Vault privileges.",
                "**PrivateVault Lane (`StorageVisibility::PrivateVault`)**: Zero-knowledge personal privacy lane encrypted with the owner's 16-word (128-bit) Argon2id key before sharding; peers reliably store opaque RS shards for durability without ever seeing filenames or plaintext.",
                "**Project Phoenix Pattern**: Pure-Rust desktop architecture (popularized by Discord's native core strategy) embedding the async storage engine (`DesktopCore`) directly inside a GPU-rendered native app (`gpui`) via non-blocking channels instead of Electron + IPC.",
            ]),
            h2("Q – Z"),
            bullets([
                "**Ransomware Shield**: Behavioral anomaly detector in `s3-fly-immune` tracking per-client delete velocity (`ransomware_delete_threshold`, default `12`) and automatically enabling Bucket Versioning to convert mass deletions into recoverable `DeleteMarker`s.",
                "**`redb` (`redb 2.4`)**: Pure-Rust, zero-copy, ACID-transactional embedded B-tree database storing S3-Hive's persistent object and bucket metadata at `<data_dir>/catalog/catalog.redb`—eliminating `catalog.json` rewrite corruption.",
                "**Reed-Solomon `RS(k, m)`**: Systematic erasure code splitting each encrypted stripe into `k` data shards and `m` parity shards so any `k` of the `k + m` shards reconstruct the original stripe verbatim, surviving up to `m` simultaneous host failures at `(k+m)/k` storage overhead.",
                "**`S3HIVE-SEALED-V2:`**: On-disk AES-256-GCM envelope format (`0600` POSIX permissions) sealing sensitive local secrets (`vault.phrase`, `iroh.key`, `witnesses.json`) so plaintext credentials never sit exposed in `<data_dir>`.",
                "**SigV4 (`AWS4-HMAC-SHA256`)**: Amazon Web Services Signature Version 4 request authentication scheme implemented in `s3-fly-core::crypto` for both `Authorization` headers (including `x-amz-content-sha256` payload checks) and time-limited presigned URLs.",
                "**SMART Wear (`smart_wear_percent`)**: NVMe/SSD flash endurance consumption metric (`0–100%`) reported via `POST /_fly/nodes/{id}/smart-wear`; reaching `>=75%` triggers aging status and proactive Youth Migration before catastrophic SSD failure.",
                "**Stripe-Selective Seek (`x-hive-stripes-decoded`)**: S3-Hive's streaming erasure layout dividing large objects into independent 4 MiB encrypted RS stripes so HTTP `206` byte-range reads decode only the stripes overlapping `[start, end]` in O(1) time and memory.",
                "**SWIM Gossip**: Scalable Weakly-consistent Infection-style Process Group Membership protocol (background loop #1, 2-second cadence) disseminating peer liveness (`Alive`, `Suspect`, `Dead`), hardware profiles, and digest-filtered HLC catalog deltas without a central master.",
                "**Three-Way Reconciliation**: Conflict-free folder synchronization comparing `(Local Now, Remote Now, Last Known Ledger)` via BLAKE3 content hashes so clean deletions propagate, edits beat deletions, and true concurrent offline edits preserve both copies as `<stem>.sync-conflict-<node>.<ext>`.",
                "**UCB1 Bandit (Upper Confidence Bound)**: Online multi-armed bandit algorithm inside `s3-fly-cortex` balancing exploitation of proven genome mutations against exploration of under-tested arms (`MutationArm::ALL`) using live latency, hit-rate, and durability fitness scores, with automatic rollback if fitness regresses.",
                "**Viral Mitosis**: Popularity-driven adaptive replication mechanism that clones hot objects exceeding `mitosis_access_threshold` reads onto additional edge peers to absorb read spikes and slash latency.",
                "**Weighted HRW (Highest Random Weight / Rendezvous Hashing)**: Deterministic, masterless placement function scoring candidate peers by `-weight / ln(u)` (where `weight` blends `DeviceProfile::health_weight()`, pheromone score, and zone diversity) so shards automatically favor fresh, high-reliability hardware across distinct failure domains with minimal movement on topology change.",
                "**Youth Migration**: Autonomous background lifecycle loop (`migrate_from_aging_devices`, every 28 seconds) that detects hardware crossing age (`>=4 yr`), NVMe SMART wear (`>=75%`), disk fullness (`>=90%`), or low health weight (`<0.60`) thresholds and streams their Reed-Solomon shards onto younger, healthier `is_youth_target()` devices before hardware failure strikes.",
            ]),
        ],
    }


def get_chapters() -> list[dict]:
    return [
        chapter_13(),
        chapter_14(),
        appendix_a(),
        appendix_b(),
        appendix_c(),
        appendix_d(),
    ]
