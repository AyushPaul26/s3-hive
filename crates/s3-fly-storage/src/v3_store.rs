//! S3-Hive v3 Storage Safety Extensions:
//! 1. **Immutable Recovery Snapshots (`SnapshotStore`)**: WORM-locked point-in-time catalog
//!    snapshots that refuse deletion until `locked_until` expires and pin all referenced shard
//!    hashes against garbage collection, enabling instant rollback from ransomware or accidental wipes.
//! 2. **Causally Stable Garbage Collection (`CausalGcTracker`)**: Tracks every peer's last
//!    synchronized HLC watermark (`PeerWatermark`) so orphaned shards are NEVER deleted while an
//!    offline/dormant peer may still reference them or hold un-merged concurrent edits.
//! 3. **Vault-Scoped FastCDC Deduplication Index (`VaultDedupIndex`)**: Ref-counted per-vault chunk
//!    store tracking exact deduplicated and pre-encryption compressed byte savings.

use chrono::{DateTime, Duration, Utc};
use parking_lot::RwLock;
use s3_fly_core::crypto::blake3_hex;
use s3_fly_core::{HlcTimestamp, ObjectMetadata, Result, S3FlyError};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, HashMap, HashSet};
use std::fs::{self, File};
use std::io::Write;
use std::path::{Path, PathBuf};
use uuid::Uuid;

// =============================================================================
// 1. IMMUTABLE RECOVERY SNAPSHOTS (WORM-LOCKED POINT-IN-TIME RECOVERY)
// =============================================================================

/// Immutable WORM-locked recovery snapshot of one bucket or the entire catalog.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ImmutableSnapshot {
    pub snapshot_id: String,
    pub label: String,
    /// `None` = full swarm catalog snapshot; `Some(b)` = single bucket snapshot.
    pub bucket: Option<String>,
    pub created_at: DateTime<Utc>,
    /// Strict WORM lock expiry: snapshot cannot be deleted before this timestamp!
    pub locked_until: DateTime<Utc>,
    pub created_by: String,
    pub object_count: usize,
    pub total_bytes: u64,
    pub pinned_shard_count: usize,
    /// Tamper-evident BLAKE3 digest over all captured object versions.
    pub content_digest: String,
    /// Captured live object versions (`bucket -> key -> ObjectMetadata`).
    pub objects: BTreeMap<String, BTreeMap<String, ObjectMetadata>>,
}

impl ImmutableSnapshot {
    pub fn is_locked(&self, now: DateTime<Utc>) -> bool {
        now < self.locked_until
    }

    pub fn pinned_shard_hashes(&self) -> HashSet<String> {
        let mut set = HashSet::new();
        for objs in self.objects.values() {
            for meta in objs.values() {
                for h in meta.all_shard_hashes() {
                    set.insert(h);
                }
            }
        }
        set
    }
}

/// Summary view (without full object map) for lightweight UI & API listing.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SnapshotSummary {
    pub snapshot_id: String,
    pub label: String,
    pub bucket: Option<String>,
    pub created_at: DateTime<Utc>,
    pub locked_until: DateTime<Utc>,
    pub is_locked: bool,
    pub created_by: String,
    pub object_count: usize,
    pub total_bytes: u64,
    pub pinned_shard_count: usize,
    pub content_digest: String,
}

impl From<&ImmutableSnapshot> for SnapshotSummary {
    fn from(s: &ImmutableSnapshot) -> Self {
        Self {
            snapshot_id: s.snapshot_id.clone(),
            label: s.label.clone(),
            bucket: s.bucket.clone(),
            created_at: s.created_at,
            locked_until: s.locked_until,
            is_locked: s.is_locked(Utc::now()),
            created_by: s.created_by.clone(),
            object_count: s.object_count,
            total_bytes: s.total_bytes,
            pinned_shard_count: s.pinned_shard_count,
            content_digest: s.content_digest.clone(),
        }
    }
}

/// Crash-safe persistent store for WORM-locked immutable recovery snapshots.
pub struct SnapshotStore {
    path: PathBuf,
    snapshots: RwLock<BTreeMap<String, ImmutableSnapshot>>,
}

