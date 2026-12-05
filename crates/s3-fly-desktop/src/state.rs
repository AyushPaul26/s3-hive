use bytes::Bytes;
use chrono::Utc;
use parking_lot::RwLock;
use s3_fly_core::crypto::{
    generate_presigned_url, generate_presigned_url_with_params, SigV4Credentials,
};
use s3_fly_core::{
    BucketConfig, EncryptionConfig, NodeInfo, NodeState, ObjectMetadata, OrganismEvent,
    VersioningState,
};
use s3_fly_server::build_router;
use s3_fly_swarm::{GroupOverview, HiveOrganism, OrganismStatus};
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::sync::Arc;
use tokio::net::TcpListener;
use tokio::runtime::Runtime;
use tokio::sync::oneshot;

/// Live non-blocking background transfer state observed by the 60fps GPUI UI.
#[derive(Debug, Clone)]
pub struct TransferProgress {
    pub title: String,
    pub detail: String,
    pub fraction: f64,
}

/// Shared Rust application core (Discord Project Phoenix architecture):
/// ALL heavy disk I/O, AES-256-GCM encryption, and Reed-Solomon encoding run on the
/// background Tokio runtime — NEVER blocking the macOS Metal GPUI UI thread!
pub struct DesktopCore {
    pub rt: Arc<Runtime>,
    pub hive: Arc<HiveOrganism>,
    pub endpoint_url: String,
    pub transfer: Arc<RwLock<Option<TransferProgress>>>,
    pub next_host_seq: usize,
    pub next_bucket_seq: usize,
    pub next_obj_seq: usize,
    pub next_group_seq: usize,
    pub next_device_seq: usize,
}

impl DesktopCore {
    pub fn boot() -> Self {
        let rt = Arc::new(
            tokio::runtime::Builder::new_multi_thread()
                .enable_all()
                .worker_threads(4)
                .build()
                .expect("failed to start Tokio runtime"),
        );

        let data_dir = std::env::var("S3_FLY_DATA_DIR")
            .map(PathBuf::from)
            .unwrap_or_else(|_| PathBuf::from("./.s3-fly-desktop-data"));

        let creds = SigV4Credentials::default();

        // Bind S3 REST API server on 127.0.0.1:9000 (fallback to ephemeral port if busy)
        let (listener, bind_addr) = rt.block_on(async {
            match TcpListener::bind("127.0.0.1:9000").await {
                Ok(l) => {
                    let addr = l.local_addr().unwrap().to_string();
                    (l, addr)
                }
                Err(_) => {
                    let l = TcpListener::bind("127.0.0.1:0").await.expect("bind fallback");
                    let addr = l.local_addr().unwrap().to_string();
                    (l, addr)
                }
            }
        });
        let endpoint_url = format!("http://{bind_addr}");

        let hive = HiveOrganism::boot(
            &data_dir,
            "bee-queen-01",
            &bind_addr,
            "az-alpha",
            9, // 10 independent on-disk hosts -> RS(6, 4) > 15 nines durability!
            "s3-fly-desktop-cluster-secret",
            creds,
        )
        .expect("failed to boot S3-Fly hive");

        // Seed clean starter buckets & sample objects if freshly booted
        if hive.list_buckets().is_empty() {
            let _ = hive.create_bucket("hive-media");
            let _ = hive.set_bucket_versioning("hive-media", VersioningState::Enabled);
            let _ = hive.create_bucket("dna-backups");
            let _ = hive.create_bucket("telemetry-logs");

            let h = Arc::clone(&hive);
            rt.block_on(async move {
                let mut m1 = BTreeMap::new();
                m1.insert("organism".into(), "s3-fly".into());
                let _ = h
                    .put_object(
                        "hive-media",
                        "welcome-to-s3-fly.txt",
                        Bytes::from(
                            "Welcome to S3-Fly!\n\nEvery file you drop or upload here is:\n1. Encrypted with AES-256-GCM (SSE-S3)\n2. Reed-Solomon erasure coded RS(6,4) across 10 independent failure domains (>15 nines durability)\n3. Verified on read and background scrub via BLAKE3 Merkle hashes\n",
                        ),
                        "text/plain".into(),
                        m1,
                        None,
                    )
                    .await;

                let _ = h
                    .put_object(
                        "hive-media",
                        "colony-config.json",
                        Bytes::from(
                            "{\n  \"profile\": \"RS(6,4)\",\n  \"durability_nines\": 15.9,\n  \"availability_nines\": 7.5,\n  \"hedged_read_fanout\": 2\n}\n",
                        ),
                        "application/json".into(),
                        BTreeMap::new(),
                        None,
                    )
                    .await;

                let _ = h
                    .put_object(
                        "dna-backups",
                        "cluster-snapshot-001.bin",
                        Bytes::from("REED-SOLOMON-PROTECTED-SNAPSHOT-PAYLOAD-".repeat(64)),
                        "application/octet-stream".into(),
                        BTreeMap::new(),
                        None,
                    )
                    .await;
            });
        }

        // Seed a default Swarm Group bound to `hive-media` if none exist yet
        if hive.list_groups().is_empty() {
            let _ = hive.create_group("Personal Hive", Some("hive-media"));
        }

        // Launch live S3 REST API + Swarm RPC + /_fly/* Control HTTP Server
        let app = build_router(Arc::clone(&hive), endpoint_url.clone());
        rt.spawn(async move {
            let _ = axum::serve(listener, app).await;
        });

        // Start autonomous biological background loops
        let h_bg = Arc::clone(&hive);
        rt.spawn(async move {
            let _ = h_bg.spawn_background_loops();
        });

        let host_count = hive.list_nodes().len();
        let bucket_count = hive.list_buckets().len();
        let group_count = hive.list_groups().len();
        Self {
            rt,
            hive,
            endpoint_url,
            transfer: Arc::new(RwLock::new(None)),
            next_host_seq: host_count,
            next_bucket_seq: bucket_count + 1,
            next_obj_seq: 1,
            next_group_seq: group_count + 1,
            next_device_seq: 1,
        }
    }

