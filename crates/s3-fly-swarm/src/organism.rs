use crate::groups::{
    GroupOverview, GroupRegistry, GroupTorrentInspection, TorrentHandshakeReq,
    TorrentHandshakeResp, TorrentSyncMsg,
};
use crate::latency::{LatencyStats, LatencyTracker};
use crate::lpd::{self, LpdBeacon};
use crate::p2p::{detect_lan_ip, IrohP2pNode, P2pRequest, P2pResponse};
use crate::peer::{PeerBackend, PeerHandle};
use bytes::Bytes;
use chrono::Utc;
use dashmap::DashMap;
use futures::stream::{FuturesUnordered, StreamExt};
use parking_lot::RwLock;
use reqwest::Client;
use s3_fly_core::crypto::{blake3_hex, md5_etag, PersonalVaultKey, SigV4Credentials, SseKey};
use s3_fly_core::durability::{compute_durability_report, DurabilityReport};
use s3_fly_core::erasure;
use s3_fly_core::placement::{rank_peers_for_read, select_placement_nodes};
use s3_fly_core::{
    rarest_first_pieces, BucketConfig, CorsRule, DeviceClass, DeviceProfile, EncryptionConfig,
    ErasureProfile, GroupDevice, GroupMagnet, HiveRole, LifecycleRule, MultipartPart,
    MultipartUpload, NodeId, NodeInfo, NodeState, ObjectMetadata, OrganismEvent, OrganismEventKind,
    PollinatorPass, Result, S3FlyError, ShardDescriptor, StorageVisibility, SwarmGroup,
    VersioningState, ViewerContext,
};
use s3_fly_cortex::{AiCortex, CortexDecision, CortexStatus, OrganismMetrics};
use s3_fly_immune::{ImmuneStatus, ImmuneSystem};
use s3_fly_storage::{
    CacheStats, CatalogSnapshot, DiskShardStore, HotCache, ListObjectsResult, MetadataStore,
};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, VecDeque};
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::Arc;
use std::time::{Duration, Instant};
use tokio::task::JoinHandle;
use uuid::Uuid;

/// Payload exchanged between nodes during SWIM gossip ticks.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct GossipMessage {
    pub sender: NodeInfo,
    pub peers: Vec<NodeInfo>,
    pub catalog: CatalogSnapshot,
}