impl SnapshotStore {
    pub fn open(root: impl AsRef<Path>) -> Result<Self> {
        let dir = root.as_ref().join("snapshots");
        fs::create_dir_all(&dir)?;
        let path = dir.join("immutable_snapshots.json");
        let snapshots = if path.exists() {
            fs::read_to_string(&path)
                .ok()
                .and_then(|raw| serde_json::from_str(&raw).ok())
                .unwrap_or_default()
        } else {
            BTreeMap::new()
        };
        Ok(Self {
            path,
            snapshots: RwLock::new(snapshots),
        })
    }

    fn persist(&self, guard: &BTreeMap<String, ImmutableSnapshot>) -> Result<()> {
        let bytes = serde_json::to_vec_pretty(guard)
            .map_err(|e| S3FlyError::Serialization(e.to_string()))?;
        let tmp = self.path.with_extension(format!("tmp.{}", Uuid::new_v4()));
        {
            let mut f = File::create(&tmp)?;
            f.write_all(&bytes)?;
            f.sync_all()?;
        }
        fs::rename(&tmp, &self.path)?;
        Ok(())
    }

    /// Capture an immutable, WORM-locked point-in-time snapshot of live objects.
    pub fn create_snapshot(
        &self,
        label: impl Into<String>,
        bucket: Option<String>,
        retention_days: u32,
        created_by: impl Into<String>,
        live_objects: BTreeMap<String, BTreeMap<String, ObjectMetadata>>,
    ) -> Result<ImmutableSnapshot> {
        let now = Utc::now();
        let locked_until = now + Duration::days(retention_days.clamp(1, 3650) as i64);

        let filtered: BTreeMap<String, BTreeMap<String, ObjectMetadata>> = match &bucket {
            Some(b) => live_objects
                .into_iter()
                .filter(|(k, _)| k == b)
                .collect(),
            None => live_objects,
        };

        let mut object_count = 0usize;
        let mut total_bytes = 0u64;
        let mut pinned = HashSet::new();
        let mut digest_input = Vec::new();
        for (bname, objs) in &filtered {
            for (k, meta) in objs {
                if meta.is_delete_marker {
                    continue;
                }
                object_count += 1;
                total_bytes = total_bytes.saturating_add(meta.size);
                for h in meta.all_shard_hashes() {
                    pinned.insert(h);
                }
                digest_input.extend_from_slice(
                    format!("{bname}/{k}@{}:{}\n", meta.version_id, meta.blake3_root).as_bytes(),
                );
            }
        }

        let snap = ImmutableSnapshot {
            snapshot_id: format!("snap-{}", &Uuid::new_v4().simple().to_string()[..12]),
            label: label.into(),
            bucket,
            created_at: now,
            locked_until,
            created_by: created_by.into(),
            object_count,
            total_bytes,
            pinned_shard_count: pinned.len(),
            content_digest: blake3_hex(&digest_input),
            objects: filtered,
        };

        let mut guard = self.snapshots.write();
        guard.insert(snap.snapshot_id.clone(), snap.clone());
        self.persist(&guard)?;
        Ok(snap)
    }

    pub fn get(&self, snapshot_id: &str) -> Option<ImmutableSnapshot> {
        self.snapshots.read().get(snapshot_id).cloned()
    }

    pub fn list_summaries(&self) -> Vec<SnapshotSummary> {
        let mut out: Vec<SnapshotSummary> = self
            .snapshots
            .read()
            .values()
            .map(SnapshotSummary::from)
            .collect();
        out.sort_by(|a, b| b.created_at.cmp(&a.created_at));
        out
    }

    /// Return every shard hash pinned by ANY active immutable snapshot (GC must never delete these!).
    pub fn all_pinned_shard_hashes(&self) -> HashSet<String> {
        let guard = self.snapshots.read();
        let mut set = HashSet::new();
        for snap in guard.values() {
            set.extend(snap.pinned_shard_hashes());
        }
        set
    }