    pub fn list_groups(&self) -> Vec<GroupOverview> {
        self.hive.list_groups()
    }

    pub fn create_next_group(&mut self) -> Result<GroupOverview, String> {
        let names = [
            "Family Cloud",
            "Studio Assets",
            "Team Vault",
            "Travel Media",
            "Work Archive",
        ];
        let idx = self.next_group_seq.saturating_sub(1);
        let name = if idx < names.len() {
            names[idx].to_string()
        } else {
            format!("Swarm Group {:02}", self.next_group_seq)
        };
        self.next_group_seq += 1;
        self.hive
            .create_group(&name, None)
            .map_err(|e| e.to_string())
    }

    pub fn spawn_join_group_magnet(
        &self,
        magnet_uri: String,
    ) -> oneshot::Receiver<Result<String, String>> {
        let (tx, rx) = oneshot::channel();
        let hive = Arc::clone(&self.hive);
        let transfer = Arc::clone(&self.transfer);
        self.rt.spawn(async move {
            *transfer.write() = Some(TransferProgress {
                title: "Joining BitTorrent Swarm Group...".into(),
                detail: "Authenticating magnet secret, pulling 16 KiB metadata torrent & syncing pieces...".into(),
                fraction: 0.4,
            });
            let res = hive
                .join_group_by_magnet(&magnet_uri)
                .await
                .map(|ov| {
                    format!(
                        "Joined '{}' ({} pieces synced · {:.0}% seeding)",
                        ov.group.name, ov.total_pieces, ov.local_seed_percent
                    )
                })
                .map_err(|e| e.to_string());
            *transfer.write() = None;
            let _ = tx.send(res);
        });
        rx
    }

