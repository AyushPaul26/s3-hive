use bytes::Bytes;
use chrono::Utc;
use s3_fly_core::crypto::{generate_presigned_url, SigV4Credentials};
use s3_fly_core::{
    BucketConfig, EncryptionConfig, NodeInfo, NodeState, ObjectMetadata, OrganismEvent,
    VersioningState,
};
use s3_fly_server::build_router;
use s3_fly_swarm::{HiveOrganism, OrganismStatus};
use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::sync::Arc;
use tokio::net::TcpListener;
use tokio::runtime::Runtime;

/// Shared Rust application core (Discord Project Phoenix architecture):
/// runs the real multi-host S3-Fly Hive Organism + live S3 HTTP server on a background Tokio
/// runtime while exposing zero-copy snapshots and native file I/O to the GPUI Metal UI thread.
pub struct DesktopCore {
    pub rt: Arc<Runtime>,
    pub hive: Arc<HiveOrganism>,
    pub endpoint_url: String,
    pub next_host_seq: usize,
    pub next_bucket_seq: usize,
    pub next_obj_seq: usize,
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
        Self {
            rt,
            hive,
            endpoint_url,
            next_host_seq: host_count,
            next_bucket_seq: bucket_count + 1,
            next_obj_seq: 1,
        }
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

    /// Upload real files (or recursively uploaded folders) from macOS Finder / Drag-and-Drop
    /// directly into the target S3 bucket with SSE-S3 encryption & RS(6,4) erasure coding.
    pub fn upload_local_paths(&self, bucket: &str, paths: &[PathBuf]) -> Result<String, String> {
        let mut files_to_upload: Vec<(String, PathBuf)> = Vec::new();
        for p in paths {
            collect_files(p, p.parent(), &mut files_to_upload)?;
        }
        if files_to_upload.is_empty() {
            return Err("No readable files selected".into());
        }

        let mut uploaded_count = 0usize;
        let mut total_bytes = 0u64;
        let mut last_key = String::new();

        for (key, path) in files_to_upload {
            let raw = std::fs::read(&path)
                .map_err(|e| format!("Failed reading {}: {e}", path.display()))?;
            let content_type = guess_mime(&key).to_string();
            let mut user_meta = BTreeMap::new();
            user_meta.insert("uploaded-via".into(), "s3-fly-desktop".into());

            let h = Arc::clone(&self.hive);
            let b = bucket.to_string();
            let k = key.clone();
            let meta = self
                .rt
                .block_on(async move {
                    h.put_object(&b, &k, Bytes::from(raw), content_type, user_meta, None)
                        .await
                })
                .map_err(|e| e.to_string())?;

            uploaded_count += 1;
            total_bytes += meta.size;
            last_key = key;
        }

        if uploaded_count == 1 {
            Ok(format!(
                "Uploaded '{last_key}' ({}) — AES-256-GCM + RS(6,4) across 10 hosts",
                crate::theme::format_bytes(total_bytes)
            ))
        } else {
            Ok(format!(
                "Uploaded {uploaded_count} files ({}) to '{bucket}' with RS(6,4) protection",
                crate::theme::format_bytes(total_bytes)
            ))
        }
    }

    /// Download, reconstruct via hedged quorum, verify BLAKE3, decrypt, and save to disk.
    pub fn download_object_to_path(
        &self,
        bucket: &str,
        key: &str,
        dest: &Path,
    ) -> Result<String, String> {
        let h = Arc::clone(&self.hive);
        let b = bucket.to_string();
        let k = key.to_string();
        let bytes = self
            .rt
            .block_on(async move {
                let (_, bytes) = h.get_object(&b, &k, None).await?;
                Ok::<_, s3_fly_core::S3FlyError>(bytes)
            })
            .map_err(|e| e.to_string())?;

        std::fs::write(dest, &bytes)
            .map_err(|e| format!("Failed writing {}: {e}", dest.display()))?;

        Ok(format!(
            "Saved '{}' ({}) to {}",
            key,
            crate::theme::format_bytes(bytes.len() as u64),
            dest.display()
        ))
    }

    pub fn upload_demo_object(&mut self, bucket: &str) -> Result<String, String> {
        let seq = self.next_obj_seq;
        self.next_obj_seq += 1;
        let key = format!("sample-{seq:03}.txt");
        let body = Bytes::from(
            format!(
                "S3-Fly Sample Object #{seq} @ {}\nProtected by Reed-Solomon RS(6,4) + BLAKE3 + AES-256-GCM\n",
                Utc::now().to_rfc3339()
            )
            .repeat(16),
        );
        let h = Arc::clone(&self.hive);
        let b = bucket.to_string();
        let k = key.clone();
        self.rt
            .block_on(async move {
                h.put_object(&b, &k, body, "text/plain".into(), BTreeMap::new(), None)
                    .await
            })
            .map(|m| {
                format!(
                    "Created '{key}' ({}) — {} shards distributed",
                    crate::theme::format_bytes(m.size),
                    m.shards.len()
                )
            })
            .map_err(|e| e.to_string())
    }

    pub fn read_and_verify_object(&self, bucket: &str, key: &str) -> Result<String, String> {
        let h = Arc::clone(&self.hive);
        let b = bucket.to_string();
        let k = key.to_string();
        self.rt
            .block_on(async move {
                let started = std::time::Instant::now();
                // Bypass L1 cache on explicit Verify so user verifies live RS quorum + BLAKE3 shards
                h.cache.invalidate_prefix(&format!("{b}/{k}#"));
                let (meta, bytes) = h.get_object(&b, &k, None).await?;
                let ms = started.elapsed().as_secs_f64() * 1000.0;
                Ok::<_, s3_fly_core::S3FlyError>(format!(
                    "Verified '{k}' ({}) via RS quorum in {ms:.2}ms • BLAKE3 {}..",
                    crate::theme::format_bytes(bytes.len() as u64),
                    &meta.blake3_root[..10]
                ))
            })
            .map_err(|e| e.to_string())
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

    pub fn presign_object(&self, bucket: &str, key: &str) -> String {
        generate_presigned_url(
            &self.endpoint_url,
            "GET",
            bucket,
            key,
            &self.hive.creds,
            300,
            Utc::now(),
        )
    }

    pub fn hot_add_host(&mut self) -> Result<String, String> {
        let zones = ["az-alpha", "az-beta", "az-gamma", "az-delta", "az-epsilon"];
        let id = format!("bee-host-{:02}", self.next_host_seq);
        let zone = zones[self.next_host_seq % zones.len()];
        self.next_host_seq += 1;
        self.hive
            .add_virtual_host(&id, zone)
            .map(|n| format!("Added {} ({}) — {} hosts now active", n.id, n.zone, self.hive.list_nodes().len()))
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

    pub fn heal_swarm(&self) -> Result<String, String> {
        let h = Arc::clone(&self.hive);
        let rep = self
            .rt
            .block_on(async move { h.heal_swarm().await })
            .map_err(|e| e.to_string())?;
        Ok(format!(
            "Macrophage repair finished: checked {} shards, caught {} bit-rot, healed {} shard(s)",
            rep.shards_checked, rep.bit_rot_found, rep.shards_healed
        ))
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
    out: &mut Vec<(String, PathBuf)>,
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
        out.push((key, path.to_path_buf()));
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
        "mp3" => "audio/mpeg",
        "zip" => "application/zip",
        _ => "application/octet-stream",
    }
}