/// Complete live telemetry snapshot of the S3-Fly organism (for `/_fly/status` & Desktop App).
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct OrganismStatus {
    pub local_node_id: NodeId,
    pub bind_addr: String,
    pub alive_nodes: usize,
    pub suspect_nodes: usize,
    pub dead_nodes: usize,
    pub quarantined_nodes: usize,
    pub total_nodes: usize,
    pub bucket_count: usize,
    pub object_count: usize,
    pub total_logical_bytes: u64,
    pub total_shards_stored: usize,
    pub degraded_shards: usize,
    pub total_heals: u64,
    pub viral_mitosis_clones: u64,
    pub total_youth_migrations: u64,
    pub aging_nodes: usize,
    pub durability: DurabilityReport,
    pub latency: LatencyStats,
    pub cache: CacheStats,
    pub immune: ImmuneStatus,
    pub cortex: CortexStatus,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct YouthMigrationReport {
    pub aging_nodes_scanned: usize,
    pub youth_targets_available: usize,
    pub shards_migrated: usize,
    pub bytes_migrated: u64,
    pub migrations: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct HealReport {
    pub objects_scanned: usize,
    pub shards_checked: usize,
    pub bit_rot_found: usize,
    pub shards_healed: usize,
    pub unrecoverable_objects: usize,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BitRotInjectionResult {
    pub injected: bool,
    pub node_id: Option<NodeId>,
    pub shard_hash: Option<String>,
    pub object_key: Option<String>,
}

/// Zero-Knowledge Personal Vault identity & recovery phrase info (stored locally on this Mac only).
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct VaultInfo {
    pub owner_id: String,
    pub recovery_phrase: String,
}

/// Live NAT-traversing Internet P2P (`iroh`) + LAN Web UI connectivity info.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct P2pStatus {
    pub iroh_online: bool,
    pub iroh_node_id: Option<String>,
    pub transport_mode: String,
    pub local_endpoint_url: String,
    pub lan_endpoint_url: String,
    pub web_ui_url: String,
    pub lan_web_ui_url: String,
    pub vault_owner_id: String,
}

/// The central living S3-Fly Organism managing:
/// - Erasure-coded Reed-Solomon shard distribution across a dynamic peer mesh
/// - NAT-traversing Internet P2P QUIC + N0 DERP relay + UDP hole-punching (`iroh`)
/// - Per-space `Common`, `PrivateVault` (Zero-Knowledge), and `LocalOnly` storage durability tiers
/// - Hedged speculative quorum reads + L1 hot cache for ultra-low tail latency
/// - Macrophage self-healing & continuous BLAKE3 bit-rot scrubbing
/// - Viral Mitosis (hot-key cloning onto extra edge peers)
/// - Adaptive Immune System (Byzantine quarantine, T-cell throttling, ransomware shield)
/// - Neuro-Endocrine AI Cortex (online UCB1 + evolutionary homeostasis loop)
pub struct HiveOrganism {
    pub local_node_id: NodeId,
    pub bind_addr: String,
    pub data_dir: PathBuf,
    pub metadata: Arc<MetadataStore>,
    pub groups: Arc<GroupRegistry>,
    pub cache: Arc<HotCache>,
    pub immune: Arc<ImmuneSystem>,
    pub cortex: Arc<AiCortex>,
    pub sse_key: SseKey,
    pub creds: SigV4Credentials,
    pub http_client: Client,

    personal_vault: RwLock<PersonalVaultKey>,
    bee_display_name: RwLock<String>,
    pollinator_passes: RwLock<BTreeMap<String, PollinatorPass>>,
    iroh_p2p: RwLock<Option<Arc<IrohP2pNode>>>,
    lan_endpoint: RwLock<String>,
    peers: DashMap<NodeId, PeerHandle>,
    events: RwLock<VecDeque<OrganismEvent>>,
    latency: LatencyTracker,
    total_heals: AtomicU64,
    viral_mitosis_clones: AtomicU64,
    total_youth_migrations: AtomicU64,
}

impl HiveOrganism {
    /// Boot an S3-Fly node. Set `virtual_peers = 9` to spin up a full 10-host on-disk
    /// 11-nines `RS(6, 4)` hive immediately on one machine (or `0` for pure multi-host clusters).
    pub fn boot(
        data_dir: impl AsRef<Path>,
        node_id: impl Into<String>,
        bind_addr: impl Into<String>,
        zone: impl Into<String>,
        virtual_peers: usize,
        cluster_secret: &str,
        creds: SigV4Credentials,
    ) -> Result<Arc<Self>> {
        let data_dir = data_dir.as_ref().to_path_buf();
        let node_id = node_id.into();
        let bind_addr = bind_addr.into();
        let zone = zone.into();

        std::fs::create_dir_all(&data_dir)?;
        let metadata = Arc::new(MetadataStore::open(data_dir.join("catalog"))?);
        let groups = Arc::new(GroupRegistry::open(data_dir.join("groups"))?);
        let local_store = DiskShardStore::open(data_dir.join("nodes").join(&node_id))?;
        let personal_vault = load_or_create_personal_vault(&data_dir.join("vault.phrase"));
        let bee_display_name = load_or_create_bee_name(&data_dir.join("bee_identity.txt"));
        let pollinator_passes = load_pollinator_passes(&data_dir.join("pollinators.json"));

        let lan_endpoint = compute_lan_endpoint(&bind_addr);

        let cache = Arc::new(HotCache::new(64 * 1024 * 1024));
        let immune = Arc::new(ImmuneSystem::default());
        let cortex = Arc::new(AiCortex::default());
        let sse_key = SseKey::from_secret(cluster_secret);
        let http_client = Client::builder()
            .pool_max_idle_per_host(16)
            .connect_timeout(Duration::from_millis(1200))
            .timeout(Duration::from_secs(5))
            .build()
            .map_err(|e| S3FlyError::Internal(format!("http client init failed: {e}")))?;

        let peers = DashMap::new();
        let mut local_info = NodeInfo::new(node_id.clone(), bind_addr.clone(), zone);
        local_info.device_profile = DeviceProfile::detect_local();
        if let Ok(stats) = local_store.stats() {
            local_info.shard_count = stats.shard_count;
            local_info.bytes_stored = stats.total_bytes;
        }
        peers.insert(
            node_id.clone(),
            PeerHandle {
                info: local_info,
                backend: PeerBackend::Local(local_store),
            },
        );

        let org = Arc::new(Self {
            local_node_id: node_id.clone(),
            bind_addr,
            data_dir: data_dir.clone(),
            metadata,
            groups,
            cache,
            immune,
            cortex,
            sse_key,
            creds,
            http_client,
            personal_vault: RwLock::new(personal_vault),
            bee_display_name: RwLock::new(bee_display_name),
            pollinator_passes: RwLock::new(pollinator_passes),
            iroh_p2p: RwLock::new(None),
            lan_endpoint: RwLock::new(lan_endpoint),
            peers,
            events: RwLock::new(VecDeque::with_capacity(128)),
            latency: LatencyTracker::default(),
            total_heals: AtomicU64::new(0),
            viral_mitosis_clones: AtomicU64::new(0),
            total_youth_migrations: AtomicU64::new(0),
        });

        org.emit_event(
            OrganismEventKind::NodeJoined,
            &node_id,
            format!("Primary host {node_id} hatched into S3-Hive"),
        );

        // Optionally spawn isolated virtual peer hosts with realistic family/friend device
        // classes & ages so Device-Aware Weightage & Youth Migration work right out of the box!
        let zones = ["az-alpha", "az-beta", "az-gamma", "az-delta", "az-epsilon"];
        let fleet_profiles = [
            (DeviceClass::MacDesktop, "Mac Studio M4", 0.4),
            (DeviceClass::MacLaptop, "MacBook Pro M3", 0.9),
            (DeviceClass::Phone, "iPhone 16 Pro", 0.5),
            (DeviceClass::LinuxServerNas, "Home NAS NVMe", 1.4),
            (DeviceClass::MacLaptop, "MacBook Air M3", 0.7),
            (DeviceClass::Phone, "iPhone 15", 1.6),
            (DeviceClass::MacDesktop, "Mac mini M2", 2.1),
            (DeviceClass::WindowsDesktop, "Family PC 2020", 5.8),
            (DeviceClass::MacLaptop, "MacBook Pro 2019", 6.5),
        ];
        for i in 1..=virtual_peers {
            let vid = format!("bee-host-{i:02}");
            let vzone = zones[i % zones.len()];
            let (cls, model, age) = fleet_profiles[(i - 1) % fleet_profiles.len()];
            let profile = DeviceProfile::preset(cls, model, age);
            org.add_typed_host(&vid, vzone, profile)?;
        }

        Ok(org)
    }

    /// Start the real NAT-traversing internet P2P QUIC endpoint (`iroh 1.6` + N0 DERP relays +
    /// Pkarr/DNS global discovery + UDP hole-punching) and spawn its accept loop.
    pub async fn start_iroh_p2p(self: &Arc<Self>) -> Result<String> {
        if let Some(existing) = self.iroh_p2p.read().clone() {
            return Ok(existing.node_id().to_string());
        }
        let node = IrohP2pNode::bind(&self.data_dir).await?;
        let id_str = node.node_id().to_string();
        *self.iroh_p2p.write() = Some(Arc::clone(&node));
        let _ = node.spawn_accept_loop(Arc::clone(self));

        // Stamp our persistent iroh EndpointId onto all local group device records
        let local_id = self.local_node_id.clone();
        for g in self.groups.list() {
            let id_clone = id_str.clone();
            let lid = local_id.clone();
            let _ = self.groups.update(&g.id, move |grp| {
                if let Some(dev) = grp.devices.get_mut(&lid) {
                    dev.iroh_node_id = Some(id_clone);
                    dev.transport = "iroh-quic".to_string();
                }
            });
        }

        self.emit_event(
            OrganismEventKind::NodeJoined,
            &self.local_node_id,
            format!(
                "Internet P2P QUIC online (iroh {}..) — NAT hole-punching & DERP relay active",
                &id_str[..12.min(id_str.len())]
            ),
        );
        Ok(id_str)
    }

    pub fn iroh_node_id(&self) -> Option<String> {
        self.iroh_p2p.read().as_ref().map(|n| n.node_id().to_string())
    }

    pub fn vault_owner_id(&self) -> String {
        self.personal_vault.read().owner_id().to_string()
    }

    pub fn vault_info(&self) -> VaultInfo {
        let v = self.personal_vault.read();
        VaultInfo {
            owner_id: v.owner_id().to_string(),
            recovery_phrase: v.recovery_phrase().to_string(),
        }
    }

    /// Restore a Personal Vault on a new Mac using your 8-word recovery phrase!
    /// Immediately unlocks any zero-knowledge Private Vault spaces synced from your Swarm Group.
    pub fn recover_vault(&self, phrase: &str) -> Result<VaultInfo> {
        let trimmed = phrase.trim();
        if trimmed.len() < 8 {
            return Err(S3FlyError::InvalidArgument(
                "recovery phrase must be at least 8 characters".into(),
            ));
        }
        let next = PersonalVaultKey::from_recovery_phrase(trimmed);
        let phrase_path = self.data_dir.join("vault.phrase");
        let _ = std::fs::write(&phrase_path, next.recovery_phrase());
        let info = VaultInfo {
            owner_id: next.owner_id().to_string(),
            recovery_phrase: next.recovery_phrase().to_string(),
        };
        *self.personal_vault.write() = next;
        self.cache.invalidate_prefix("");
        self.emit_event(
            OrganismEventKind::NodeRevived,
            &self.local_node_id,
            format!(
                "Personal Zero-Knowledge Vault key restored (owner {})",
                info.owner_id
            ),
        );
        Ok(info)
    }

    pub fn p2p_status(&self) -> P2pStatus {
        let iroh_id = self.iroh_node_id();
        let local_ep = self.endpoint_url();
        let lan_ep = self.lan_endpoint.read().clone();
        P2pStatus {
            iroh_online: iroh_id.is_some(),
            transport_mode: if iroh_id.is_some() {
                "iroh QUIC + N0 Relay + LAN Discovery".to_string()
            } else {
                "LAN HTTP + UDP Multicast".to_string()
            },
            iroh_node_id: iroh_id,
            web_ui_url: format!("{}/ui", local_ep.trim_end_matches('/')),
            lan_web_ui_url: format!("{}/ui", lan_ep.trim_end_matches('/')),
            local_endpoint_url: local_ep,
            lan_endpoint_url: lan_ep,
            vault_owner_id: self.vault_owner_id(),
        }
    }

    /// Resolve an object's human-readable key: for your own Private Vault objects synced from
    /// another Mac (where `meta.key` is opaque `vault/<hex>.enc`), transparently decrypts
    /// `encrypted_key_b64` using your local `PersonalVaultKey`!
    pub fn resolve_readable_key(&self, bucket: &str, meta: &ObjectMetadata) -> String {
        if let (Some(ct_b64), Some(nonce)) = (&meta.encrypted_key_b64, &meta.encrypted_key_nonce) {
            let vault = self.personal_vault.read();
            if meta.vault_owner_id.as_deref() == Some(vault.owner_id()) {
                if let Ok(plain) = vault.decrypt_key(bucket, ct_b64, nonce) {
                    return plain;
                }
            }
        }
        meta.key.clone()
    }

    pub fn emit_event(&self, kind: OrganismEventKind, source: &str, message: impl Into<String>) {
        let mut guard = self.events.write();
        if guard.len() >= 120 {
            guard.pop_front();
        }
        guard.push_back(OrganismEvent {
            id: Uuid::new_v4().to_string(),
            timestamp: Utc::now(),
            kind,
            source_node: source.to_string(),
            message: message.into(),
        });
    }

    pub fn recent_events(&self) -> Vec<OrganismEvent> {
        self.events.read().iter().rev().cloned().collect()
    }

    /// Hot-add an isolated local/virtual host disk into the hive ("just add hosts").
    pub fn add_virtual_host(&self, node_id: &str, zone: &str) -> Result<NodeInfo> {
        self.add_typed_host(
            node_id,
            zone,
            DeviceProfile::preset(DeviceClass::MacLaptop, "MacBook Pro (New)", 0.3),
        )
    }

    /// Hot-add a device with explicit hardware class, model & age for Device-Aware Weighted Replication.
    pub fn add_typed_host(
        &self,
        node_id: &str,
        zone: &str,
        profile: DeviceProfile,
    ) -> Result<NodeInfo> {
        let store = DiskShardStore::open(self.data_dir.join("nodes").join(node_id))?;
        let mut info = NodeInfo::new(node_id, format!("local://{node_id}"), zone);
        info.is_virtual = true;
        info.ewma_rtt_ms = 0.4 + (self.peers.len() as f64 * 0.15);
        info.device_profile = profile;
        if let Ok(stats) = store.stats() {
            info.shard_count = stats.shard_count;
            info.bytes_stored = stats.total_bytes;
        }
        self.peers.insert(
            node_id.to_string(),
            PeerHandle {
                info: info.clone(),
                backend: PeerBackend::Local(store),
            },
        );
        self.emit_event(
            OrganismEventKind::NodeJoined,
            node_id,
            format!(
                "{} '{}' ({}, {:.1}yr, weight {:.0}%) joined hive ({zone})",
                info.device_profile.device_class.icon(),
                info.device_profile.model_name,
                info.device_profile.device_class.label(),
                info.device_profile.age_years,
                info.device_profile.health_weight() * 100.0
            ),
        );
        Ok(info)
    }

    /// Update a host's hardware class or age (e.g. simulate aging hardware to test Youth Migration).
    pub fn update_host_profile(&self, node_id: &str, profile: DeviceProfile) -> Result<NodeInfo> {
        let mut entry = self
            .peers
            .get_mut(node_id)
            .ok_or_else(|| S3FlyError::InvalidArgument(format!("unknown host '{node_id}'")))?;
        entry.info.device_profile = profile;
        Ok(entry.info.clone())
    }

    // -------------------------------------------------------------------------
    // Colony Bee Identity & Pollinator Guest Passes
    // -------------------------------------------------------------------------

    /// Local Queen Bee (owner) identity holding the local Personal Vault key.
    pub fn local_viewer(&self) -> ViewerContext {
        let vid = self.vault_owner_id();
        let short = &vid[..6.min(vid.len())];
        ViewerContext {
            bee_id: format!("bee-{short}"),
            display_name: self.bee_display_name.read().clone(),
            role: HiveRole::QueenOwner,
            vault_owner_id: Some(vid),
            pass_id: None,
            allowed_buckets: Vec::new(),
            can_upload_common: true,
        }
    }

    /// Update the local Bee owner's display name (shown on uploaded files).
    pub fn set_local_bee_name(&self, name: &str) -> Result<ViewerContext> {
        let clean = name.trim();
        if clean.is_empty() {
            return Err(S3FlyError::InvalidArgument(
                "display name cannot be empty".into(),
            ));
        }
        *self.bee_display_name.write() = clean.to_string();
        let _ = std::fs::write(self.data_dir.join("bee_identity.txt"), clean);
        Ok(self.local_viewer())
    }

    /// Resolve a visitor's **Pollinator Pass** (`pol-...`) into a strictly scoped `ViewerContext`.
    /// Returns `None` if unknown, revoked, or expired.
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
    }

    /// Mint a revocable **Pollinator Pass** for a visiting friend/family member so they can
    /// browse/share Common spaces without ever seeing Private Vault or Local files.
    pub fn issue_pollinator_pass(
        &self,
        guest_name: &str,
        allowed_buckets: Vec<String>,
        can_upload_common: bool,
        expires_hours: Option<u64>,
    ) -> Result<PollinatorPass> {
        let clean = guest_name.trim();
        if clean.is_empty() {
            return Err(S3FlyError::InvalidArgument(
                "guest name cannot be empty".into(),
            ));
        }
        let now = Utc::now();
        let token = Uuid::new_v4().to_string().replace('-', "");
        let pass_id = format!("pol-{}", &token[..10]);
        let expires_at = expires_hours
            .filter(|&h| h > 0)
            .map(|h| now + chrono::Duration::hours(h as i64));
        let owner = self.local_viewer();
        let pass = PollinatorPass {
            pass_id: pass_id.clone(),
            guest_name: clean.to_string(),
            issued_by: owner.bee_id,
            allowed_buckets,
            can_upload_common,
            created_at: now,
            expires_at,
            revoked: false,
        };
        {
            let mut guard = self.pollinator_passes.write();
            guard.insert(pass_id.clone(), pass.clone());
            save_pollinator_passes(&self.data_dir.join("pollinators.json"), &guard)?;
        }
        self.emit_event(
            OrganismEventKind::NodeJoined,
            &pass_id,
            format!("Issued Pollinator Pass '{pass_id}' for guest '{clean}' (Common spaces only)"),
        );
        Ok(pass)
    }

    pub fn list_pollinator_passes(&self) -> Vec<PollinatorPass> {
        let mut passes: Vec<PollinatorPass> =
            self.pollinator_passes.read().values().cloned().collect();
        passes.sort_by(|a, b| b.created_at.cmp(&a.created_at));
        passes
    }

    pub fn revoke_pollinator_pass(&self, pass_id: &str) -> Result<PollinatorPass> {
        let mut guard = self.pollinator_passes.write();
        let pass = guard
            .get_mut(pass_id)
            .ok_or_else(|| S3FlyError::NoSuchKey(format!("pollinator pass '{pass_id}' not found")))?;
        pass.revoked = true;
        let out = pass.clone();
        save_pollinator_passes(&self.data_dir.join("pollinators.json"), &guard)?;
        self.emit_event(
            OrganismEventKind::ImmuneThrottle,
            pass_id,
            format!("Revoked Pollinator Pass '{pass_id}' ({})", out.guest_name),
        );
        Ok(out)
    }

    /// Override the advertised URL for this container/host (e.g. `http://hive-node-1:9000` in Docker).
    pub fn set_advertise_addr(&self, advertise_url: &str) {
        let clean = if advertise_url.starts_with("http://") || advertise_url.starts_with("https://") {
            advertise_url.trim_end_matches('/').to_string()
        } else {
            format!("http://{}", advertise_url.trim_end_matches('/'))
        };
        *self.lan_endpoint.write() = clean.clone();
        if let Some(mut entry) = self.peers.get_mut(&self.local_node_id) {
            entry.info.addr = clean;
        }
    }

    /// Configure the local node's DeviceProfile explicitly (e.g. from CLI flags in Docker clusters).
    pub fn set_local_device_profile(&self, profile: DeviceProfile) {
        if let Some(mut entry) = self.peers.get_mut(&self.local_node_id) {
            entry.info.device_profile = profile;
        }
    }

    /// Hot-add a real remote host over HTTP (`http://host:port`) into the live hive mesh.
    pub fn join_remote_peer(&self, node_id: &str, addr: &str, zone: &str) -> NodeInfo {
        let base_url = if addr.starts_with("http://") || addr.starts_with("https://") {
            addr.to_string()
        } else {
            format!("http://{addr}")
        };
        let info = NodeInfo::new(node_id, base_url.clone(), zone);
        self.peers.insert(
            node_id.to_string(),
            PeerHandle {
                info: info.clone(),
                backend: PeerBackend::Remote {
                    base_url,
                    client: self.http_client.clone(),
                },
            },
        );
        self.emit_event(
            OrganismEventKind::NodeJoined,
            node_id,
            format!("Remote host {node_id} ({addr}) assimilated into hive ({zone})"),
        );
        info
    }

    pub fn local_shard_store(&self) -> Option<DiskShardStore> {
        self.peers.get(&self.local_node_id).and_then(|p| match &p.backend {
            PeerBackend::Local(s) => Some(s.clone()),
            _ => None,
        })
    }

    pub fn list_nodes(&self) -> Vec<NodeInfo> {
        let mut list: Vec<NodeInfo> = self
            .peers
            .iter()
            .map(|entry| {
                let mut info = entry.value().info.clone();
                if let Some((count, bytes)) = entry.value().local_stats() {
                    info.shard_count = count;
                    info.bytes_stored = bytes;
                }
                info.trust_score = self.immune.trust_of(&info.id);
                if self.immune.is_quarantined(&info.id) && info.state != NodeState::Dead {
                    info.state = NodeState::Quarantined;
                }
                info
            })
            .collect();
        list.sort_by(|a, b| a.id.cmp(&b.id));
        list
    }

    /// Chaos control: kill a host in the hive to test availability & autonomous Macrophage healing.
    pub fn kill_node(&self, node_id: &str) -> Result<NodeInfo> {
        let mut entry = self
            .peers
            .get_mut(node_id)
            .ok_or_else(|| S3FlyError::InvalidArgument(format!("unknown host '{node_id}'")))?;
        entry.info.state = NodeState::Dead;
        entry.info.incarnation += 1;
        let info = entry.info.clone();
        drop(entry);
        self.emit_event(
            OrganismEventKind::NodeDead,
            node_id,
            format!("Host {node_id} went offline — Macrophages queued for shard regeneration"),
        );
        Ok(info)
    }

    /// Revive a dead or quarantined host back into the live hive.
    pub fn revive_node(&self, node_id: &str) -> Result<NodeInfo> {
        let mut entry = self
            .peers
            .get_mut(node_id)
            .ok_or_else(|| S3FlyError::InvalidArgument(format!("unknown host '{node_id}'")))?;
        entry.info.state = NodeState::Alive;
        entry.info.last_heartbeat = Utc::now();
        entry.info.incarnation += 1;
        entry.info.trust_score = 1.0;
        let info = entry.info.clone();
        drop(entry);
        self.immune.rehabilitate_node(node_id);
        self.emit_event(
            OrganismEventKind::NodeRevived,
            node_id,
            format!("Host {node_id} revived and rejoined active swarm routing"),
        );
        Ok(info)
    }

    /// Chaos control: corrupt a real on-disk shard in an alive host to prove BLAKE3 bit-rot
    /// immunity + Reed-Solomon reconstruction + Macrophage self-repair!
    pub fn inject_bit_rot(&self) -> Result<BitRotInjectionResult> {
        let live_objects = self.metadata.all_live_objects();
        for obj in live_objects {
            for shard in &obj.shards {
                for node_id in &shard.assigned_nodes {
                    if let Some(peer) = self.peers.get(node_id) {
                        if peer.info.state == NodeState::Alive
                            && peer.inject_bit_rot(&shard.blake3_hash).unwrap_or(false)
                        {
                            self.emit_event(
                                OrganismEventKind::BitRotDetected,
                                node_id,
                                format!(
                                    "Chaos bit-rot injected on {node_id} shard {}.. ({}/{})",
                                    &shard.blake3_hash[..8],
                                    obj.bucket,
                                    obj.key
                                ),
                            );
                            return Ok(BitRotInjectionResult {
                                injected: true,
                                node_id: Some(node_id.clone()),
                                shard_hash: Some(shard.blake3_hash.clone()),
                                object_key: Some(format!("{}/{}", obj.bucket, obj.key)),
                            });
                        }
                    }
                }
            }
        }
        Ok(BitRotInjectionResult {
            injected: false,
            node_id: None,
            shard_hash: None,
            object_key: None,
        })
    }

    // -------------------------------------------------------------------------
    // Bucket APIs (Per-Space Storage Visibility: Common / Private Vault / Local Only)
    // -------------------------------------------------------------------------

    pub fn create_bucket(&self, name: &str) -> Result<BucketConfig> {
        self.create_bucket_with_visibility(name, StorageVisibility::Common, None)
    }

    pub fn create_bucket_with_visibility(
        &self,
        name: &str,
        visibility: StorageVisibility,
        group_id: Option<&str>,
    ) -> Result<BucketConfig> {
        let profile = self.cortex.genome().recommended_profile;
        let vault_owner = if visibility.is_private_vault() {
            Some(self.vault_owner_id())
        } else {
            None
        };
        let resolved_group = if visibility.replicates_to_group() {
            group_id
                .map(String::from)
                .or_else(|| self.groups.list().first().map(|g| g.id.clone()))
        } else {
            None
        };
        let cfg = self.metadata.create_bucket_with_visibility(
            name,
            profile,
            visibility,
            resolved_group.clone(),
            vault_owner,
        )?;
        if let Some(gid) = resolved_group {
            let _ = self.groups.update(&gid, |g| {
                if !g.buckets.iter().any(|b| b == name) {
                    g.buckets.push(name.to_string());
                }
            });
            let _ = self.publish_group_metadata(&gid);
        }
        Ok(cfg)
    }

    pub fn set_bucket_visibility(
        &self,
        name: &str,
        visibility: StorageVisibility,
        group_id: Option<&str>,
    ) -> Result<BucketConfig> {
        let vault_owner = if visibility.is_private_vault() {
            Some(self.vault_owner_id())
        } else {
            None
        };
        let resolved_group = if visibility.replicates_to_group() {
            group_id
                .map(String::from)
                .or_else(|| self.groups.groups_for_bucket(name).into_iter().next())
                .or_else(|| self.groups.list().first().map(|g| g.id.clone()))
        } else {
            None
        };
        let cfg = self.metadata.set_bucket_visibility(
            name,
            visibility,
            resolved_group.clone(),
            vault_owner,
        )?;
        if let Some(gid) = resolved_group {
            let _ = self.groups.update(&gid, |g| {
                if !g.buckets.iter().any(|b| b == name) {
                    g.buckets.push(name.to_string());
                }
            });
            let _ = self.publish_group_metadata(&gid);
        } else {
            // Re-publish any group that used to include this bucket so LocalOnly removes it from torrent
            for gid in self.groups.groups_for_bucket(name) {
                let _ = self.publish_group_metadata(&gid);
            }
        }
        Ok(cfg)
    }

    pub fn delete_bucket(&self, name: &str) -> Result<()> {
        self.metadata.delete_bucket(name)
    }

    pub fn get_bucket(&self, name: &str) -> Result<BucketConfig> {
        self.metadata.get_bucket(name)
    }

    pub fn list_buckets(&self) -> Vec<BucketConfig> {
        self.metadata.list_buckets()
    }

    pub fn set_bucket_versioning(&self, name: &str, v: VersioningState) -> Result<()> {
        self.metadata.set_bucket_versioning(name, v)
    }

    pub fn set_bucket_encryption(&self, name: &str, e: EncryptionConfig) -> Result<()> {
        self.metadata.set_bucket_encryption(name, e)
    }

    pub fn set_bucket_lifecycle(&self, name: &str, rules: Vec<LifecycleRule>) -> Result<()> {
        self.metadata.set_bucket_lifecycle(name, rules)
    }

    pub fn set_bucket_tags(&self, name: &str, tags: BTreeMap<String, String>) -> Result<()> {
        self.metadata.set_bucket_tags(name, tags)
    }

    pub fn set_bucket_policy(&self, name: &str, policy: Option<String>) -> Result<()> {
        self.metadata.set_bucket_policy(name, policy)
    }

    pub fn set_bucket_cors(&self, name: &str, rules: Vec<CorsRule>) -> Result<()> {
        self.metadata.set_bucket_cors(name, rules)
    }

    // -------------------------------------------------------------------------
    // Core Data Plane: PUT (SSE-S3 + RS(k,m) + Parallel Swarm Scatter)
    // -------------------------------------------------------------------------

    pub async fn put_object(
        &self,
        bucket: &str,
        key: &str,
        data: Bytes,
        content_type: String,
        user_metadata: BTreeMap<String, String>,
        override_etag: Option<String>,
    ) -> Result<ObjectMetadata> {
        self.put_object_scoped(
            bucket,
            key,
            data,
            content_type,
            user_metadata,
            override_etag,
            None,
            None,
        )
        .await
    }

    /// Store an object in a specific storage lane (`Common`, `PrivateVault`, or `LocalOnly`)
    /// stamped with the uploader's Bee ID or Pollinator Pass ID.
    ///
    /// - `Common`: encrypted with Group Key, visible to all Colony Bees & Pollinators, synced to group.
    /// - `PrivateVault`: encrypted with uploader's Zero-Knowledge Personal Vault key, visible ONLY to
    ///   the uploader (never to Pollinators or other Bees!), yet RS shards replicate across group devices!
    /// - `LocalOnly`: encrypted locally, visible ONLY on this device, NEVER synced to remote peers!
    #[allow(clippy::too_many_arguments)]
    pub async fn put_object_scoped(
        &self,
        bucket: &str,
        key: &str,
        data: Bytes,
        content_type: String,
        user_metadata: BTreeMap<String, String>,
        override_etag: Option<String>,
        scope_override: Option<StorageVisibility>,
        viewer_opt: Option<&ViewerContext>,
    ) -> Result<ObjectMetadata> {
        let started = Instant::now();
        let bucket_cfg = self.metadata.get_bucket(bucket)?;
        let default_viewer = self.local_viewer();
        let viewer = viewer_opt.unwrap_or(&default_viewer);

        let effective_scope = scope_override.unwrap_or(bucket_cfg.visibility);

        // Enforce strict Pollinator permissions: guests may ONLY upload into allowed Common spaces!
        if viewer.role.is_pollinator() {
            if !viewer.can_upload_common {
                return Err(S3FlyError::AccessDenied(
                    "this Pollinator Pass has read-only access".into(),
                ));
            }
            if effective_scope != StorageVisibility::Common {
                return Err(S3FlyError::AccessDenied(
                    "Pollinator visitors can only upload into Common shared spaces".into(),
                ));
            }
            if !viewer.allowed_buckets.is_empty()
                && !viewer.allowed_buckets.iter().any(|b| b == bucket)
            {
                return Err(S3FlyError::AccessDenied(format!(
                    "this Pollinator Pass does not grant access to space '{bucket}'"
                )));
            }
        }

        let version_id = match bucket_cfg.versioning {
            VersioningState::Enabled => Uuid::new_v4().to_string(),
            _ => "null".to_string(),
        };

        let original_size = data.len() as u64;
        let profile = bucket_cfg.erasure_profile;

        // 1 & 2. Offload CPU-intensive MD5, AES-256-GCM encryption & Reed-Solomon RS(k,m)
        // encoding to Tokio's blocking thread pool so async workers & UI stay 100% responsive!
        let is_vault = effective_scope.is_private_vault();
        let enc_enabled = bucket_cfg.encryption.enabled || is_vault;
        let (vault_owner_id, encrypted_key_b64, encrypted_key_nonce) = if is_vault {
            let v = self.personal_vault.read();
            let (ek, en) = v.encrypt_key(bucket, key)?;
            (Some(v.owner_id().to_string()), Some(ek), Some(en))
        } else {
            (None, None, None)
        };
        let sse_key = self.sse_key_for_scope(bucket, effective_scope);
        let aad = format!("{bucket}/{key}/{version_id}");
        let data_for_cpu = data.clone();

        let (etag, encrypted, sse_nonce, encoded) = tokio::task::spawn_blocking(move || {
            let etag = override_etag.unwrap_or_else(|| md5_etag(&data_for_cpu));
            let (payload_to_encode, encrypted, sse_nonce) = if enc_enabled {
                let (ct, nonce) = sse_key.encrypt(aad.as_bytes(), &data_for_cpu)?;
                (ct, true, Some(nonce))
            } else {
                (data_for_cpu.to_vec(), false, None)
            };
            let encoded = erasure::encode(profile, &payload_to_encode)?;
            Ok::<_, S3FlyError>((etag, encrypted, sse_nonce, encoded))
        })
        .await
        .map_err(|e| S3FlyError::Internal(format!("encoding task failed: {e}")))??;

        // 3. Device-Aware HRW failure-domain placement across alive peers (higher weight for newer Macs/servers!)
        let all_nodes = self.list_nodes();
        let placement_key = format!("{bucket}/{key}#{version_id}");
        let selected = select_placement_nodes(&placement_key, &all_nodes, profile.total_shards());
        if selected.is_empty() {
            return Err(S3FlyError::QuorumUnavailable(
                "no alive hosts available in hive".into(),
            ));
        }

        // 4. Parallel scatter of all k+m shards across selected hosts
        let mut futs = FuturesUnordered::new();
        let mut shard_descriptors = vec![None; profile.total_shards()];

        for (idx, shard_bytes) in encoded.shards.into_iter().enumerate() {
            let target_node = &selected[idx % selected.len()];
            let node_id = target_node.id.clone();
            let hash = encoded.shard_hashes[idx].clone();
            let shard_len = shard_bytes.len();
            let peer = self
                .peers
                .get(&node_id)
                .map(|p| p.value().clone())
                .ok_or_else(|| S3FlyError::Internal(format!("missing peer handle {node_id}")))?;

            futs.push(tokio::spawn(async move {
                let res = peer.put_shard(&hash, &shard_bytes).await;
                (idx, node_id, hash, shard_len, res)
            }));
        }

        let mut successes = 0usize;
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
                    tracing::warn!("shard {idx} write to {node_id} failed: {e}");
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
                "write quorum failed: only {successes}/{} shards persisted",
                profile.data_shards
            )));
        }

        let now = Utc::now();
        let meta = ObjectMetadata {
            bucket: bucket.to_string(),
            key: key.to_string(),
            version_id: version_id.clone(),
            is_delete_marker: false,
            is_latest: true,
            size: original_size,
            etag,
            content_type,
            blake3_root: encoded.blake3_root,
            user_metadata,
            tags: BTreeMap::new(),
            storage_class: "STANDARD".to_string(),
            encrypted,
            sse_nonce,
            created_at: now,
            erasure_profile: profile,
            encoded_payload_len: encoded.original_len,
            shards: shard_descriptors.into_iter().flatten().collect(),
            access_count: 0,
            last_accessed: now,
            storage_scope: effective_scope,
            uploaded_by_id: viewer.bee_id.clone(),
            uploaded_by_name: viewer.display_name.clone(),
            vault_owner_id,
            encrypted_key_b64,
            encrypted_key_nonce,
        };

        let saved = self.metadata.put_object_meta(meta)?;
        // Warm L1 cache for objects <= 16 MiB so large uploads never thrash memory
        if data.len() <= 16 * 1024 * 1024 {
            let ckey = HotCache::make_key(bucket, key, &saved.version_id);
            self.cache.insert(ckey, data);
        }
        // Automatically update BitTorrent MetadataTorrent & push RS shards to connected group peers
        // ONLY for Common & PrivateVault objects (NEVER for LocalOnly!)
        if effective_scope.replicates_to_group() && bucket_cfg.visibility.replicates_to_group() {
            let shard_hashes: Vec<String> =
                saved.shards.iter().map(|s| s.blake3_hash.clone()).collect();
            for gid in self.groups.groups_for_bucket(bucket) {
                if let Ok(published) = self.publish_group_metadata(&gid) {
                    self.push_shards_and_sync_group(&published, &shard_hashes)
                        .await;
                }
            }
        }
        self.latency
            .record_write(started.elapsed().as_secs_f64() * 1000.0);
        Ok(saved)
    }

    // -------------------------------------------------------------------------
    // Core Data Plane: GET (L1 Cache + Hedged Speculative Quorum Read + Mitosis)
    // -------------------------------------------------------------------------

    pub async fn get_object(
        self: &Arc<Self>,
        bucket: &str,
        key: &str,
        version_id: Option<&str>,
    ) -> Result<(ObjectMetadata, Bytes)> {
        let viewer = self.local_viewer();
        self.get_object_for_viewer(bucket, key, version_id, &viewer)
            .await
    }

    pub async fn get_object_for_viewer(
        self: &Arc<Self>,
        bucket: &str,
        key: &str,
        version_id: Option<&str>,
        viewer: &ViewerContext,
    ) -> Result<(ObjectMetadata, Bytes)> {
        let started = Instant::now();
        let meta = self.metadata.get_object_meta(bucket, key, version_id)?;

        // Enforce strict identity & Zero-Knowledge Private Vault / Local boundary BEFORE reading cache or shards!
        if !viewer.can_view_object(&meta) {
            return Err(S3FlyError::AccessDenied(match meta.storage_scope {
                StorageVisibility::PrivateVault => {
                    "zero-knowledge private file — only visible & decryptable by its uploader"
                        .into()
                }
                StorageVisibility::LocalOnly => {
                    "local-only file — restricted to the host device owner".into()
                }
                StorageVisibility::Common => {
                    "this Pollinator Pass does not grant access to this space".into()
                }
            }));
        }

        let cache_key = HotCache::make_key(bucket, key, &meta.version_id);
        let hits = self
            .metadata
            .record_object_access(bucket, key, &meta.version_id);

        // Fast Path 1: L1 Hot Cache (microsecond latency!)
        if let Some(cached) = self.cache.get(&cache_key) {
            self.latency.record_read(started.elapsed().as_secs_f64() * 1000.0);
            self.maybe_trigger_viral_mitosis(&meta, hits).await;
            return Ok((meta, cached));
        }

        // Fast Path 2: Hedged Speculative Quorum Read across highest-pheromone peers!
        // Launch `k + h` shard fetches concurrently; reconstruct the instant ANY `k`
        // cryptographically BLAKE3-verified shards arrive!
        let profile = meta.erasure_profile;
        let genome = self.cortex.genome();
        let total_shards = meta.shards.len();
        let desired_fanout = (profile.data_shards + genome.hedged_read_fanout).min(total_shards);

        // Build ranked shard candidates (prefer shards hosted on lowest-RTT, highest-trust alive peers)
        let mut shard_candidates: Vec<(usize, String, PeerHandle, f64)> = Vec::new();
        for shard in &meta.shards {
            let mut best_peer: Option<(PeerHandle, f64)> = None;
            for nid in &shard.assigned_nodes {
                if let Some(p) = self.peers.get(nid) {
                    let info = &p.info;
                    let trust = self.immune.trust_of(&info.id);
                    if info.state == NodeState::Alive && !self.immune.is_quarantined(&info.id) {
                        let score = trust / (1.0 + info.ewma_rtt_ms / 10.0) * (0.4 + 0.6 * info.pheromone_score);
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

        // Launch initial hedged batch (`k + h` peers in parallel)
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
                // Cryptographic BLAKE3 verification catches silent bit-rot & Byzantine peers!
                if blake3_hex(&bytes) == expected_hash {
                    self.immune.record_valid_shard(&node_id);
                    self.update_peer_rtt(&node_id, rtt_ms, true);
                    if collected[idx].is_none() {
                        collected[idx] = Some(bytes);
                        valid_count += 1;
                    }
                    // Quorum reached — cut tail latency immediately without waiting for stragglers!
                    if valid_count >= profile.data_shards {
                        break;
                    }
                } else {
                    // Immune defense: slash peer trust, quarantine if repeat offender!
                    detected_corruption = true;
                    let (new_trust, quarantined) =
                        self.immune.record_corrupted_shard(&node_id, &expected_hash);
                    self.update_peer_trust(&node_id, new_trust, quarantined);
                    self.emit_event(
                        if quarantined {
                            OrganismEventKind::ByzantineQuarantine
                        } else {
                            OrganismEventKind::BitRotDetected
                        },
                        &node_id,
                        format!(
                            "Shard {}.. failed BLAKE3 on {node_id} (trust={new_trust:.2}); bypassing via RS quorum",
                            &expected_hash[..8]
                        ),
                    );
                }
            } else if let Ok((_, _, node_id, _)) = joined {
                self.update_peer_rtt(&node_id, 250.0, false);
            }

            // If we still need more valid shards, pull another backup peer from the ranked list!
            if valid_count < profile.data_shards && cursor < shard_candidates.len() {
                let (idx, hash, peer, _) = shard_candidates[cursor].clone();
                cursor += 1;
                in_flight.push(tokio::spawn(async move {
                    let res = peer.get_shard_raw(&hash).await;
                    (idx, hash, peer.info.id.clone(), res)
                }));
            }
        }

        let expected_hashes: Vec<String> = meta.shards.iter().map(|s| s.blake3_hash.clone()).collect();
        let encoded_len = meta.encoded_payload_len;
        let is_encrypted = meta.encrypted;
        let sse_nonce = meta.sse_nonce.clone();
        // Enforce Zero-Knowledge Private Vault ownership boundary on GET!
        if let Some(owner) = &meta.vault_owner_id {
            if owner != &self.vault_owner_id() {
                return Err(S3FlyError::AccessDenied(
                    "zero-knowledge private vault object — owned by another member's personal key"
                        .into(),
                ));
            }
        }
        let resolved_key = self.resolve_readable_key(&meta.bucket, &meta);
        let aad = format!("{}/{}/{}", meta.bucket, resolved_key, meta.version_id);
        let sse_key = self.sse_key_for_object(&meta);

        // Offload CPU-heavy RS reconstruction & AES-256-GCM decryption to blocking pool
        let plaintext = tokio::task::spawn_blocking(move || {
            let outcome = erasure::decode(
                profile,
                encoded_len,
                collected,
                Some(&expected_hashes),
            )?;
            if is_encrypted {
                let nonce = sse_nonce
                    .as_deref()
                    .ok_or_else(|| S3FlyError::Crypto("missing SSE nonce".into()))?;
                sse_key.decrypt(aad.as_bytes(), &outcome.data, nonce)
            } else {
                Ok(outcome.data)
            }
        })
        .await
        .map_err(|e| S3FlyError::Internal(format!("decode task failed: {e}")))??;

        let bytes = Bytes::from(plaintext);
        if bytes.len() <= 16 * 1024 * 1024 {
            self.cache.insert(cache_key, bytes.clone());
        }
        self.latency.record_read(started.elapsed().as_secs_f64() * 1000.0);

        // If corruption was caught mid-read, trigger background Macrophage tissue repair immediately!
        if detected_corruption {
            let org = Arc::clone(self);
            tokio::spawn(async move {
                let _ = org.heal_swarm().await;
            });
        }

        self.maybe_trigger_viral_mitosis(&meta, hits).await;
        Ok((meta, bytes))
    }

    pub async fn copy_object(
        self: &Arc<Self>,
        src_bucket: &str,
        src_key: &str,
        dst_bucket: &str,
        dst_key: &str,
    ) -> Result<ObjectMetadata> {
        let (src_meta, bytes) = self.get_object(src_bucket, src_key, None).await?;
        self.put_object(
            dst_bucket,
            dst_key,
            bytes,
            src_meta.content_type,
            src_meta.user_metadata,
            None,
        )
        .await
    }

    pub fn head_object(
        &self,
        bucket: &str,
        key: &str,
        version_id: Option<&str>,
    ) -> Result<ObjectMetadata> {
        self.metadata.get_object_meta(bucket, key, version_id)
    }

    pub fn delete_object(
        &self,
        bucket: &str,
        key: &str,
        version_id: Option<&str>,
        client_id: &str,
    ) -> Result<(bool, Option<String>)> {
        let shield_triggered = self.immune.evaluate_delete_burst(bucket, client_id);
        if shield_triggered {
            self.emit_event(
                OrganismEventKind::RansomwareShield,
                &self.local_node_id,
                format!(
                    "Ransomware mass-delete shield activated on bucket '{bucket}' for client {client_id} — preserving data via soft DeleteMarker"
                ),
            );
        }
        self.cache.invalidate_prefix(&format!("{bucket}/{key}#"));
        let res = self
            .metadata
            .delete_object(bucket, key, version_id, shield_triggered)?;
        for gid in self.groups.groups_for_bucket(bucket) {
            let _ = self.publish_group_metadata(&gid);
        }
        Ok(res)
    }

    pub fn list_objects_v2(
        &self,
        bucket: &str,
        prefix: &str,
        delimiter: Option<&str>,
        max_keys: usize,
        continuation_token: Option<&str>,
    ) -> Result<ListObjectsResult> {
        self.metadata
            .list_objects_v2(bucket, prefix, delimiter, max_keys, continuation_token)
    }

    pub fn list_object_versions(&self, bucket: &str, prefix: &str) -> Result<Vec<ObjectMetadata>> {
        self.metadata.list_object_versions(bucket, prefix)
    }

    pub fn set_object_tags(
        &self,
        bucket: &str,
        key: &str,
        version_id: Option<&str>,
        tags: BTreeMap<String, String>,
    ) -> Result<()> {
        self.metadata.set_object_tags(bucket, key, version_id, tags)
    }

    // -------------------------------------------------------------------------
    // Multipart Upload APIs
    // -------------------------------------------------------------------------

    pub fn create_multipart_upload(
        &self,
        bucket: &str,
        key: &str,
        content_type: String,
        user_metadata: BTreeMap<String, String>,
    ) -> Result<MultipartUpload> {
        self.metadata
            .create_multipart_upload(bucket, key, content_type, user_metadata)
    }

    pub fn upload_part(
        &self,
        upload_id: &str,
        part_number: u32,
        data: &[u8],
    ) -> Result<MultipartPart> {
        self.metadata.put_multipart_part(upload_id, part_number, data)
    }

    pub async fn complete_multipart_upload(
        &self,
        upload_id: &str,
        parts: &[(u32, String)],
    ) -> Result<ObjectMetadata> {
        let (upload, bytes, final_etag) = self.metadata.assemble_multipart_upload(upload_id, parts)?;
        self.put_object(
            &upload.bucket,
            &upload.key,
            Bytes::from(bytes),
            upload.content_type,
            upload.user_metadata,
            Some(final_etag),
        )
        .await
    }

    pub fn abort_multipart_upload(&self, upload_id: &str) -> Result<()> {
        self.metadata.abort_multipart_upload(upload_id)
    }

    pub fn list_multipart_uploads(&self, bucket: &str) -> Result<Vec<MultipartUpload>> {
        self.metadata.list_multipart_uploads(bucket)
    }

    pub fn get_multipart_upload(&self, upload_id: &str) -> Result<MultipartUpload> {
        self.metadata.get_multipart_upload(upload_id)
    }

    // -------------------------------------------------------------------------
    // Viral Mitosis: Hot-Key Edge Cloning
    // -------------------------------------------------------------------------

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
            let target_peer = self.peers.get(&target.id).map(|e| e.value().clone());
            if let Some(target_peer) = target_peer {
                if target_peer.put_shard(&shard.blake3_hash, &bytes).await.is_ok() {
                    let mut new_holders = shard.assigned_nodes.clone();
                    new_holders.push(target.id.clone());
                    let _ = self.metadata.update_object_shards(
                        &meta.bucket,
                        &meta.key,
                        &meta.version_id,
                        shard.index,
                        new_holders,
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

    // -------------------------------------------------------------------------
    // Macrophage Self-Healing & Continuous Bit-Rot Scrubber
    // -------------------------------------------------------------------------

    /// Scan all live objects, verify every shard's BLAKE3 digest & host liveness,
    /// reconstruct missing/corrupt shards via Reed-Solomon, and re-home them onto healthy hosts!
    pub async fn heal_swarm(&self) -> Result<HealReport> {
        let objects = self.metadata.all_live_objects();
        let all_nodes = self.list_nodes();
        let alive_nodes: Vec<NodeInfo> = all_nodes.into_iter().filter(|n| n.is_routable()).collect();

        let mut report = HealReport {
            objects_scanned: objects.len(),
            shards_checked: 0,
            bit_rot_found: 0,
            shards_healed: 0,
            unrecoverable_objects: 0,
        };

        for obj in objects {
            let total = obj.shards.len();
            if total == 0 {
                continue;
            }
            let mut slots: Vec<Option<Vec<u8>>> = vec![None; total];
            let mut needs_heal: Vec<(usize, Option<NodeId>)> = Vec::new();
            let mut claimed_hosts: std::collections::HashSet<String> =
                std::collections::HashSet::new();
            let expected_hashes: Vec<String> = obj.shards.iter().map(|s| s.blake3_hash.clone()).collect();

            for shard in &obj.shards {
                report.shards_checked += 1;
                let mut found_valid = false;
                let mut valid_host: Option<NodeId> = None;
                let mut bit_rot_host: Option<NodeId> = None;

                for nid in &shard.assigned_nodes {
                    let Some(peer) = self.peers.get(nid).map(|p| p.value().clone()) else {
                        continue;
                    };
                    if peer.info.state != NodeState::Alive || self.immune.is_quarantined(nid) {
                        continue;
                    }
                    match peer.get_shard_raw(&shard.blake3_hash).await {
                        Ok((Some(bytes), rtt)) => {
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
                        _ => {}
                    }
                }

                if !found_valid {
                    needs_heal.push((shard.index, bit_rot_host));
                } else if let Some(host_id) = valid_host {
                    // Anti-affinity check: if two shards of the same object were co-located onto
                    // the same host during an outage and another healthy failure domain is now online,
                    // re-home the duplicate shard onto the recovered host to restore full fault isolation!
                    if !claimed_hosts.insert(host_id) && alive_nodes.len() > claimed_hosts.len() {
                        needs_heal.push((shard.index, None));
                    }
                }
            }

            if needs_heal.is_empty() {
                continue;
            }

            match erasure::heal_shards(obj.erasure_profile, slots, &expected_hashes) {
                Ok((reconstructed, _)) => {
                    let mut used_in_obj: std::collections::HashSet<String> = obj
                        .shards
                        .iter()
                        .flat_map(|s| s.assigned_nodes.iter().cloned())
                        .collect();
                    for (idx, corrupt_host) in needs_heal {
                        let shard_hash = &expected_hashes[idx];
                        let bytes = &reconstructed[idx];

                        // If a live host had bit-rot and isn't quarantined, heal it in-place;
                        // otherwise re-home to an alive host not already holding other shards of this object.
                        let target_id = if let Some(cid) = corrupt_host {
                            if !self.immune.is_quarantined(&cid)
                                && self
                                    .peers
                                    .get(&cid)
                                    .map(|p| p.info.state == NodeState::Alive)
                                    .unwrap_or(false)
                            {
                                Some(cid)
                            } else {
                                None
                            }
                        } else {
                            None
                        }
                        .or_else(|| {
                            alive_nodes
                                .iter()
                                .find(|n| !used_in_obj.contains(&n.id))
                                .or_else(|| alive_nodes.get(idx % alive_nodes.len().max(1)))
                                .map(|n| n.id.clone())
                        });

                        if let Some(tid) = target_id {
                            let target_peer = self.peers.get(&tid).map(|p| p.value().clone());
                            if let Some(peer) = target_peer {
                                if peer.overwrite_healed_shard(shard_hash, bytes).await.is_ok() {
                                    let _ = self.metadata.update_object_shards(
                                        &obj.bucket,
                                        &obj.key,
                                        &obj.version_id,
                                        idx,
                                        vec![tid.clone()],
                                    );
                                    used_in_obj.insert(tid.clone());
                                    report.shards_healed += 1;
                                    self.total_heals.fetch_add(1, Ordering::Relaxed);
                                    self.emit_event(
                                        OrganismEventKind::ShardHealed,
                                        &tid,
                                        format!(
                                            "Macrophage regenerated shard #{idx} ({}..) of {}/{} onto healthy host {tid}",
                                            &shard_hash[..8],
                                            obj.bucket,
                                            obj.key
                                        ),
                                    );
                                }
                            }
                        }
                    }
                }
                Err(_) => {
                    report.unrecoverable_objects += 1;
                }
            }
        }

        Ok(report)
    }

    // -------------------------------------------------------------------------
    // Autonomous Youth Migration: Move Shards from Aging Hardware -> Newer Devices
    // -------------------------------------------------------------------------

    /// Proactively migrate Reed-Solomon shards off aging devices (`age_years >= 4.0` or
    /// low `health_weight`) onto newer, higher-weight devices (`MacDesktop`, `MacLaptop`,
    /// `Phone`, `LinuxServerNas` with `age_years <= 2.5`) before aging drives fail!
    pub async fn migrate_from_aging_devices(&self) -> Result<YouthMigrationReport> {
        let nodes = self.list_nodes();
        let aging_ids: std::collections::HashSet<String> = nodes
            .iter()
            .filter(|n| n.is_routable() && n.device_profile.is_aging())
            .map(|n| n.id.clone())
            .collect();

        let mut youth_targets: Vec<NodeInfo> = nodes
            .iter()
            .filter(|n| n.is_routable() && n.device_profile.is_youth_target())
            .cloned()
            .collect();
        youth_targets.sort_by(|a, b| {
            b.device_profile
                .health_weight()
                .total_cmp(&a.device_profile.health_weight())
        });

        let mut report = YouthMigrationReport {
            aging_nodes_scanned: aging_ids.len(),
            youth_targets_available: youth_targets.len(),
            shards_migrated: 0,
            bytes_migrated: 0,
            migrations: Vec::new(),
        };

        if aging_ids.is_empty() || youth_targets.is_empty() {
            return Ok(report);
        }

        let objects = self.metadata.all_live_objects();
        let mut target_rr = 0usize;

        for obj in objects {
            let mut used_in_obj: std::collections::HashSet<String> = obj
                .shards
                .iter()
                .flat_map(|s| s.assigned_nodes.iter().cloned())
                .collect();

            for shard in &obj.shards {
                let aging_holder = shard
                    .assigned_nodes
                    .iter()
                    .find(|nid| aging_ids.contains(*nid))
                    .cloned();
                let Some(old_id) = aging_holder else {
                    continue;
                };

                // Prefer a fresh youth target not yet holding any shard of this object (maintains fault isolation!);
                // if all youth targets already hold a shard of this object, pick one not holding THIS shard!
                let candidate = youth_targets
                    .iter()
                    .find(|n| !used_in_obj.contains(&n.id))
                    .or_else(|| {
                        let len = youth_targets.len();
                        (0..len).find_map(|off| {
                            let n = &youth_targets[(target_rr + off) % len];
                            if !shard.assigned_nodes.contains(&n.id) {
                                target_rr = (target_rr + off + 1) % len;
                                Some(n)
                            } else {
                                None
                            }
                        })
                    });
                let Some(dest_node) = candidate else {
                    continue;
                };

                // Fetch verified shard bytes from an existing healthy holder
                let mut shard_bytes = None;
                for holder in &shard.assigned_nodes {
                    if let Some(p) = self.peers.get(holder).map(|e| e.value().clone()) {
                        if let Ok((Some(bytes), _)) = p.get_shard_raw(&shard.blake3_hash).await {
                            if blake3_hex(&bytes) == shard.blake3_hash {
                                shard_bytes = Some(bytes);
                                break;
                            }
                        }
                    }
                }

                let Some(bytes) = shard_bytes else {
                    continue;
                };

                let Some(dest_peer) = self.peers.get(&dest_node.id).map(|e| e.value().clone())
                else {
                    continue;
                };
                if dest_peer
                    .put_shard(&shard.blake3_hash, &bytes)
                    .await
                    .is_ok()
                {
                    // Swap aging node out and place the newer device in assigned_nodes!
                    let mut next_holders: Vec<String> = shard
                        .assigned_nodes
                        .iter()
                        .filter(|id| *id != &old_id)
                        .cloned()
                        .collect();
                    if !next_holders.contains(&dest_node.id) {
                        next_holders.push(dest_node.id.clone());
                    }
                    let _ = self.metadata.update_object_shards(
                        &obj.bucket,
                        &obj.key,
                        &obj.version_id,
                        shard.index,
                        next_holders,
                    );
                    used_in_obj.insert(dest_node.id.clone());
                    report.shards_migrated += 1;
                    report.bytes_migrated += bytes.len() as u64;
                    self.total_youth_migrations.fetch_add(1, Ordering::Relaxed);

                    let old_label = nodes
                        .iter()
                        .find(|n| n.id == old_id)
                        .map(|n| {
                            format!(
                                "{} ({:.1}yr)",
                                n.device_profile.model_name, n.device_profile.age_years
                            )
                        })
                        .unwrap_or_else(|| old_id.clone());
                    let msg = format!(
                        "Migrated shard #{} ({}..) of {}/{} from aging {} -> newer {} ({:.1}yr, {:.0}% wt)",
                        shard.index,
                        &shard.blake3_hash[..8],
                        obj.bucket,
                        obj.key,
                        old_label,
                        dest_node.device_profile.model_name,
                        dest_node.device_profile.age_years,
                        dest_node.device_profile.health_weight() * 100.0
                    );
                    self.emit_event(OrganismEventKind::YouthMigration, &dest_node.id, msg.clone());
                    report.migrations.push(msg);
                }
            }
        }

        Ok(report)
    }

    // -------------------------------------------------------------------------
    // SWIM Gossip Heartbeats & Peer Sync
    // -------------------------------------------------------------------------

    pub async fn gossip_tick(&self) {
        let remotes: Vec<(NodeId, PeerHandle)> = self
            .peers
            .iter()
            .filter(|e| matches!(e.value().backend, PeerBackend::Remote { .. }))
            .map(|e| (e.key().clone(), e.value().clone()))
            .collect();

        for (nid, peer) in remotes {
            match peer.ping_rtt_ms().await {
                Ok(rtt) => {
                    self.update_peer_rtt(&nid, rtt, true);
                    if let PeerBackend::Remote { base_url, client } = &peer.backend {
                        let msg = self.build_gossip_message();
                        let url = format!("{}/_peer/gossip", base_url.trim_end_matches('/'));
                        if let Ok(resp) = client.post(&url).json(&msg).send().await {
                            if let Ok(reply) = resp.json::<GossipMessage>().await {
                                let _ = self.merge_gossip(reply);
                            }
                        }
                    }
                }
                Err(_) => {
                    if let Some(mut entry) = self.peers.get_mut(&nid) {
                        match entry.info.state {
                            NodeState::Alive => {
                                entry.info.state = NodeState::Suspect;
                                self.emit_event(
                                    OrganismEventKind::NodeSuspected,
                                    &nid,
                                    format!("SWIM probe missed on {nid} -> marked Suspect"),
                                );
                            }
                            NodeState::Suspect => {
                                entry.info.state = NodeState::Dead;
                                self.emit_event(
                                    OrganismEventKind::NodeDead,
                                    &nid,
                                    format!("SWIM confirmed {nid} Dead -> healing queued"),
                                );
                            }
                            _ => {}
                        }
                    }
                }
            }
        }
    }

    pub fn build_gossip_message(&self) -> GossipMessage {
        let sender = self
            .peers
            .get(&self.local_node_id)
            .map(|p| {
                let mut info = p.info.clone();
                if let Some((count, bytes)) = p.local_stats() {
                    info.shard_count = count;
                    info.bytes_stored = bytes;
                }
                info
            })
            .unwrap_or_else(|| NodeInfo::new(&self.local_node_id, &self.bind_addr, "az-alpha"));
        GossipMessage {
            sender,
            peers: self.list_nodes(),
            catalog: self.export_gossip_catalog(),
        }
    }

    /// Build a privacy-preserving catalog snapshot for SWIM gossip:
    /// - Drops `LocalOnly` buckets & objects so local-only files never leave this node.
    /// - Scrubs `PrivateVault` plaintext keys to opaque `vault/<24hex>.enc` aliases while keeping
    ///   `encrypted_key_b64`, `vault_owner_id`, and `shards` for zero-knowledge multi-node durability!
    fn export_gossip_catalog(&self) -> CatalogSnapshot {
        let full = self.metadata.export_snapshot();
        let mut out = CatalogSnapshot::default();
        for (bname, bcfg) in &full.buckets {
            if !bcfg.visibility.replicates_to_group() {
                continue;
            }
            out.buckets.insert(bname.clone(), bcfg.clone());
            if let Some(objs) = full.objects.get(bname) {
                let mut filtered = BTreeMap::new();
                for (orig_key, versions) in objs {
                    let mut out_versions = Vec::new();
                    let mut map_key = orig_key.clone();
                    for v in versions {
                        if !v.storage_scope.replicates_to_group() {
                            continue;
                        }
                        if bcfg.visibility.is_private_vault()
                            || v.storage_scope.is_private_vault()
                            || v.vault_owner_id.is_some()
                        {
                            let mut cloned = v.clone();
                            if !cloned.key.starts_with("vault/") {
                                let owner = cloned
                                    .vault_owner_id
                                    .as_deref()
                                    .or(bcfg.vault_owner_id.as_deref())
                                    .unwrap_or("vault");
                                let material = format!(
                                    "s3fly-opaque-alias-v1::{owner}::{bname}::{}",
                                    cloned.key
                                );
                                let digest = blake3_hex(material.as_bytes());
                                let alias = format!("vault/{}.enc", &digest[..24]);
                                map_key = alias.clone();
                                cloned.key = alias;
                            } else {
                                map_key = cloned.key.clone();
                            }
                            cloned.user_metadata.clear();
                            cloned.tags.clear();
                            out_versions.push(cloned);
                        } else {
                            out_versions.push(v.clone());
                        }
                    }
                    if !out_versions.is_empty() {
                        filtered.insert(map_key, out_versions);
                    }
                }
                out.objects.insert(bname.clone(), filtered);
            }
        }
        out
    }

    pub fn merge_gossip(&self, msg: GossipMessage) -> Result<usize> {
        let incoming_peers = std::iter::once(msg.sender).chain(msg.peers.into_iter());
        for peer in incoming_peers {
            if peer.id == self.local_node_id || peer.is_virtual {
                continue;
            }
            if !peer.addr.starts_with("http://") && !peer.addr.starts_with("https://") {
                continue;
            }
            if !self.peers.contains_key(&peer.id) {
                self.join_remote_peer(&peer.id, &peer.addr, &peer.zone);
                if let Some(mut added) = self.peers.get_mut(&peer.id) {
                    added.info.device_profile = peer.device_profile;
                    added.info.shard_count = peer.shard_count;
                    added.info.bytes_stored = peer.bytes_stored;
                }
            } else if let Some(mut existing) = self.peers.get_mut(&peer.id) {
                existing.info.device_profile = peer.device_profile;
                if peer.shard_count > 0 || existing.info.shard_count == 0 {
                    existing.info.shard_count = peer.shard_count;
                    existing.info.bytes_stored = peer.bytes_stored;
                }
                if !peer.zone.is_empty() {
                    existing.info.zone = peer.zone;
                }
                if peer.incarnation > existing.info.incarnation {
                    existing.info.state = peer.state;
                    existing.info.incarnation = peer.incarnation;
                }
            }
        }
        self.metadata.merge_snapshot(msg.catalog)
    }

    // -------------------------------------------------------------------------
    // AI Cortex Evolutionary Loop
    // -------------------------------------------------------------------------

    pub fn evolve_cortex(&self) -> CortexDecision {
        let status = self.organism_status();
        let metrics = OrganismMetrics {
            p50_latency_ms: status.latency.p50_ms,
            p99_latency_ms: status.latency.p99_ms,
            cache_hit_rate: status.cache.hit_rate,
            durability_nines: status.durability.durability_nines,
            availability_nines: status.durability.availability_nines,
            alive_nodes: status.alive_nodes,
            total_nodes: status.total_nodes,
            degraded_shards: status.degraded_shards,
            bit_rot_events: status.immune.bit_rot_neutralized,
            total_requests: status.latency.total_reads + status.latency.total_writes,
        };

        let decision = self.cortex.evolve_step(&metrics);

        // Apply newly evolved DNA directly to live subsystems!
        self.cache
            .set_max_bytes(decision.genome.hot_cache_mb * 1024 * 1024);
        self.immune
            .set_rate_limit_rps(decision.genome.rate_limit_rps);

        self.emit_event(
            if decision.rolled_back {
                OrganismEventKind::CortexRollback
            } else {
                OrganismEventKind::CortexMutation
            },
            &self.local_node_id,
            format!(
                "AI Cortex Gen #{}: {} (fitness {:.3} -> {:.3})",
                decision.generation,
                decision.rationale,
                decision.fitness_before,
                decision.fitness_after
            ),
        );

        decision
    }

    /// Spawn autonomous background biological loops (SWIM Gossip, Macrophage Healing,
    /// AI Cortex Evolution, and S3 Lifecycle Reaper).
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

        // 3. AI Cortex Evolutionary Optimization loop
        let org3 = Arc::clone(self);
        handles.push(tokio::spawn(async move {
            let mut interval = tokio::time::interval(Duration::from_secs(12));
            interval.tick().await; // skip immediate tick at t=0
            loop {
                interval.tick().await;
                org3.evolve_cortex();
            }
        }));

        // 4. S3 Bucket Lifecycle Reaper
        let org4 = Arc::clone(self);
        handles.push(tokio::spawn(async move {
            let mut interval = tokio::time::interval(Duration::from_secs(30));
            loop {
                interval.tick().await;
                if let Ok(reaped) = org4.metadata.apply_lifecycle_rules(Utc::now()) {
                    if reaped > 0 {
                        org4.emit_event(
                            OrganismEventKind::LifecycleReaped,
                            &org4.local_node_id,
                            format!("Lifecycle reaper expired {reaped} aged object version(s)"),
                        );
                    }
                }
            }
        }));

        // 5. BEP-14 LAN UDP Multicast Auto-Discovery Listener (same Wi-Fi / LAN auto-join!)
        let org5 = Arc::clone(self);
        handles.push(tokio::spawn(async move {
            let Some(sock) = lpd::bind_lpd_listener().await else {
                return;
            };
            let mut buf = [0u8; 4096];
            while let Ok((len, _addr)) = sock.recv_from(&mut buf).await {
                if let Ok(beacon) = serde_json::from_slice::<LpdBeacon>(&buf[..len]) {
                    if beacon.device_id == org5.local_node_id {
                        continue;
                    }
                    if let Ok(group) = org5.groups.get(&beacon.group_id) {
                        let known = group.devices.contains_key(&beacon.device_id);
                        let now = Utc::now();
                        let _ = org5.groups.update(&beacon.group_id, |g| {
                            let entry = g
                                .devices
                                .entry(beacon.device_id.clone())
                                .or_insert_with(|| GroupDevice {
                                    device_id: beacon.device_id.clone(),
                                    device_name: beacon.device_id.clone(),
                                    addr: beacon.http_url.clone(),
                                    iroh_node_id: beacon.iroh_node_id.clone(),
                                    transport: if beacon.iroh_node_id.is_some() {
                                        "iroh-quic".into()
                                    } else {
                                        "lan-http".into()
                                    },
                                    is_local: false,
                                    online: true,
                                    joined_at: now,
                                    last_seen: now,
                                    have_pieces: std::collections::BTreeSet::new(),
                                    uploaded_bytes: 0,
                                    downloaded_bytes: 0,
                                    device_profile: DeviceProfile::default(),
                                });
                            if !beacon.http_url.is_empty() {
                                entry.addr = beacon.http_url.clone();
                            }
                            if beacon.iroh_node_id.is_some() {
                                entry.iroh_node_id = beacon.iroh_node_id.clone();
                            }
                            entry.online = true;
                            entry.last_seen = now;
                        });
                        if !known {
                            org5.emit_event(
                                OrganismEventKind::NodeJoined,
                                &beacon.device_id,
                                format!(
                                    "Auto-discovered LAN peer '{}' for group '{}' via BEP-14 multicast",
                                    beacon.device_id, group.name
                                ),
                            );
                            let _ = org5.sync_group(&beacon.group_id).await;
                        }
                    }
                }
            }
        }));

        // 6. Autonomous Youth Migration loop: continuously shift shards off aging drives -> newer devices
        let org6 = Arc::clone(self);
        handles.push(tokio::spawn(async move {
            let mut interval = tokio::time::interval(Duration::from_secs(28));
            interval.tick().await; // skip immediate tick at boot
            loop {
                interval.tick().await;
                let _ = org6.migrate_from_aging_devices().await;
            }
        }));

        handles
    }

    // -------------------------------------------------------------------------
    // Live Telemetry & SLA Computation
    // -------------------------------------------------------------------------

    pub fn organism_status(&self) -> OrganismStatus {
        let nodes = self.list_nodes();
        let total_nodes = nodes.len();
        let alive_nodes = nodes.iter().filter(|n| n.state == NodeState::Alive).count();
        let suspect_nodes = nodes.iter().filter(|n| n.state == NodeState::Suspect).count();
        let dead_nodes = nodes.iter().filter(|n| n.state == NodeState::Dead).count();
        let quarantined_nodes = nodes
            .iter()
            .filter(|n| n.state == NodeState::Quarantined)
            .count();

        let (bucket_count, object_count, total_logical_bytes) =
            self.metadata.total_objects_and_bytes();
        let total_shards_stored: usize = nodes.iter().map(|n| n.shard_count).sum();

        // Count shards currently hosted on Dead or Quarantined nodes
        let dead_ids: std::collections::HashSet<&str> = nodes
            .iter()
            .filter(|n| !n.is_routable())
            .map(|n| n.id.as_str())
            .collect();
        let mut degraded_shards = 0usize;
        for obj in self.metadata.all_live_objects() {
            for s in &obj.shards {
                if s.assigned_nodes.is_empty()
                    || s.assigned_nodes
                        .iter()
                        .all(|id| dead_ids.contains(id.as_str()))
                {
                    degraded_shards += 1;
                }
            }
        }

        let genome = self.cortex.genome();
        let effective_profile = if alive_nodes >= genome.recommended_profile.total_shards() {
            genome.recommended_profile
        } else {
            // Reflect actual live parity margin if hosts are currently offline
            let live_parity = genome
                .recommended_profile
                .parity_shards
                .saturating_sub(dead_nodes + quarantined_nodes)
                .max(1);
            ErasureProfile {
                data_shards: genome.recommended_profile.data_shards,
                parity_shards: live_parity,
            }
        };

        let mttr_hours = (genome.scrub_interval_secs as f64 / 15.0).clamp(0.25, 2.0);
        // Device-Aware Weighted AFR: reliable Macs/NAS & newer hardware directly lower fleet failure rate!
        let routable: Vec<&NodeInfo> = nodes.iter().filter(|n| n.is_routable()).collect();
        let weighted_afr = if routable.is_empty() {
            0.02
        } else {
            let mut num = 0.0;
            let mut den = 0.0;
            for n in &routable {
                let w = n.device_profile.health_weight().max(0.05);
                num += n.device_profile.effective_afr() * w;
                den += w;
            }
            (num / den.max(0.05)).clamp(0.006, 0.12)
        };
        let aging_nodes = nodes
            .iter()
            .filter(|n| n.is_routable() && n.device_profile.is_aging())
            .count();
        let durability = compute_durability_report(effective_profile, weighted_afr, mttr_hours, 0.99);

        OrganismStatus {
            local_node_id: self.local_node_id.clone(),
            bind_addr: self.bind_addr.clone(),
            alive_nodes,
            suspect_nodes,
            dead_nodes,
            quarantined_nodes,
            total_nodes,
            bucket_count,
            object_count,
            total_logical_bytes,
            total_shards_stored,
            degraded_shards,
            total_heals: self.total_heals.load(Ordering::Relaxed),
            viral_mitosis_clones: self.viral_mitosis_clones.load(Ordering::Relaxed),
            total_youth_migrations: self.total_youth_migrations.load(Ordering::Relaxed),
            aging_nodes,
            durability,
            latency: self.latency.snapshot(),
            cache: self.cache.stats(),
            immune: self.immune.status(),
            cortex: self.cortex.status(),
        }
    }

    fn update_peer_rtt(&self, node_id: &str, rtt_ms: f64, success: bool) {
        if let Some(mut entry) = self.peers.get_mut(node_id) {
            entry.info.ewma_rtt_ms = entry.info.ewma_rtt_ms * 0.7 + rtt_ms * 0.3;
            entry.info.last_heartbeat = Utc::now();
            if success {
                entry.info.pheromone_score = (entry.info.pheromone_score * 0.85 + 0.15).min(1.0);
                if matches!(entry.info.state, NodeState::Suspect | NodeState::Dead) {
                    entry.info.state = NodeState::Alive;
                    entry.info.incarnation += 1;
                }
            } else {
                entry.info.pheromone_score = (entry.info.pheromone_score * 0.75).max(0.05);
            }
        }
    }

    fn update_peer_trust(&self, node_id: &str, new_trust: f64, quarantined: bool) {
        if let Some(mut entry) = self.peers.get_mut(node_id) {
            entry.info.trust_score = new_trust;
            if quarantined {
                entry.info.state = NodeState::Quarantined;
            }
        }
    }

    // =========================================================================
    // BitTorrent-Style Swarm Groups + NAT-Traversing `iroh` Internet P2P & Vault Replication
    // =========================================================================

    pub fn endpoint_url(&self) -> String {
        if self.bind_addr.starts_with("http://") || self.bind_addr.starts_with("https://") {
            self.bind_addr.clone()
        } else if let Some(rest) = self.bind_addr.strip_prefix("0.0.0.0:") {
            format!("http://127.0.0.1:{rest}")
        } else {
            format!("http://{}", self.bind_addr)
        }
    }

    pub fn lan_endpoint_url(&self) -> String {
        self.lan_endpoint.read().clone()
    }

    /// Derive the encryption key for a specific `(bucket, scope)` lane:
    /// - `PrivateVault`: strictly YOUR local `PersonalVaultKey` (zero-knowledge to all other peers!)
    /// - `Common` inside a Swarm Group: per-group AES-256-GCM key derived from the group secret
    /// - `LocalOnly` / standalone bucket: local cluster SSE key
    pub fn sse_key_for_scope(&self, bucket: &str, scope: StorageVisibility) -> SseKey {
        match scope {
            StorageVisibility::PrivateVault => self.personal_vault.read().sse_key().clone(),
            StorageVisibility::LocalOnly => self.sse_key.clone(),
            StorageVisibility::Common => {
                if let Some(gid) = self.groups.groups_for_bucket(bucket).first() {
                    if let Ok(g) = self.groups.get(gid) {
                        let magnet = GroupMagnet {
                            group_id: g.id,
                            display_name: g.name,
                            secret_b64: g.secret_b64,
                            iroh_peers: Vec::new(),
                            trackers: Vec::new(),
                        };
                        return magnet.derive_sse_key();
                    }
                }
                self.sse_key.clone()
            }
        }
    }

    /// Derive the exact encryption key used to encrypt `meta`.
    pub fn sse_key_for_object(&self, meta: &ObjectMetadata) -> SseKey {
        if meta.storage_scope.is_private_vault() || meta.vault_owner_id.is_some() {
            return self.personal_vault.read().sse_key().clone();
        }
        self.sse_key_for_scope(&meta.bucket, meta.storage_scope)
    }

    /// Derive the default encryption key for `bucket` based on bucket visibility.
    pub fn sse_key_for_bucket(&self, bucket: &str) -> SseKey {
        let scope = self
            .metadata
            .get_bucket(bucket)
            .map(|b| b.visibility)
            .unwrap_or(StorageVisibility::Common);
        self.sse_key_for_scope(bucket, scope)
    }

    /// Create a brand-new user Swarm Group with optional passphrase and default `Common` S3 bucket.
    pub fn create_group(
        &self,
        name: &str,
        bucket_override: Option<&str>,
    ) -> Result<GroupOverview> {
        self.create_group_with_passphrase(name, None, bucket_override)
    }

    /// Create a Swarm Group with an optional human passphrase (deterministic group_id + secret)
    /// so Person A and Person B entering the same Group Name + Passphrase derive identical keys!
    pub fn create_group_with_passphrase(
        &self,
        name: &str,
        passphrase: Option<&str>,
        bucket_override: Option<&str>,
    ) -> Result<GroupOverview> {
        let bucket_name = bucket_override
            .map(|b| b.to_string())
            .unwrap_or_else(|| self.groups.make_group_bucket_name(name));

        let iroh_id = self.iroh_node_id();
        let group = SwarmGroup::create_with_passphrase(
            name,
            passphrase,
            &self.local_node_id,
            self.lan_endpoint_url(),
            iroh_id.clone(),
            &bucket_name,
        );
        let gid = group.id.clone();
        self.groups.upsert(group)?;

        // Create the group's default Common bucket if it doesn't already exist
        if self.metadata.get_bucket(&bucket_name).is_err() {
            let _ = self.create_bucket_with_visibility(
                &bucket_name,
                StorageVisibility::Common,
                Some(&gid),
            )?;
        }

        let published = self.publish_group_metadata(&gid)?;
        self.emit_event(
            OrganismEventKind::NodeJoined,
            &self.local_node_id,
            format!(
                "Created Swarm Group '{}' (info_hash {}..) with bucket '{}'",
                published.name,
                &published.metadata_torrent.metadata_info_hash[..10],
                bucket_name
            ),
        );

        let catalog = self.metadata.export_snapshot();
        Ok(GroupRegistry::build_overview(
            &published,
            &catalog,
            &self.local_node_id,
            &self.lan_endpoint_url(),
            iroh_id.as_deref(),
        ))
    }

    /// Join a Swarm Group by entering the shared `(Group Name, Passphrase)` + optional remote
    /// `iroh` Peer ID or LAN URL!
    /// - If `peer_hint` is an `iroh` EndpointId -> dials directly over QUIC/N0 DERP relay through NATs!
    /// - If `peer_hint` is an `http://...` URL -> joins over HTTP tracker handshake!
    /// - If `peer_hint` is empty -> creates/joins the deterministic group locally and immediately
    ///   broadcasts BEP-14 LAN multicast beacons to auto-discover & sync with Macs on the same Wi-Fi!
    pub async fn join_group_by_passphrase(
        &self,
        name: &str,
        passphrase: &str,
        peer_hint: Option<&str>,
    ) -> Result<GroupOverview> {
        let clean_name = name.trim();
        let clean_pass = passphrase.trim();
        if clean_name.is_empty() || clean_pass.is_empty() {
            return Err(S3FlyError::InvalidArgument(
                "both Group Name and Passphrase are required".into(),
            ));
        }

        let mut iroh_peers = Vec::new();
        let mut trackers = Vec::new();
        if let Some(hint) = peer_hint.map(str::trim).filter(|s| !s.is_empty()) {
            if hint.starts_with("s3fly://join?") || hint.starts_with("magnet:?") {
                return self.join_group_by_magnet(hint).await;
            } else if hint.starts_with("http://") || hint.starts_with("https://") {
                trackers.push(hint.to_string());
            } else {
                iroh_peers.push(hint.to_string());
            }
        }

        let magnet = GroupMagnet::from_name_and_passphrase(
            clean_name,
            clean_pass,
            iroh_peers.clone(),
            trackers.clone(),
        );

        // If a remote peer hint was provided, dial immediately over iroh QUIC / HTTP!
        if !iroh_peers.is_empty() || !trackers.is_empty() {
            return self.join_group_by_magnet(&magnet.to_uri()).await;
        }

        // Otherwise join deterministically & start LAN BEP-14 auto-discovery immediately!
        let ov = self.create_group_with_passphrase(clean_name, Some(clean_pass), None)?;
        let _ = self.sync_group(&ov.group.id).await;
        let latest = self.groups.get(&ov.group.id)?;
        let catalog = self.metadata.export_snapshot();
        Ok(GroupRegistry::build_overview(
            &latest,
            &catalog,
            &self.local_node_id,
            &self.lan_endpoint_url(),
            self.iroh_node_id().as_deref(),
        ))
    }

    pub fn attach_bucket_to_group(&self, group_id: &str, bucket: &str) -> Result<GroupOverview> {
        if self.metadata.get_bucket(bucket).is_err() {
            self.create_bucket_with_visibility(bucket, StorageVisibility::Common, Some(group_id))?;
        }
        self.groups.update(group_id, |g| {
            if !g.buckets.iter().any(|b| b == bucket) {
                g.buckets.push(bucket.to_string());
            }
        })?;
        let published = self.publish_group_metadata(group_id)?;
        let catalog = self.metadata.export_snapshot();
        Ok(GroupRegistry::build_overview(
            &published,
            &catalog,
            &self.local_node_id,
            &self.lan_endpoint_url(),
            self.iroh_node_id().as_deref(),
        ))
    }

    pub fn list_groups(&self) -> Vec<GroupOverview> {
        let catalog = self.metadata.export_snapshot();
        let ep = self.lan_endpoint_url();
        let iroh_id = self.iroh_node_id();
        self.groups
            .list()
            .into_iter()
            .map(|g| {
                GroupRegistry::build_overview(
                    &g,
                    &catalog,
                    &self.local_node_id,
                    &ep,
                    iroh_id.as_deref(),
                )
            })
            .collect()
    }

    pub fn inspect_group_torrent(&self, group_id: &str) -> Result<GroupTorrentInspection> {
        let group = self.groups.get(group_id)?;
        let catalog = self.metadata.export_snapshot();
        let iroh_id = self.iroh_node_id();
        Ok(GroupRegistry::build_inspection(
            &group,
            &catalog,
            &self.lan_endpoint_url(),
            iroh_id.as_deref(),
        ))
    }

    /// Rebuild a group's BitTorrent-style `MetadataTorrent` (16 KiB BLAKE3 pieces + Merkle
    /// `metadata_info_hash`), persist all metadata pieces into local `DiskShardStore`, and
    /// refresh our local device's piece bitfield.
    pub fn publish_group_metadata(&self, group_id: &str) -> Result<SwarmGroup> {
        let group = self.groups.get(group_id)?;
        let catalog = self.metadata.export_snapshot();
        let next_rev = group.metadata_torrent.revision + 1;
        let (torrent, pieces) = GroupRegistry::serialize_group_torrent(&group, &catalog, next_rev)?;

        if let Some(store) = self.local_shard_store() {
            for (hash, bytes) in &pieces {
                let _ = store.put_shard(hash, bytes);
            }
        }

        let (meta_hashes, obj_hashes) = GroupRegistry::collect_group_pieces(&group, &catalog);
        let mut local_have = std::collections::BTreeSet::new();
        for h in &torrent.piece_hashes {
            local_have.insert(h.clone());
        }
        for h in &meta_hashes {
            if self.has_piece_locally(h) {
                local_have.insert(h.clone());
            }
        }
        for h in &obj_hashes {
            if self.has_piece_locally(h) {
                local_have.insert(h.clone());
            }
        }

        let local_id = self.local_node_id.clone();
        let ep = self.lan_endpoint_url();
        let iroh_id = self.iroh_node_id();
        self.groups.update(group_id, move |g| {
            g.metadata_torrent = torrent;
            let now = Utc::now();
            let entry = g.devices.entry(local_id.clone()).or_insert_with(|| GroupDevice {
                device_id: local_id.clone(),
                device_name: local_id,
                addr: ep.clone(),
                iroh_node_id: iroh_id.clone(),
                transport: if iroh_id.is_some() {
                    "iroh-quic".into()
                } else {
                    "local".into()
                },
                is_local: true,
                online: true,
                joined_at: now,
                last_seen: now,
                have_pieces: std::collections::BTreeSet::new(),
                uploaded_bytes: 0,
                downloaded_bytes: 0,
                device_profile: DeviceProfile::detect_local(),
            });
            entry.addr = ep;
            if iroh_id.is_some() {
                entry.iroh_node_id = iroh_id;
                entry.transport = "iroh-quic".into();
            }
            entry.online = true;
            entry.last_seen = now;
            for h in local_have {
                entry.have_pieces.insert(h);
            }
            g.clone()
        })
    }

    /// Store an incoming RS shard pushed over `iroh` QUIC or HTTP by another member of a group
    /// (gives real multi-Mac durability for both `Common` and Zero-Knowledge `PrivateVault` files!).
    pub fn store_incoming_group_piece(
        &self,
        group_id: &str,
        hash: &str,
        bytes: &[u8],
    ) -> Result<()> {
        let store = self
            .local_shard_store()
            .ok_or_else(|| S3FlyError::Internal("missing local shard store".into()))?;
        store.put_shard(hash, bytes)?;
        let local_id = self.local_node_id.clone();
        let hash_owned = hash.to_string();
        let len = bytes.len() as u64;
        let _ = self.groups.update(group_id, move |g| {
            if let Some(dev) = g.devices.get_mut(&local_id) {
                dev.have_pieces.insert(hash_owned);
                dev.downloaded_bytes += len;
                dev.last_seen = Utc::now();
            }
        });
        Ok(())
    }

    fn has_piece_locally(&self, hash: &str) -> bool {
        for entry in self.peers.iter() {
            if let PeerBackend::Local(store) = &entry.value().backend {
                if store.has_shard(hash) {
                    return true;
                }
            }
        }
        false
    }

    /// Retrieve any BLAKE3-addressed piece (object shard OR 16 KiB metadata piece) held locally.
    pub fn get_piece_raw(&self, hash: &str) -> Result<Option<Vec<u8>>> {
        if let Some(store) = self.local_shard_store() {
            if let Some(bytes) = store.get_shard_raw(hash)? {
                return Ok(Some(bytes));
            }
        }
        for entry in self.peers.iter() {
            if let PeerBackend::Local(store) = &entry.value().backend {
                if let Ok(Some(bytes)) = store.get_shard_raw(hash) {
                    return Ok(Some(bytes));
                }
            }
        }
        Ok(None)
    }

    /// Retrieve a BLAKE3-verified piece from local disk OR relay-fetch it from any alive remote
    /// cluster peer (enables 100% BitTorrent Swarm Group seeding across real multi-container clusters!).
    pub async fn get_piece_from_cluster(&self, hash: &str) -> Result<Option<Vec<u8>>> {
        if let Some(local) = self.get_piece_raw(hash)? {
            if blake3_hex(&local) == hash {
                return Ok(Some(local));
            }
        }
        let remotes: Vec<PeerHandle> = self
            .peers
            .iter()
            .filter(|e| {
                matches!(e.value().backend, PeerBackend::Remote { .. })
                    && e.value().info.is_routable()
            })
            .map(|e| e.value().clone())
            .collect();
        for peer in remotes {
            if let Ok((Some(bytes), _)) = peer.get_shard_raw(hash).await {
                if blake3_hex(&bytes) == hash {
                    return Ok(Some(bytes));
                }
            }
        }
        Ok(None)
    }

    /// Server-side handler for `Handshake` (over `iroh` QUIC or HTTP): authenticates a joining
    /// Mac's keyed-BLAKE3 proof, adds it to PEX roster, and returns live torrent metadata.
    pub fn handle_torrent_handshake(&self, req: TorrentHandshakeReq) -> Result<TorrentHandshakeResp> {
        let group = self.groups.get(&req.group_id)?;
        if !group.verify_join_proof(&req.device_id, &req.join_proof) {
            return Err(S3FlyError::AccessDenied(
                "invalid group magnet secret proof".into(),
            ));
        }

        if req.device_id != self.local_node_id
            && (req.addr.starts_with("http://") || req.addr.starts_with("https://"))
        {
            self.join_remote_peer(&req.device_id, &req.addr, "group-peer");
        }

        let published = self.publish_group_metadata(&req.group_id)?;
        let now = Utc::now();
        let updated = self.groups.update(&published.id, |g| {
            let entry = g
                .devices
                .entry(req.device_id.clone())
                .or_insert_with(|| GroupDevice {
                    device_id: req.device_id.clone(),
                    device_name: req.device_name.clone(),
                    addr: req.addr.clone(),
                    iroh_node_id: req.iroh_node_id.clone(),
                    transport: if req.iroh_node_id.is_some() {
                        "iroh-quic".into()
                    } else {
                        "lan-http".into()
                    },
                    is_local: false,
                    online: true,
                    joined_at: now,
                    last_seen: now,
                    have_pieces: std::collections::BTreeSet::new(),
                    uploaded_bytes: 0,
                    downloaded_bytes: 0,
                    device_profile: DeviceProfile::default(),
                });
            entry.addr = req.addr.clone();
            if req.iroh_node_id.is_some() {
                entry.iroh_node_id = req.iroh_node_id.clone();
                entry.transport = "iroh-quic".into();
            }
            entry.online = true;
            entry.last_seen = now;
            g.clone()
        })?;

        self.emit_event(
            OrganismEventKind::NodeJoined,
            &req.device_id,
            format!(
                "Device '{}' authenticated & joined group '{}' ({})",
                req.device_name,
                updated.name,
                if req.iroh_node_id.is_some() {
                    "iroh QUIC NAT-P2P"
                } else {
                    "HTTP/LAN"
                }
            ),
        );

        Ok(TorrentHandshakeResp { group: updated })
    }

    /// Client-side BitTorrent + `iroh` Internet P2P join:
    /// 1. Tries NAT-traversing `iroh` QUIC (`magnet.iroh_peers`) FIRST across the internet!
    /// 2. Falls back seamlessly to HTTP (`magnet.trackers`) for LAN/local seeders!
    /// 3. Pulls & Merkle-verifies 16 KiB `MetadataTorrent` + rarest-first RS shards!
    pub async fn join_group_by_magnet(&self, magnet_uri: &str) -> Result<GroupOverview> {
        let magnet = GroupMagnet::parse(magnet_uri)?;
        let proof = magnet.compute_join_proof(&self.local_node_id)?;

        if magnet.iroh_peers.is_empty() && magnet.trackers.is_empty() {
            return Err(S3FlyError::InvalidArgument(
                "invite link contains no reachable iroh Peer ID or tracker URL".into(),
            ));
        }

        let req = TorrentHandshakeReq {
            group_id: magnet.group_id.clone(),
            device_id: self.local_node_id.clone(),
            device_name: self.local_node_id.clone(),
            addr: self.lan_endpoint_url(),
            iroh_node_id: self.iroh_node_id(),
            join_proof: proof.clone(),
        };

        let mut handshake_resp = None;
        let mut last_err = String::from("no peer responded");

        // Transport 1: Global NAT-traversing `iroh` QUIC (hole-punching + N0 DERP relay!)
        let p2p_opt = self.iroh_p2p.read().clone();
        if let Some(p2p) = p2p_opt {
            for peer_id in &magnet.iroh_peers {
                if Some(peer_id.as_str()) == self.iroh_node_id().as_deref() {
                    continue;
                }
                match p2p
                    .request(peer_id, &P2pRequest::Handshake(req.clone()))
                    .await
                {
                    Ok(P2pResponse::Handshake(parsed)) => {
                        handshake_resp = Some(parsed);
                        break;
                    }
                    Ok(P2pResponse::Error { message }) => {
                        last_err = format!("iroh peer rejected handshake: {message}");
                    }
                    Ok(_) => {
                        last_err = "unexpected iroh handshake reply".into();
                    }
                    Err(e) => {
                        last_err = format!("iroh dial {peer_id} failed: {e}");
                    }
                }
            }
        }

        // Transport 2: Direct LAN / HTTP fallback
        if handshake_resp.is_none() {
            for tracker in &magnet.trackers {
                let url = format!("{}/_peer/torrent/handshake", tracker.trim_end_matches('/'));
                match self
                    .http_client
                    .post(&url)
                    .timeout(Duration::from_secs(6))
                    .json(&req)
                    .send()
                    .await
                {
                    Ok(resp) if resp.status().is_success() => {
                        if let Ok(parsed) = resp.json::<TorrentHandshakeResp>().await {
                            handshake_resp = Some(parsed);
                            break;
                        }
                    }
                    Ok(resp) => {
                        last_err = format!("tracker {tracker} returned HTTP {}", resp.status());
                    }
                    Err(e) => {
                        last_err = format!("tracker {tracker} unreachable: {e}");
                    }
                }
            }
        }

        let resp = handshake_resp.ok_or_else(|| S3FlyError::QuorumUnavailable(last_err))?;
        let mut group = resp.group;
        group.secret_b64 = magnet.secret_b64.clone();

        // Collect all reachable iroh EndpointIds & HTTP URLs from PEX roster
        let mut iroh_seeders: Vec<String> = magnet.iroh_peers.clone();
        let mut http_seeders: Vec<String> = magnet.trackers.clone();
        for dev in group.devices.values() {
            if dev.device_id != self.local_node_id {
                if let Some(ir) = &dev.iroh_node_id {
                    if !ir.is_empty() && !iroh_seeders.contains(ir) {
                        iroh_seeders.push(ir.clone());
                    }
                }
                if dev.addr.starts_with("http://") || dev.addr.starts_with("https://") {
                    self.join_remote_peer(&dev.device_id, &dev.addr, "group-peer");
                    if !http_seeders.contains(&dev.addr) {
                        http_seeders.push(dev.addr.clone());
                    }
                }
            }
        }

        self.groups.upsert(group.clone())?;

        // Pull MetadataTorrent pieces, verify Merkle info_hash, merge catalog, and leech object shards!
        self.pull_group_metadata_and_pieces(&group, &iroh_seeders, &http_seeders)
            .await?;

        // Publish our local bitfield & announce to group seeders
        let refreshed = self.publish_group_metadata(&group.id)?;
        self.push_torrent_sync_to_peers(&refreshed, &proof).await;

        let catalog = self.metadata.export_snapshot();
        Ok(GroupRegistry::build_overview(
            &refreshed,
            &catalog,
            &self.local_node_id,
            &self.lan_endpoint_url(),
            self.iroh_node_id().as_deref(),
        ))
    }

    async fn pull_group_metadata_and_pieces(
        &self,
        group: &SwarmGroup,
        iroh_seeders: &[String],
        http_seeders: &[String],
    ) -> Result<()> {
        let local_store = self
            .local_shard_store()
            .ok_or_else(|| S3FlyError::Internal("missing local shard store".into()))?;

        // 1. Download all 16 KiB metadata pieces & verify BLAKE3 digest per piece
        let mut pieces_map: BTreeMap<String, Vec<u8>> = BTreeMap::new();
        for piece_hash in &group.metadata_torrent.piece_hashes {
            if let Ok(Some(local_bytes)) = local_store.get_shard_verified(piece_hash) {
                pieces_map.insert(piece_hash.clone(), local_bytes);
                continue;
            }
            if let Some(bytes) = self
                .fetch_piece_from_seeders(piece_hash, iroh_seeders, http_seeders)
                .await
            {
                local_store.put_shard(piece_hash, &bytes)?;
                pieces_map.insert(piece_hash.clone(), bytes);
            }
        }

        // 2. Verify Merkle `metadata_info_hash` and merge group buckets & objects into local catalog!
        let remote_catalog =
            GroupRegistry::deserialize_group_torrent(&group.metadata_torrent, &pieces_map)?;
        let _ = self.metadata.merge_snapshot(remote_catalog.clone())?;

        // 3. BitTorrent Rarest-First Leeching of object pieces into our local DiskShardStore!
        let (_, obj_pieces) = GroupRegistry::collect_group_pieces(group, &remote_catalog);
        let rarest = rarest_first_pieces(&obj_pieces, &group.devices);
        let mut downloaded_bytes = 0u64;

        for (piece_hash, _) in rarest {
            if local_store.has_shard(&piece_hash) {
                continue;
            }
            if let Some(bytes) = self
                .fetch_piece_from_seeders(&piece_hash, iroh_seeders, http_seeders)
                .await
            {
                downloaded_bytes += bytes.len() as u64;
                local_store.put_shard(&piece_hash, &bytes)?;
            }
        }

        // Register our local device as a holder on all synced group object shards so local S3 GET works immediately!
        for objs in remote_catalog.objects.values() {
            for versions in objs.values() {
                for v in versions {
                    if v.is_delete_marker {
                        continue;
                    }
                    for s in &v.shards {
                        if local_store.has_shard(&s.blake3_hash) {
                            let mut holders = s.assigned_nodes.clone();
                            if !holders.contains(&self.local_node_id) {
                                holders.push(self.local_node_id.clone());
                                let _ = self.metadata.update_object_shards(
                                    &v.bucket,
                                    &v.key,
                                    &v.version_id,
                                    s.index,
                                    holders,
                                );
                            }
                        }
                    }
                }
            }
        }

        if downloaded_bytes > 0 {
            let local_id = self.local_node_id.clone();
            let _ = self.groups.update(&group.id, |g| {
                if let Some(dev) = g.devices.get_mut(&local_id) {
                    dev.downloaded_bytes += downloaded_bytes;
                }
            });
        }

        Ok(())
    }

    async fn fetch_piece_from_seeders(
        &self,
        piece_hash: &str,
        iroh_seeders: &[String],
        http_seeders: &[String],
    ) -> Option<Vec<u8>> {
        // 1. Try NAT-traversing `iroh` QUIC seeders first
        let p2p_opt = self.iroh_p2p.read().clone();
        if let Some(p2p) = p2p_opt {
            let my_id = self.iroh_node_id();
            for peer_id in iroh_seeders {
                if my_id.as_deref() == Some(peer_id.as_str()) {
                    continue;
                }
                if let Ok(P2pResponse::Piece {
                    bytes: Some(bytes), ..
                }) = p2p
                    .request(
                        peer_id,
                        &P2pRequest::GetPiece {
                            hash: piece_hash.to_string(),
                        },
                    )
                    .await
                {
                    if blake3_hex(&bytes) == piece_hash {
                        return Some(bytes);
                    }
                }
            }
        }

        // 2. HTTP / LAN fallback
        for base in http_seeders {
            let url = format!(
                "{}/_peer/torrent/piece/{piece_hash}",
                base.trim_end_matches('/')
            );
            if let Ok(resp) = self
                .http_client
                .get(&url)
                .timeout(Duration::from_secs(6))
                .send()
                .await
            {
                if resp.status().is_success() {
                    if let Ok(bytes) = resp.bytes().await {
                        if blake3_hex(&bytes) == piece_hash {
                            return Some(bytes.to_vec());
                        }
                    }
                }
            }
        }
        None
    }

    /// Actively push freshly uploaded RS shards & updated MetadataTorrent to connected remote
    /// group peers over `iroh` QUIC (or HTTP) for immediate multi-Mac durability!
    async fn push_shards_and_sync_group(&self, group: &SwarmGroup, shard_hashes: &[String]) {
        let magnet = group.magnet_with_iroh(&self.lan_endpoint_url(), self.iroh_node_id().as_deref());
        let Ok(proof) = magnet.compute_join_proof(&self.local_node_id) else {
            return;
        };

        let p2p_opt = self.iroh_p2p.read().clone();
        if let Some(p2p) = p2p_opt {
            let my_iroh = self.iroh_node_id();
            for dev in group.devices.values() {
                if dev.device_id == self.local_node_id || !dev.online {
                    continue;
                }
                if let Some(remote_ir) = &dev.iroh_node_id {
                    if my_iroh.as_deref() == Some(remote_ir.as_str()) {
                        continue;
                    }
                    for hash in shard_hashes {
                        if let Ok(Some(bytes)) = self.get_piece_raw(hash) {
                            let _ = p2p
                                .request(
                                    remote_ir,
                                    &P2pRequest::PutPiece {
                                        group_id: group.id.clone(),
                                        device_id: self.local_node_id.clone(),
                                        join_proof: proof.clone(),
                                        hash: hash.clone(),
                                        bytes,
                                    },
                                )
                                .await;
                        }
                    }
                }
            }
        }

        self.push_torrent_sync_to_peers(group, &proof).await;
    }

    /// Server-side handler for `Sync` (over `iroh` QUIC or HTTP: BitTorrent PEX + Bitfield + Torrent Revision).
    pub fn handle_torrent_sync(&self, incoming: TorrentSyncMsg) -> Result<TorrentSyncMsg> {
        let group = self.groups.get(&incoming.group_id)?;
        if !group.verify_join_proof(&incoming.device.device_id, &incoming.join_proof) {
            return Err(S3FlyError::AccessDenied("invalid group sync proof".into()));
        }

        let updated = self.groups.update(&incoming.group_id, |g| {
            let mut incoming_all = incoming.peers.clone();
            incoming_all.push(incoming.device.clone());
            GroupRegistry::merge_pex_devices(g, &incoming_all);
            g.clone()
        })?;

        let iroh_id = self.iroh_node_id();
        let local_dev = updated
            .devices
            .get(&self.local_node_id)
            .cloned()
            .unwrap_or_else(|| GroupDevice {
                device_id: self.local_node_id.clone(),
                device_name: self.local_node_id.clone(),
                addr: self.lan_endpoint_url(),
                iroh_node_id: iroh_id.clone(),
                transport: if iroh_id.is_some() {
                    "iroh-quic".into()
                } else {
                    "local".into()
                },
                is_local: true,
                online: true,
                joined_at: Utc::now(),
                last_seen: Utc::now(),
                have_pieces: std::collections::BTreeSet::new(),
                uploaded_bytes: 0,
                downloaded_bytes: 0,
                device_profile: DeviceProfile::detect_local(),
            });

        let magnet = updated.magnet_with_iroh(&self.lan_endpoint_url(), iroh_id.as_deref());
        let proof = magnet.compute_join_proof(&self.local_node_id)?;
        Ok(TorrentSyncMsg {
            group_id: updated.id,
            device: local_dev,
            metadata_torrent: updated.metadata_torrent,
            peers: updated.devices.values().cloned().collect(),
            join_proof: proof,
        })
    }

    async fn push_torrent_sync_to_peers(&self, group: &SwarmGroup, proof: &str) {
        let Some(local_dev) = group.devices.get(&self.local_node_id).cloned() else {
            return;
        };
        let msg = TorrentSyncMsg {
            group_id: group.id.clone(),
            device: local_dev,
            metadata_torrent: group.metadata_torrent.clone(),
            peers: group.devices.values().cloned().collect(),
            join_proof: proof.to_string(),
        };

        let p2p_opt = self.iroh_p2p.read().clone();
        let my_iroh = self.iroh_node_id();

        for dev in group.devices.values() {
            if dev.device_id == self.local_node_id || !dev.online {
                continue;
            }

            let mut reply_opt: Option<TorrentSyncMsg> = None;

            // Try `iroh` QUIC first if remote has an `iroh_node_id`
            if let (Some(p2p), Some(remote_ir)) = (&p2p_opt, &dev.iroh_node_id) {
                if my_iroh.as_deref() != Some(remote_ir.as_str()) {
                    if let Ok(P2pResponse::Sync(reply)) =
                        p2p.request(remote_ir, &P2pRequest::Sync(msg.clone())).await
                    {
                        reply_opt = Some(reply);
                    }
                }
            }

            // Fallback to direct HTTP/LAN
            if reply_opt.is_none()
                && (dev.addr.starts_with("http://") || dev.addr.starts_with("https://"))
            {
                let url = format!("{}/_peer/torrent/sync", dev.addr.trim_end_matches('/'));
                if let Ok(resp) = self
                    .http_client
                    .post(&url)
                    .timeout(Duration::from_secs(4))
                    .json(&msg)
                    .send()
                    .await
                {
                    if let Ok(reply) = resp.json::<TorrentSyncMsg>().await {
                        reply_opt = Some(reply);
                    }
                }
            }

            if let Some(reply) = reply_opt {
                let remote_newer =
                    reply.metadata_torrent.revision > group.metadata_torrent.revision
                        || reply.metadata_torrent.metadata_info_hash
                            != group.metadata_torrent.metadata_info_hash;

                let _ = self.groups.update(&group.id, |g| {
                    let mut all = reply.peers.clone();
                    all.push(reply.device.clone());
                    GroupRegistry::merge_pex_devices(g, &all);
                    if reply.metadata_torrent.revision > g.metadata_torrent.revision {
                        g.metadata_torrent = reply.metadata_torrent.clone();
                    }
                });

                if remote_newer {
                    if let Ok(latest_g) = self.groups.get(&group.id) {
                        let iroh_seeders: Vec<String> = dev.iroh_node_id.clone().into_iter().collect();
                        let http_seeders = if dev.addr.starts_with("http://")
                            || dev.addr.starts_with("https://")
                        {
                            vec![dev.addr.clone()]
                        } else {
                            Vec::new()
                        };
                        let _ = self
                            .pull_group_metadata_and_pieces(&latest_g, &iroh_seeders, &http_seeders)
                            .await;
                        let _ = self.publish_group_metadata(&group.id);
                    }
                }
            }
        }
    }

    pub async fn sync_group(&self, group_id: &str) -> Result<GroupOverview> {
        let group = self.publish_group_metadata(group_id)?;
        let iroh_id = self.iroh_node_id();
        let magnet = group.magnet_with_iroh(&self.lan_endpoint_url(), iroh_id.as_deref());
        if let Ok(proof) = magnet.compute_join_proof(&self.local_node_id) {
            self.push_torrent_sync_to_peers(&group, &proof).await;
        }
        // Broadcast BEP-14 UDP LAN peer discovery beacon (carrying both HTTP URL & iroh EndpointId!)
        lpd::broadcast_beacon(&LpdBeacon {
            group_id: group.id.clone(),
            device_id: self.local_node_id.clone(),
            http_url: self.lan_endpoint_url(),
            iroh_node_id: iroh_id.clone(),
            metadata_info_hash: group.metadata_torrent.metadata_info_hash.clone(),
            revision: group.metadata_torrent.revision,
        })
        .await;

        let latest = self.groups.get(group_id)?;
        let catalog = self.metadata.export_snapshot();
        Ok(GroupRegistry::build_overview(
            &latest,
            &catalog,
            &self.local_node_id,
            &self.lan_endpoint_url(),
            iroh_id.as_deref(),
        ))
    }

    pub async fn sync_all_groups(&self) {
        let ids: Vec<String> = self.groups.list().into_iter().map(|g| g.id).collect();
        for id in ids {
            let _ = self.sync_group(&id).await;
        }
    }

    /// Add a local/simulated peer device into a Swarm Group and immediately sync metadata
    /// pieces + rarest-first object shards to its isolated on-disk store!
    pub async fn add_local_device_to_group(
        &self,
        group_id: &str,
        device_name: &str,
    ) -> Result<GroupOverview> {
        let dev_id = format!(
            "dev-{}-{}",
            s3_fly_core::slugify_bucket(device_name),
            &Uuid::new_v4().to_string()[..4]
        );
        let _ = self.add_virtual_host(&dev_id, "group-lan")?;
        let group = self.publish_group_metadata(group_id)?;
        let catalog = self.metadata.export_snapshot();
        let (meta_pieces, obj_pieces) = GroupRegistry::collect_group_pieces(&group, &catalog);

        let mut synced_hashes = std::collections::BTreeSet::new();
        let mut bytes_synced = 0u64;

        let target_peer = self.peers.get(&dev_id).map(|p| p.value().clone());
        if let Some(peer) = target_peer {
            for h in meta_pieces.iter().chain(obj_pieces.iter()) {
                if let Ok(Some(bytes)) = self.get_piece_raw(h) {
                    if peer.put_shard(h, &bytes).await.is_ok() {
                        bytes_synced += bytes.len() as u64;
                        synced_hashes.insert(h.clone());
                    }
                }
            }
        }

        let now = Utc::now();
        let updated = self.groups.update(group_id, |g| {
            g.devices.insert(
                dev_id.clone(),
                GroupDevice {
                    device_id: dev_id.clone(),
                    device_name: device_name.to_string(),
                    addr: format!("lan://{dev_id}"),
                    iroh_node_id: None,
                    transport: "local".into(),
                    is_local: true,
                    online: true,
                    joined_at: now,
                    last_seen: now,
                    have_pieces: synced_hashes,
                    uploaded_bytes: 0,
                    downloaded_bytes: bytes_synced,
                    device_profile: DeviceProfile::preset(DeviceClass::MacLaptop, device_name, 0.5),
                },
            );
            g.clone()
        })?;

        self.emit_event(
            OrganismEventKind::ViralMitosis,
            &dev_id,
            format!(
                "Device '{}' joined group '{}' and synced {} pieces ({} B) as a live Seeder",
                device_name,
                updated.name,
                updated.devices.get(&dev_id).map(|d| d.have_pieces.len()).unwrap_or(0),
                bytes_synced
            ),
        );

        Ok(GroupRegistry::build_overview(
            &updated,
            &catalog,
            &self.local_node_id,
            &self.lan_endpoint_url(),
            self.iroh_node_id().as_deref(),
        ))
    }
}

fn load_or_create_bee_name(path: &Path) -> String {
    if path.exists() {
        if let Ok(raw) = std::fs::read_to_string(path) {
            let trimmed = raw.trim();
            if !trimmed.is_empty() {
                return trimmed.to_string();
            }
        }
    }
    let user = std::env::var("USER")
        .or_else(|_| std::env::var("USERNAME"))
        .unwrap_or_else(|_| "Queen Bee".to_string());
    let pretty = if user.is_empty() {
        "Queen Bee".to_string()
    } else {
        let mut chars = user.chars();
        match chars.next() {
            Some(first) => first.to_uppercase().collect::<String>() + chars.as_str(),
            None => "Queen Bee".to_string(),
        }
    };
    if let Some(parent) = path.parent() {
        let _ = std::fs::create_dir_all(parent);
    }
    let _ = std::fs::write(path, &pretty);
    pretty
}

fn load_pollinator_passes(path: &Path) -> BTreeMap<String, PollinatorPass> {
    if path.exists() {
        if let Ok(raw) = std::fs::read_to_string(path) {
            if let Ok(parsed) = serde_json::from_str(&raw) {
                return parsed;
            }
        }
    }
    BTreeMap::new()
}

fn save_pollinator_passes(path: &Path, map: &BTreeMap<String, PollinatorPass>) -> Result<()> {
    if let Some(parent) = path.parent() {
        std::fs::create_dir_all(parent)?;
    }
    let json =
        serde_json::to_vec_pretty(map).map_err(|e| S3FlyError::Serialization(e.to_string()))?;
    std::fs::write(path, json)?;
    Ok(())
}

fn load_or_create_personal_vault(path: &Path) -> PersonalVaultKey {
    if path.exists() {
        if let Ok(raw) = std::fs::read_to_string(path) {
            let trimmed = raw.trim();
            if trimmed.len() >= 8 {
                return PersonalVaultKey::from_recovery_phrase(trimmed);
            }
        }
    }
    let key = PersonalVaultKey::generate();
    if let Some(parent) = path.parent() {
        let _ = std::fs::create_dir_all(parent);
    }
    let _ = std::fs::write(path, key.recovery_phrase());
    key
}

fn compute_lan_endpoint(bind_addr: &str) -> String {
    let clean = bind_addr
        .trim_start_matches("http://")
        .trim_start_matches("https://");
    let port = clean.rsplit(':').next().unwrap_or("9000");
    if clean.starts_with("0.0.0.0:") {
        if let Some(lan_ip) = detect_lan_ip() {
            return format!("http://{lan_ip}:{port}");
        }
        return format!("http://127.0.0.1:{port}");
    }
    if clean.starts_with("127.0.0.1:") {
        return format!("http://{clean}");
    }
    format!("http://{clean}")
}

#[cfg(test)]
mod tests {
    use super::*;

    #[tokio::test]
    async fn ten_host_hive_survives_three_dead_nodes_and_bit_rot_then_self_heals() {
        let dir = std::env::temp_dir().join(format!("s3-fly-hive-{}", Uuid::new_v4()));
        let hive = HiveOrganism::boot(
            &dir,
            "bee-queen",
            "127.0.0.1:9000",
            "az-alpha",
            9, // 10 total independent on-disk hosts -> RS(6, 4) > 11 nines!
            "test-cluster-secret",
            SigV4Credentials::default(),
        )
        .unwrap();

        hive.create_bucket("bio-vault").unwrap();
        let payload = Bytes::from("Eleven nines bio-distributed S3-Fly payload! ".repeat(200));
        let meta = hive
            .put_object(
                "bio-vault",
                "dna/genome.bin",
                payload.clone(),
                "application/octet-stream".into(),
                BTreeMap::new(),
                None,
            )
            .await
            .unwrap();
        assert_eq!(meta.shards.len(), 10);

        // Flush L1 cache so GET must traverse the erasure-coded swarm
        hive.cache.invalidate_prefix("bio-vault/");

        // Kill 3 hosts + inject silent disk bit-rot on a 4th host = 4 simultaneous faults!
        hive.kill_node("bee-host-01").unwrap();
        hive.kill_node("bee-host-04").unwrap();
        hive.kill_node("bee-host-07").unwrap();
        let rot = hive.inject_bit_rot().unwrap();
        assert!(rot.injected);

        // Read MUST STILL SUCCEED via hedged quorum + BLAKE3 immune filter + RS(6,4) reconstruction!
        let (_, recovered) = hive
            .get_object("bio-vault", "dna/genome.bin", None)
            .await
            .unwrap();
        assert_eq!(recovered, payload);

        // Revive hosts & trigger Macrophage healing sweep
        hive.revive_node("bee-host-01").unwrap();
        hive.revive_node("bee-host-04").unwrap();
        hive.revive_node("bee-host-07").unwrap();
        let heal = hive.heal_swarm().await.unwrap();
        assert!(heal.shards_healed >= 1);

        // Trigger AI Cortex evolutionary optimization step
        let decision = hive.evolve_cortex();
        assert_eq!(decision.generation, 1);

        let status = hive.organism_status();
        assert!(status.durability.meets_eleven_nines);
        assert!(status.durability.meets_four_nines_availability);

        let _ = std::fs::remove_dir_all(&dir);
    }

    #[tokio::test]
    async fn storage_visibility_zero_knowledge_vault_and_folder_browser_search() {
        let dir = std::env::temp_dir().join(format!("s3-fly-vault-{}", Uuid::new_v4()));
        let hive = HiveOrganism::boot(
            &dir,
            "mac-alice",
            "127.0.0.1:9110",
            "az-alpha",
            9,
            "cluster-secret",
            SigV4Credentials::default(),
        )
        .unwrap();

        let grp = hive
            .create_group_with_passphrase("Family Hive", Some("sunflower-99"), Some("family-shared"))
            .unwrap();

        // 1. Common bucket (shared with group)
        hive.create_folder("family-shared", "photos/2026").await.unwrap();
        hive.put_object(
            "family-shared",
            "photos/2026/beach-notes.txt",
            Bytes::from("Hello from Maui!"),
            "text/plain".into(),
            BTreeMap::new(),
            None,
        )
        .await
        .unwrap();

        // 2. Private Vault bucket (zero-knowledge encrypted, yet RS shards replicated across group)
        hive.create_bucket_with_visibility(
            "alice-private",
            StorageVisibility::PrivateVault,
            Some(&grp.group.id),
        )
        .unwrap();
        hive.put_object(
            "alice-private",
            "taxes/2026-return.txt",
            Bytes::from("TOP SECRET TAX RETURN"),
            "text/plain".into(),
            BTreeMap::new(),
            None,
        )
        .await
        .unwrap();

        // 3. Local-Only bucket (never included in group torrent!)
        hive.create_bucket_with_visibility("mac-scratch", StorageVisibility::LocalOnly, None)
            .unwrap();
        hive.put_object(
            "mac-scratch",
            "temp.txt",
            Bytes::from("local scratch"),
            "text/plain".into(),
            BTreeMap::new(),
            None,
        )
        .await
        .unwrap();

        // Verify group catalog slicing:
        // - family-shared keeps plaintext key
        // - alice-private scrubs plaintext key to opaque vault/<hex>.enc while preserving shards!
        // - mac-scratch is excluded completely
        let latest_grp = hive.groups.get(&grp.group.id).unwrap();
        let snap = hive.metadata.export_snapshot();
        let sliced = GroupRegistry::slice_catalog_for_group(&latest_grp, &snap);
        assert!(sliced.buckets.contains_key("family-shared"));
        assert!(sliced.buckets.contains_key("alice-private"));
        assert!(!sliced.buckets.contains_key("mac-scratch"));

        let vault_objs = sliced.objects.get("alice-private").unwrap();
        assert!(!vault_objs.contains_key("taxes/2026-return.txt"));
        assert!(vault_objs.keys().next().unwrap().starts_with("vault/"));

        // Verify folder browsing & breadcrumbs
        let root_view = hive.browse_bucket("family-shared", "").unwrap();
        assert_eq!(root_view.folders.len(), 1);
        assert_eq!(root_view.folders[0].name, "photos");

        let sub_view = hive.browse_bucket("family-shared", "photos/2026").unwrap();
        assert_eq!(sub_view.files.len(), 1);
        assert_eq!(sub_view.files[0].name, "beach-notes.txt");
        assert!(sub_view.files[0].previewable);

        // Verify preview & global fuzzy search
        let prev = hive
            .preview_object("family-shared", "photos/2026/beach-notes.txt")
            .await
            .unwrap();
        assert_eq!(prev.kind, "text");
        assert_eq!(prev.text_preview.as_deref(), Some("Hello from Maui!"));

        let hits = hive.search_all("beach").files;
        assert_eq!(hits.len(), 1);
        assert_eq!(hits[0].name, "beach-notes.txt");

        let _ = std::fs::remove_dir_all(&dir);
    }

    #[tokio::test]
    async fn per_file_scope_isolation_pollinator_passes_and_youth_migration() {
        let dir = std::env::temp_dir().join(format!("s3-hive-lanes-{}", Uuid::new_v4()));
        let hive = HiveOrganism::boot(
            &dir,
            "bee-queen-01",
            "127.0.0.1:9122",
            "az-alpha",
            9, // includes 2 aging devices (bee-host-08 5.8yr, bee-host-09 6.5yr) & 7 fresh Macs/iPhones!
            "cluster-secret",
            SigV4Credentials::default(),
        )
        .unwrap();

        hive.create_bucket("family-hive").unwrap();
        let owner = hive.local_viewer();

        // Upload 3 distinct files into the SAME bucket under 3 different lanes: Common, Private, Local!
        hive.put_object_scoped(
            "family-hive",
            "vacation.txt",
            Bytes::from("Shared family photo list"),
            "text/plain".into(),
            BTreeMap::new(),
            None,
            Some(StorageVisibility::Common),
            Some(&owner),
        )
        .await
        .unwrap();

        hive.put_object_scoped(
            "family-hive",
            "passport.txt",
            Bytes::from("My private passport scan"),
            "text/plain".into(),
            BTreeMap::new(),
            None,
            Some(StorageVisibility::PrivateVault),
            Some(&owner),
        )
        .await
        .unwrap();

        hive.put_object_scoped(
            "family-hive",
            "mac-draft.txt",
            Bytes::from("Local Mac scratchpad"),
            "text/plain".into(),
            BTreeMap::new(),
            None,
            Some(StorageVisibility::LocalOnly),
            Some(&owner),
        )
        .await
        .unwrap();

        // 1. Owner sees strict per-lane separation: NO file appears in the wrong tab!
        let common_view = hive
            .browse_bucket_for_viewer("family-hive", "", Some(StorageVisibility::Common), &owner)
            .unwrap();
        assert_eq!(common_view.files.len(), 1);
        assert_eq!(common_view.files[0].name, "vacation.txt");
        assert_eq!(common_view.common_count, 1);
        assert_eq!(common_view.private_count, 1);
        assert_eq!(common_view.local_count, 1);

        let private_view = hive
            .browse_bucket_for_viewer(
                "family-hive",
                "",
                Some(StorageVisibility::PrivateVault),
                &owner,
            )
            .unwrap();
        assert_eq!(private_view.files.len(), 1);
        assert_eq!(private_view.files[0].name, "passport.txt");

        let local_view = hive
            .browse_bucket_for_viewer("family-hive", "", Some(StorageVisibility::LocalOnly), &owner)
            .unwrap();
        assert_eq!(local_view.files.len(), 1);
        assert_eq!(local_view.files[0].name, "mac-draft.txt");

        // 2. Issue a Pollinator Guest Pass for a visiting friend ("Alex")
        let pass = hive
            .issue_pollinator_pass("Alex", Vec::new(), true, Some(24))
            .unwrap();
        assert!(pass.pass_id.starts_with("pol-"));
        let pollinator = hive.resolve_viewer_by_pass(&pass.pass_id).unwrap();

        // Pollinator sees Common file ONLY (private_count == 0, local_count == 0!)
        let guest_common = hive
            .browse_bucket_for_viewer(
                "family-hive",
                "",
                Some(StorageVisibility::Common),
                &pollinator,
            )
            .unwrap();
        assert_eq!(guest_common.files.len(), 1);
        assert_eq!(guest_common.files[0].name, "vacation.txt");
        assert_eq!(guest_common.private_count, 0);
        assert_eq!(guest_common.local_count, 0);

        // Pollinator CANNOT view Private or Local files, CANNOT download them, and CANNOT search them!
        let guest_priv = hive
            .browse_bucket_for_viewer(
                "family-hive",
                "",
                Some(StorageVisibility::PrivateVault),
                &pollinator,
            )
            .unwrap();
        assert!(guest_priv.vault_locked);
        assert!(guest_priv.files.is_empty());

        assert!(hive
            .get_object_for_viewer("family-hive", "passport.txt", None, &pollinator)
            .await
            .is_err());
        assert!(hive
            .get_object_for_viewer("family-hive", "mac-draft.txt", None, &pollinator)
            .await
            .is_err());
        assert!(hive
            .search_all_for_viewer("passport", &pollinator)
            .files
            .is_empty());

        // Pollinator CAN upload to Common (tagged as "Alex (Pollinator)"), CANNOT upload to Private!
        let guest_up = hive
            .put_object_scoped(
                "family-hive",
                "alex-hello.txt",
                Bytes::from("Hey from Alex!"),
                "text/plain".into(),
                BTreeMap::new(),
                None,
                Some(StorageVisibility::Common),
                Some(&pollinator),
            )
            .await
            .unwrap();
        assert_eq!(guest_up.uploaded_by_name, "Alex (Pollinator)");
        assert!(hive
            .put_object_scoped(
                "family-hive",
                "sneaky.txt",
                Bytes::from("nope"),
                "text/plain".into(),
                BTreeMap::new(),
                None,
                Some(StorageVisibility::PrivateVault),
                Some(&pollinator),
            )
            .await
            .is_err());

        // Revoking the Pollinator Pass invalidates it immediately
        hive.revoke_pollinator_pass(&pass.pass_id).unwrap();
        assert!(hive.resolve_viewer_by_pass(&pass.pass_id).is_none());

        // 3. Autonomous Youth Migration shifts shards off aging 5.8yr / 6.5yr devices -> newer Macs/iPhones!
        let mig = hive.migrate_from_aging_devices().await.unwrap();
        assert!(mig.aging_nodes_scanned >= 2);
        assert!(mig.youth_targets_available >= 5);
        assert!(
            mig.shards_migrated >= 1,
            "expected at least 1 shard migrated off aging drives, got 0"
        );
        // Verify objects still decrypt 100% cleanly after Youth Migration!
        hive.cache.invalidate_prefix("family-hive/");
        let (_, plain) = hive
            .get_object_for_viewer("family-hive", "passport.txt", None, &owner)
            .await
            .unwrap();
        assert_eq!(plain, Bytes::from("My private passport scan"));

        let _ = std::fs::remove_dir_all(&dir);
    }
}