    pub fn spawn_add_group_device(
        &mut self,
        group_id: String,
    ) -> oneshot::Receiver<Result<String, String>> {
        let names = ["MacBook-Air", "Studio-iMac", "Linux-NAS", "Home-Mini", "Edge-Box"];
        let label = format!(
            "{}-{}",
            names[(self.next_device_seq.saturating_sub(1)) % names.len()],
            self.next_device_seq
        );
        self.next_device_seq += 1;

        let (tx, rx) = oneshot::channel();
        let hive = Arc::clone(&self.hive);
        let transfer = Arc::clone(&self.transfer);
        self.rt.spawn(async move {
            *transfer.write() = Some(TransferProgress {
                title: format!("Connecting '{label}' to group swarm..."),
                detail: "Replicating metadata torrent & rarest-first pieces onto new device...".into(),
                fraction: 0.5,
            });
            let res = hive
                .add_local_device_to_group(&group_id, &label)
                .await
                .map(|ov| {
                    format!(
                        "Device '{label}' joined '{}' ({} devices seeding {} pieces)",
                        ov.group.name,
                        ov.group.devices.len(),
                        ov.total_pieces
                    )
                })
                .map_err(|e| e.to_string());
            *transfer.write() = None;
            let _ = tx.send(res);
        });
        rx
    }

    pub fn spawn_sync_group(&self, group_id: String) -> oneshot::Receiver<Result<String, String>> {
        let (tx, rx) = oneshot::channel();
        let hive = Arc::clone(&self.hive);
        self.rt.spawn(async move {
            let res = hive
                .sync_group(&group_id)
                .await
                .map(|ov| {
                    format!(
                        "Synced '{}' (rev #{} · info_hash {}.. · {} devices)",
                        ov.group.name,
                        ov.group.metadata_torrent.revision,
                        &ov.group.metadata_torrent.metadata_info_hash[..8],
                        ov.group.devices.len()
                    )
                })
                .map_err(|e| e.to_string());
            let _ = tx.send(res);
        });
        rx
    }

    pub fn active_transfer(&self) -> Option<TransferProgress> {
        self.transfer.read().clone()
    }

    pub fn snapshot(
        &self,
    ) -> (
        OrganismStatus,
        Vec<NodeInfo>,
        Vec<BucketConfig>,
        Vec<OrganismEvent>,
    ) {
        (
            self.hive.organism_status(),
            self.hive.list_nodes(),
            self.hive.list_buckets(),
            self.hive.recent_events(),
        )
    }

    pub fn list_objects(&self, bucket: &str) -> Vec<ObjectMetadata> {
        self.hive
            .list_objects_v2(bucket, "", None, 500, None)
            .map(|r| r.contents)
            .unwrap_or_default()
    }

    pub fn object_count(&self, bucket: &str) -> usize {
        self.hive
            .list_objects_v2(bucket, "", None, 500, None)
            .map(|r| r.contents.len())
            .unwrap_or(0)
    }

    pub fn create_next_bucket(&mut self) -> Result<String, String> {
        let name = format!("bucket-{:02}", self.next_bucket_seq);
        self.next_bucket_seq += 1;
        self.hive
            .create_bucket(&name)
            .map(|_| name)
            .map_err(|e| e.to_string())
    }