    /// Strictly refuses deletion while `now < locked_until` (true WORM ransomware resistance).
    pub fn delete_snapshot(&self, snapshot_id: &str) -> Result<()> {
        let mut guard = self.snapshots.write();
        let snap = guard.get(snapshot_id).ok_or_else(|| {
            S3FlyError::NoSuchKey(format!("snapshot '{snapshot_id}' not found"))
        })?;
        if snap.is_locked(Utc::now()) {
            return Err(S3FlyError::AccessDenied(format!(
                "immutable snapshot '{}' is WORM-locked until {}",
                snapshot_id,
                snap.locked_until.to_rfc3339()
            )));
        }
        guard.remove(snapshot_id);
        self.persist(&guard)?;
        Ok(())
    }
}

// =============================================================================
// 2. CAUSALLY STABLE GARBAGE COLLECTION TRACKER
// =============================================================================

/// Observed causal HLC watermark for a peer in the swarm.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PeerWatermark {
    pub peer_id: String,
    pub last_synced_hlc: HlcTimestamp,
    pub last_seen: DateTime<Utc>,
    pub is_dormant: bool,
}

/// Guarantees that orphan shards are ONLY reclaimed once every active or dormant peer within
/// `max_dormancy_grace_secs` has causally observed the deletion (`orphan_hlc <= stable_hlc`).
pub struct CausalGcTracker {
    peer_watermarks: RwLock<HashMap<String, PeerWatermark>>,
    /// Tracks when an unreferenced shard was first observed orphaned (`shard_hash -> HlcTimestamp`).
    orphan_hlcs: RwLock<HashMap<String, HlcTimestamp>>,
    max_dormancy_grace_secs: i64,
}

impl Default for CausalGcTracker {
    fn default() -> Self {
        Self::new(7 * 86_400) // 7-day offline laptop dormancy grace window by default
    }
}

impl CausalGcTracker {
    pub fn new(max_dormancy_grace_secs: i64) -> Self {
        Self {
            peer_watermarks: RwLock::new(HashMap::new()),
            orphan_hlcs: RwLock::new(HashMap::new()),
            max_dormancy_grace_secs: max_dormancy_grace_secs.max(60),
        }
    }

    /// Record that `peer_id` has synchronized all catalog events up through `hlc`.
    pub fn record_peer_watermark(&self, peer_id: impl Into<String>, hlc: HlcTimestamp, is_dormant: bool) {
        let id = peer_id.into();
        let mut guard = self.peer_watermarks.write();
        guard.insert(
            id.clone(),
            PeerWatermark {
                peer_id: id,
                last_synced_hlc: hlc,
                last_seen: Utc::now(),
                is_dormant,
            },
        );
    }

    /// Compute the global causally stable HLC watermark: the minimum `last_synced_hlc` across all
    /// peers seen within `max_dormancy_grace_secs`. Returns `None` if no peers are registered yet.
    pub fn causal_stable_hlc(&self, now: DateTime<Utc>) -> Option<HlcTimestamp> {
        let cutoff = now - Duration::seconds(self.max_dormancy_grace_secs);
        self.peer_watermarks
            .read()
            .values()
            .filter(|w| w.last_seen >= cutoff)
            .map(|w| w.last_synced_hlc.clone())
            .min()
    }

    /// Filter a set of currently unreferenced on-disk shards and return ONLY those safe to reclaim
    /// without violating causal safety for temporarily offline/dormant peers.
    pub fn filter_causally_safe_orphans(
        &self,
        disk_hashes: &[String],
        live_and_pinned_hashes: &HashSet<String>,
        current_hlc: &HlcTimestamp,
        now: DateTime<Utc>,
    ) -> (HashSet<String>, usize) {
        let stable = self.causal_stable_hlc(now);
        let mut orphan_map = self.orphan_hlcs.write();
        // Remove any shard that became live again (e.g. snapshot restore or offline peer merge!)
        orphan_map.retain(|h, _| !live_and_pinned_hashes.contains(h));

        let mut protected_set = live_and_pinned_hashes.clone();
        let mut deferred_for_offline_peers = 0usize;

        for h in disk_hashes {
            if live_and_pinned_hashes.contains(h) {
                continue;
            }
            let orphan_hlc = orphan_map
                .entry(h.clone())
                .or_insert_with(|| current_hlc.clone())
                .clone();

            if let Some(ref stable_hlc) = stable {
                if &orphan_hlc > stable_hlc {
                    // At least one offline/dormant peer has NOT yet synced past this deletion -> PROTECT!
                    protected_set.insert(h.clone());
                    deferred_for_offline_peers += 1;
                }
            }
        }

        (protected_set, deferred_for_offline_peers)
    }