    /// Non-blocking background upload on Tokio: reads files from disk, encrypts (AES-256-GCM),
    /// Reed-Solomon encodes RS(6,4), and scatters 10 shards in parallel WITHOUT ever freezing UI!
    pub fn spawn_upload_local_paths(
        &self,
        bucket: String,
        paths: Vec<PathBuf>,
        tech_labels: bool,
    ) -> oneshot::Receiver<Result<String, String>> {
        let (tx, rx) = oneshot::channel();
        let hive = Arc::clone(&self.hive);
        let transfer = Arc::clone(&self.transfer);

        self.rt.spawn(async move {
            *transfer.write() = Some(TransferProgress {
                title: "Scanning selected files...".into(),
                detail: format!("Preparing upload into '{bucket}'"),
                fraction: 0.05,
            });

            let scan_res = tokio::task::spawn_blocking(move || {
                let mut files: Vec<(String, PathBuf, u64)> = Vec::new();
                for p in &paths {
                    collect_files(p, p.parent(), &mut files)?;
                }
                Ok::<_, String>(files)
            })
            .await;

            let files = match scan_res {
                Ok(Ok(f)) if !f.is_empty() => f,
                Ok(Ok(_)) => {
                    *transfer.write() = None;
                    let _ = tx.send(Err("No readable files selected".into()));
                    return;
                }
                Ok(Err(e)) => {
                    *transfer.write() = None;
                    let _ = tx.send(Err(e));
                    return;
                }
                Err(e) => {
                    *transfer.write() = None;
                    let _ = tx.send(Err(e.to_string()));
                    return;
                }
            };

            let total_files = files.len();
            let total_bytes: u64 = files.iter().map(|(_, _, sz)| *sz).sum();
            let mut done_bytes = 0u64;
            let mut last_key = String::new();

            for (idx, (key, path, file_size)) in files.into_iter().enumerate() {
                let base_frac = if total_bytes > 0 {
                    done_bytes as f64 / total_bytes as f64
                } else {
                    idx as f64 / total_files as f64
                };

                *transfer.write() = Some(TransferProgress {
                    title: format!(
                        "Uploading '{}' ({}/{}) — {}",
                        key,
                        idx + 1,
                        total_files,
                        crate::theme::format_bytes(file_size)
                    ),
                    detail: if tech_labels {
                        "Reading disk -> AES-256-GCM encrypt -> RS(6,4) shard scatter...".into()
                    } else {
                        "Encrypting and distributing safely across your 10-cell hive...".into()
                    },
                    fraction: (base_frac * 0.85 + 0.08).clamp(0.08, 0.96),
                });

                let read_path = path.clone();
                let raw = match tokio::task::spawn_blocking(move || std::fs::read(&read_path)).await
                {
                    Ok(Ok(bytes)) => bytes,
                    Ok(Err(e)) => {
                        *transfer.write() = None;
                        let _ = tx.send(Err(format!("Failed reading {}: {e}", path.display())));
                        return;
                    }
                    Err(e) => {
                        *transfer.write() = None;
                        let _ = tx.send(Err(e.to_string()));
                        return;
                    }
                };

                let content_type = guess_mime(&key).to_string();
                let mut user_meta = BTreeMap::new();
                user_meta.insert("uploaded-via".into(), "s3-fly-desktop".into());

                match hive
                    .put_object(&bucket, &key, Bytes::from(raw), content_type, user_meta, None)
                    .await
                {
                    Ok(meta) => {
                        done_bytes += meta.size;
                        last_key = key;
                    }
                    Err(e) => {
                        *transfer.write() = None;
                        let _ = tx.send(Err(e.to_string()));
                        return;
                    }
                }
            }

            *transfer.write() = None;
            let summary = if total_files == 1 {
                if tech_labels {
                    format!(
                        "Uploaded '{last_key}' ({}) — AES-256-GCM + RS(6,4) across 10 hosts",
                        crate::theme::format_bytes(done_bytes)
                    )
                } else {
                    format!(
                        "Saved '{last_key}' ({}) safely across your hive",
                        crate::theme::format_bytes(done_bytes)
                    )
                }
            } else if tech_labels {
                format!(
                    "Uploaded {total_files} files ({}) to '{bucket}' with RS(6,4) protection",
                    crate::theme::format_bytes(done_bytes)
                )
            } else {
                format!(
                    "Saved {total_files} files ({}) safely into '{bucket}'",
                    crate::theme::format_bytes(done_bytes)
                )
            };
            let _ = tx.send(Ok(summary));
        });

        rx
    }

    /// Non-blocking background download: fetches quorum shards, verifies BLAKE3, decrypts,
    /// and writes to `dest` on Tokio without freezing the UI.
    pub fn spawn_download_object(
        &self,
        bucket: String,
        key: String,
        dest: PathBuf,
    ) -> oneshot::Receiver<Result<String, String>> {
        let (tx, rx) = oneshot::channel();
        let hive = Arc::clone(&self.hive);
        let transfer = Arc::clone(&self.transfer);

        self.rt.spawn(async move {
            *transfer.write() = Some(TransferProgress {
                title: format!("Downloading '{key}'..."),
                detail: "Reconstructing verified file from hive cells...".into(),
                fraction: 0.35,
            });

            match hive.get_object(&bucket, &key, None).await {
                Ok((_, bytes)) => {
                    let len = bytes.len() as u64;
                    let write_dest = dest.clone();
                    let write_res = tokio::task::spawn_blocking(move || {
                        std::fs::write(&write_dest, &bytes)
                    })
                    .await;
                    *transfer.write() = None;
                    match write_res {
                        Ok(Ok(())) => {
                            let _ = tx.send(Ok(format!(
                                "Saved '{key}' ({}) to {}",
                                crate::theme::format_bytes(len),
                                dest.display()
                            )));
                        }
                        Ok(Err(e)) => {
                            let _ = tx.send(Err(format!("Failed writing {}: {e}", dest.display())));
                        }
                        Err(e) => {
                            let _ = tx.send(Err(e.to_string()));
                        }
                    }
                }
                Err(e) => {
                    *transfer.write() = None;
                    let _ = tx.send(Err(e.to_string()));
                }
            }
        });

        rx
    }

    pub fn spawn_upload_demo(&mut self, bucket: String) -> oneshot::Receiver<Result<String, String>> {
        let seq = self.next_obj_seq;
        self.next_obj_seq += 1;
        let key = format!("sample-{seq:03}.txt");
        let (tx, rx) = oneshot::channel();
        let hive = Arc::clone(&self.hive);

        self.rt.spawn(async move {
            let body = Bytes::from(
                format!(
                    "S3-Fly Sample Object #{seq} @ {}\nProtected by Reed-Solomon RS(6,4) + BLAKE3 + AES-256-GCM\n",
                    Utc::now().to_rfc3339()
                )
                .repeat(16),
            );
            let res = hive
                .put_object(&bucket, &key, body, "text/plain".into(), BTreeMap::new(), None)
                .await
                .map(|m| {
                    format!(
                        "Created '{key}' ({}) — {} shards distributed",
                        crate::theme::format_bytes(m.size),
                        m.shards.len()
                    )
                })
                .map_err(|e| e.to_string());
            let _ = tx.send(res);
        });

        rx
    }

    pub fn spawn_verify_object(
        &self,
        bucket: String,
        key: String,
    ) -> oneshot::Receiver<Result<String, String>> {
        let (tx, rx) = oneshot::channel();
        let hive = Arc::clone(&self.hive);
        let transfer = Arc::clone(&self.transfer);

        self.rt.spawn(async move {
            *transfer.write() = Some(TransferProgress {
                title: format!("Verifying '{key}'..."),
                detail: "Running hedged quorum read & BLAKE3 integrity verification...".into(),
                fraction: 0.5,
            });
            let started = std::time::Instant::now();
            hive.cache.invalidate_prefix(&format!("{bucket}/{key}#"));
            let res = hive
                .get_object(&bucket, &key, None)
                .await
                .map(|(meta, bytes)| {
                    let ms = started.elapsed().as_secs_f64() * 1000.0;
                    format!(
                        "Verified '{key}' ({}) via RS quorum in {ms:.2}ms • BLAKE3 {}..",
                        crate::theme::format_bytes(bytes.len() as u64),
                        &meta.blake3_root[..10]
                    )
                })
                .map_err(|e| e.to_string());
            *transfer.write() = None;
            let _ = tx.send(res);
        });

        rx
    }