    pub fn peer_watermarks(&self) -> Vec<PeerWatermark> {
        self.peer_watermarks.read().values().cloned().collect()
    }
}

// =============================================================================
// 3. VAULT-SCOPED FASTCDC DEDUPLICATION INDEX
// =============================================================================

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct DedupStats {
    pub unique_chunks: usize,
    pub total_chunk_references: u64,
    pub dedup_hits: u64,
    pub dedup_saved_bytes: u64,
    pub compression_saved_bytes: u64,
    pub logical_bytes_processed: u64,
    pub effective_savings_percent: f64,
}

#[derive(Debug, Clone, Default)]
struct ChunkMeta {
    ref_count: u64,
}

/// Per-vault-scope FastCDC deduplication chunk refcount tracker.
/// Strictly partitions chunk namespaces by `vault_scope` so unauthorized vaults never interact.
#[derive(Default)]
pub struct VaultDedupIndex {
    scopes: RwLock<HashMap<String, HashMap<String, ChunkMeta>>>,
    dedup_hits: RwLock<u64>,
    dedup_saved_bytes: RwLock<u64>,
    compression_saved_bytes: RwLock<u64>,
    logical_bytes: RwLock<u64>,
}

impl VaultDedupIndex {
    pub fn new() -> Self {
        Self::default()
    }

    pub fn known_chunks(&self, vault_scope: &str) -> HashSet<String> {
        self.scopes
            .read()
            .get(vault_scope)
            .map(|m| m.keys().cloned().collect())
            .unwrap_or_default()
    }

    pub fn record_object_dedup(
        &self,
        vault_scope: &str,
        chunks: &[s3_fly_core::dedup::CdcChunkRef],
        logical_bytes: u64,
        compression_saved: u64,
    ) {
        let mut scopes = self.scopes.write();
        let table = scopes.entry(vault_scope.to_string()).or_default();
        let mut hits = 0u64;
        let mut saved = 0u64;
        for c in chunks {
            let entry = table.entry(c.chunk_id.clone()).or_insert(ChunkMeta {
                ref_count: 0,
            });
            if entry.ref_count > 0 {
                hits += 1;
                saved += c.length as u64;
            }
            entry.ref_count += 1;
        }
        *self.dedup_hits.write() += hits;
        *self.dedup_saved_bytes.write() += saved;
        *self.compression_saved_bytes.write() += compression_saved;
        *self.logical_bytes.write() += logical_bytes;
    }