    pub fn spawn_heal_swarm(&self, tech_labels: bool) -> oneshot::Receiver<Result<String, String>> {
        let (tx, rx) = oneshot::channel();
        let hive = Arc::clone(&self.hive);
        let transfer = Arc::clone(&self.transfer);

        self.rt.spawn(async move {
            *transfer.write() = Some(TransferProgress {
                title: if tech_labels {
                    "Macrophage Self-Healing Sweep...".into()
                } else {
                    "Checking Hive Health...".into()
                },
                detail: "Verifying all stored pieces and repairing any missing or corrupted shards...".into(),
                fraction: 0.45,
            });
            let res = hive
                .heal_swarm()
                .await
                .map(|rep| {
                    if tech_labels {
                        format!(
                            "Macrophage repair finished: checked {} shards, caught {} bit-rot, healed {} shard(s)",
                            rep.shards_checked, rep.bit_rot_found, rep.shards_healed
                        )
                    } else if rep.shards_healed > 0 {
                        format!(
                            "Hive self-repaired {} damaged piece(s) — all files 100% intact",
                            rep.shards_healed
                        )
                    } else {
                        "Hive health check complete — every file verified 100% intact".into()
                    }
                })
                .map_err(|e| e.to_string());
            *transfer.write() = None;
            let _ = tx.send(res);
        });

        rx
    }

    pub fn delete_object(&self, bucket: &str, key: &str) -> Result<String, String> {
        self.hive
            .delete_object(bucket, key, None, "desktop-ui")
            .map(|(dm, _)| {
                if dm {
                    format!("Archived '{key}' with DeleteMarker (versioning preserved history)")
                } else {
                    format!("Deleted '{key}' from '{bucket}'")
                }
            })
            .map_err(|e| e.to_string())
    }

    pub fn toggle_versioning(&self, bucket: &str) -> Result<String, String> {
        let cfg = self.hive.get_bucket(bucket).map_err(|e| e.to_string())?;
        let next = match cfg.versioning {
            VersioningState::Enabled => VersioningState::Suspended,
            _ => VersioningState::Enabled,
        };
        self.hive
            .set_bucket_versioning(bucket, next)
            .map_err(|e| e.to_string())?;
        Ok(format!("Versioning for '{bucket}' set to {next:?}"))
    }

    pub fn toggle_encryption(&self, bucket: &str) -> Result<String, String> {
        let cfg = self.hive.get_bucket(bucket).map_err(|e| e.to_string())?;
        let next = !cfg.encryption.enabled;
        self.hive
            .set_bucket_encryption(
                bucket,
                EncryptionConfig {
                    enabled: next,
                    algorithm: if next { "AES256".into() } else { "NONE".into() },
                },
            )
            .map_err(|e| e.to_string())?;
        Ok(format!(
            "SSE-S3 AES-256-GCM for '{bucket}' {}",
            if next { "enabled" } else { "disabled" }
        ))
    }

    /// Generate BOTH a browser-inline preview link AND a force-download attachment presigned link.
    pub fn presign_object_links(&self, bucket: &str, key: &str) -> (String, String) {
        let now = Utc::now();
        let preview = generate_presigned_url(
            &self.endpoint_url,
            "GET",
            bucket,
            key,
            &self.hive.creds,
            300,
            now,
        );
        let fname = key.rsplit('/').next().unwrap_or(key);
        let disp = format!("attachment; filename=\"{fname}\"");
        let download = generate_presigned_url_with_params(
            &self.endpoint_url,
            "GET",
            bucket,
            key,
            &self.hive.creds,
            300,
            now,
            &[("response-content-disposition", &disp)],
        );
        (download, preview)
    }

    pub fn hot_add_host(&mut self) -> Result<String, String> {
        let zones = ["az-alpha", "az-beta", "az-gamma", "az-delta", "az-epsilon"];
        let id = format!("bee-host-{:02}", self.next_host_seq);
        let zone = zones[self.next_host_seq % zones.len()];
        self.next_host_seq += 1;
        self.hive
            .add_virtual_host(&id, zone)
            .map(|n| {
                format!(
                    "Added {} ({}) — {} hosts now active",
                    n.id,
                    n.zone,
                    self.hive.list_nodes().len()
                )
            })
            .map_err(|e| e.to_string())
    }

    pub fn toggle_node_state(&self, node_id: &str, current: NodeState) -> Result<String, String> {
        if current == NodeState::Alive || current == NodeState::Suspect {
            self.hive
                .kill_node(node_id)
                .map(|_| format!("Host {node_id} taken offline — quorum continues via RS(k,m)"))
                .map_err(|e| e.to_string())
        } else {
            self.hive
                .revive_node(node_id)
                .map(|_| format!("Host {node_id} back online and rejoined pheromone routing"))
                .map_err(|e| e.to_string())
        }
    }

    pub fn revive_all_offline_nodes(&self) -> Result<String, String> {
        let mut revived = 0usize;
        for n in self.hive.list_nodes() {
            if n.state != NodeState::Alive {
                if self.hive.revive_node(&n.id).is_ok() {
                    revived += 1;
                }
            }
        }
        Ok(format!("Brought {revived} offline cell(s) back online"))
    }

    pub fn inject_bit_rot(&self) -> Result<String, String> {
        let res = self.hive.inject_bit_rot().map_err(|e| e.to_string())?;
        if res.injected {
            Ok(format!(
                "Bit-rot injected on {} ({}) — run Verify or Heal to watch RS + BLAKE3 repair it",
                res.node_id.unwrap_or_default(),
                res.object_key.unwrap_or_default()
            ))
        } else {
            Err("Upload at least one file first to inject bit-rot".into())
        }
    }

    pub fn evolve_cortex(&self) -> String {
        let dec = self.hive.evolve_cortex();
        format!(
            "AI Cortex Gen #{}: {} (fitness {:.1}% -> {:.1}%)",
            dec.generation,
            dec.rationale,
            dec.fitness_before * 100.0,
            dec.fitness_after * 100.0
        )
    }

    pub fn simulate_ransomware_burst(&self, bucket: &str) -> String {
        let mut triggered = false;
        for i in 0..14 {
            if self.hive.immune.evaluate_delete_burst(bucket, "rogue-bot-99") {
                triggered = true;
                if i == 13 {
                    let _ = self.hive.set_bucket_versioning(bucket, VersioningState::Enabled);
                }
            }
        }
        if triggered {
            format!("Ransomware Shield activated on '{bucket}' — auto-enabled Versioning & protected files")
        } else {
            "Burst below threshold".into()
        }
    }
}

fn collect_files(
    path: &Path,
    base_dir: Option<&Path>,
    out: &mut Vec<(String, PathBuf, u64)>,
) -> Result<(), String> {
    if path.is_file() {
        let key = base_dir
            .and_then(|b| path.strip_prefix(b).ok())
            .map(|rel| rel.to_string_lossy().replace('\\', "/"))
            .unwrap_or_else(|| {
                path.file_name()
                    .map(|n| n.to_string_lossy().to_string())
                    .unwrap_or_else(|| "uploaded.bin".to_string())
            });
        let size = std::fs::metadata(path).map(|m| m.len()).unwrap_or(0);
        out.push((key, path.to_path_buf(), size));
    } else if path.is_dir() {
        let entries = std::fs::read_dir(path)
            .map_err(|e| format!("Failed listing {}: {e}", path.display()))?;
        for entry in entries.flatten() {
            let p = entry.path();
            if p.file_name()
                .and_then(|n| n.to_str())
                .map(|s| s.starts_with('.'))
                .unwrap_or(false)
            {
                continue;
            }
            collect_files(&p, base_dir, out)?;
        }
    }
    Ok(())
}

fn guess_mime(key: &str) -> &'static str {
    let ext = key.rsplit('.').next().unwrap_or("").to_ascii_lowercase();
    match ext.as_str() {
        "txt" | "log" | "rs" | "md" => "text/plain",
        "json" => "application/json",
        "html" | "htm" => "text/html",
        "css" => "text/css",
        "js" => "application/javascript",
        "png" => "image/png",
        "jpg" | "jpeg" => "image/jpeg",
        "gif" => "image/gif",
        "webp" => "image/webp",
        "svg" => "image/svg+xml",
        "pdf" => "application/pdf",
        "mp4" => "video/mp4",
        "mov" => "video/quicktime",
        "mp3" => "audio/mpeg",
        "zip" => "application/zip",
        _ => "application/octet-stream",
    }
}