    pub fn stats(&self) -> DedupStats {
        let scopes = self.scopes.read();
        let mut unique_chunks = 0usize;
        let mut total_refs = 0u64;
        for table in scopes.values() {
            unique_chunks += table.len();
            for m in table.values() {
                total_refs += m.ref_count;
            }
        }
        let dedup_saved = *self.dedup_saved_bytes.read();
        let comp_saved = *self.compression_saved_bytes.read();
        let logical = *self.logical_bytes.read();
        let total_saved = dedup_saved + comp_saved;
        let pct = if logical == 0 {
            0.0
        } else {
            ((total_saved as f64 / logical as f64) * 100.0).clamp(0.0, 99.9)
        };
        DedupStats {
            unique_chunks,
            total_chunk_references: total_refs,
            dedup_hits: *self.dedup_hits.read(),
            dedup_saved_bytes: dedup_saved,
            compression_saved_bytes: comp_saved,
            logical_bytes_processed: logical,
            effective_savings_percent: pct,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn immutable_snapshot_blocks_worm_delete_and_pins_shards() {
        let dir = std::env::temp_dir().join(format!("s3-hive-snap-{}", Uuid::new_v4()));
        let store = SnapshotStore::open(&dir).unwrap();

        let mut objs = BTreeMap::new();
        let mut bucket_map = BTreeMap::new();
        let meta = ObjectMetadata {
            bucket: "family".into(),
            key: "photos/wedding.jpg".into(),
            version_id: "v1".into(),
            revision_id: Uuid::new_v4().to_string(),
            encryption_version_id: Some("v1".into()),
            is_delete_marker: false,
            is_latest: true,
            size: 1024,
            etag: "\"abc\"".into(),
            content_type: "image/jpeg".into(),
            blake3_root: "root1".into(),
            user_metadata: BTreeMap::new(),
            tags: BTreeMap::new(),
            storage_class: "STANDARD".into(),
            encrypted: true,
            sse_nonce: None,
            created_at: Utc::now(),
            erasure_profile: s3_fly_core::ErasureProfile::eleven_nines(),
            encoded_payload_len: 1024,
            shards: vec![s3_fly_core::ShardDescriptor {
                index: 0,
                is_parity: false,
                blake3_hash: "shard-pinned-123".into(),
                size: 512,
                assigned_nodes: vec!["mac-1".into()],
            }],
            stripes: Vec::new(),
            hlc: HlcTimestamp::default(),
            key_epoch: 1,
            access_count: 0,
            last_accessed: Utc::now(),
            storage_scope: s3_fly_core::StorageVisibility::Common,
            uploaded_by_id: "queen".into(),
            uploaded_by_name: "Owner".into(),
            uploaded_from_device: String::new(),
            vault_owner_id: None,
            encrypted_key_b64: None,
            encrypted_key_nonce: None,
            redundancy_strategy: None,
            object_class: None,
            compression: s3_fly_core::CompressionCodec::None,
            original_uncompressed_size: 1024,
            dedup_chunks: Vec::new(),
            manifest_signature_hex: None,
            manifest_signer_pubkey_hex: None,
            write_count: 1,
        };
        bucket_map.insert("photos/wedding.jpg".into(), meta);
        objs.insert("family".into(), bucket_map);

        let snap = store
            .create_snapshot("Pre-Upgrade Backup", Some("family".into()), 30, "mac-1", objs)
            .unwrap();
        assert!(snap.is_locked(Utc::now()));
        assert!(store.all_pinned_shard_hashes().contains("shard-pinned-123"));
        // Ransomware attempting to delete locked snapshot MUST be denied!
        assert!(store.delete_snapshot(&snap.snapshot_id).is_err());

        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn causal_gc_defers_deletion_until_offline_peer_watermark_advances() {
        let tracker = CausalGcTracker::new(86_400);
        let now = Utc::now();

        let hlc_t1 = HlcTimestamp { physical_ms: 1000, logical: 0, node_id: "a".into() };
        let hlc_t2 = HlcTimestamp { physical_ms: 2000, logical: 0, node_id: "a".into() };
        let hlc_t3 = HlcTimestamp { physical_ms: 3000, logical: 0, node_id: "a".into() };

        // Peer "laptop" is dormant and only synced up to t1; "nas" synced to t3
        tracker.record_peer_watermark("laptop", hlc_t1, true);
        tracker.record_peer_watermark("nas", hlc_t3.clone(), false);

        // Orphan deleted at t2 > stable watermark (t1) -> MUST BE PROTECTED!
        let disk = vec!["orphan-hash".to_string()];
        let live = HashSet::new();
        let (protected, deferred) =
            tracker.filter_causally_safe_orphans(&disk, &live, &hlc_t2, now);
        assert_eq!(deferred, 1);
        assert!(protected.contains("orphan-hash"));

        // Laptop wakes up and syncs to t3 -> now stable watermark == t3 >= t2 -> SAFE TO RECLAIM!
        tracker.record_peer_watermark("laptop", hlc_t3, false);
        let (protected2, deferred2) =
            tracker.filter_causally_safe_orphans(&disk, &live, &hlc_t2, now);
        assert_eq!(deferred2, 0);
        assert!(!protected2.contains("orphan-hash"));
    }
}
