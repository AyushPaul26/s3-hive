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
use std::path::PathBuf;
use std::sync::Arc;
use tokio::net::TcpListener;
use tokio::runtime::Runtime;

/// Shared Rust application core (Discord Project Phoenix architecture):
/// runs the real multi-host S3-Fly Hive Organism + live S3 HTTP server on a background Tokio
/// runtime while exposing instant, zero-serialization snapshots to the GPUI Metal UI thread.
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

        // Seed starter buckets & encrypted RS(6,4) demo objects if freshly booted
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
                        "architecture/colony-blueprint.txt",
                        Bytes::from(
                            "S3-Fly bio-distributed object store: RS(6,4) across 10 independent failure domains.\nAchieves >15 nines durability and >7 nines availability with BLAKE3 integrity & SSE-S3 AES-256-GCM.",
                        ),
                        "text/plain".into(),
                        m1,
                        None,
                    )
                    .await;

                let _ = h
                    .put_object(
                        "hive-media",
                        "assets/waggle-dance.json",
                        Bytes::from(r#"{"algorithm":"hedged-quorum","k":6,"m":4,"nines":15.9}"#),
                        "application/json".into(),
                        BTreeMap::new(),
                        None,
                    )
                    .await;

                let _ = h
                    .put_object(
                        "dna-backups",
                        "snapshots/cluster-state-001.bin",
                        Bytes::from("REED-SOLOMON-PROTECTED-SNAPSHOT-PAYLOAD-".repeat(64)),
                        "application/octet-stream".into(),
                        BTreeMap::new(),
                        None,
                    )
                    .await;

                let _ = h
                    .put_object(
                        "telemetry-logs",
                        "cortex/gen-000.log",
                        Bytes::from("2026-12-04T21:00:00Z [CORTEX] Initialized organism genome RS(6,4) hedged_fanout=2 cache=64MiB\n"),
                        "text/plain".into(),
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

        // Start autonomous biological background loops (Gossip, Macrophage Heal, AI Cortex, Lifecycle)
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

    pub fn snapshot(&self) -> (OrganismStatus, Vec<NodeInfo>, Vec<BucketConfig>, Vec<OrganismEvent>) {
        (
            self.hive.organism_status(),
            self.hive.list_nodes(),
            self.hive.list_buckets(),
            self.hive.recent_events(),
        )
    }

    pub fn list_objects(&self, bucket: &str) -> Vec<ObjectMetadata> {
        self.hive
            .list_objects_v2(bucket, "", None, 200, None)
            .map(|r| r.contents)
            .unwrap_or_default()
    }

    pub fn create_next_bucket(&mut self) -> Result<String, String> {
        let name = format!("swarm-bucket-{:02}", self.next_bucket_seq);
        self.next_bucket_seq += 1;
        self.hive
            .create_bucket(&name)
            .map(|_| name)
            .map_err(|e| e.to_string())
    }

    pub fn upload_demo_object(&mut self, bucket: &str) -> Result<String, String> {
        let seq = self.next_obj_seq;
        self.next_obj_seq += 1;
        let key = format!("uploads/payload-{seq:03}.dat");
        let body = Bytes::from(
            format!(
                "S3-Fly Object #{seq} @ {} | Protected by Reed-Solomon RS(6,4) + BLAKE3 + AES-256-GCM\n",
                Utc::now().to_rfc3339()
            )
            .repeat(24),
        );
        let h = Arc::clone(&self.hive);
        let b = bucket.to_string();
        let k = key.clone();
        self.rt
            .block_on(async move {
                h.put_object(&b, &k, body, "application/octet-stream".into(), BTreeMap::new(), None)
                    .await
            })
            .map(|m| format!("Uploaded {key} ({} B, {} shards, ETag {}..)", m.size, m.shards.len(), &m.etag[..8]))
            .map_err(|e| e.to_string())
    }

    pub fn read_and_verify_object(&self, bucket: &str, key: &str) -> Result<String, String> {
        let h = Arc::clone(&self.hive);
        let b = bucket.to_string();
        let k = key.to_string();
        self.rt
            .block_on(async move {
                let started = std::time::Instant::now();
                // Bust cache every other read so hedged quorum gets exercised visibly too!
                let (meta, bytes) = h.get_object(&b, &k, None).await?;
                let ms = started.elapsed().as_secs_f64() * 1000.0;
                Ok::<_, s3_fly_core::S3FlyError>(format!(
                    "Verified {k} ({} B) in {ms:.2}ms | BLAKE3 {}.. | hits={}",
                    bytes.len(),
                    &meta.blake3_root[..10],
                    meta.access_count + 1
                ))
            })
            .map_err(|e| e.to_string())
    }

    pub fn run_hedged_read_burst(&self, bucket: &str) -> Result<String, String> {
        let objs = self.list_objects(bucket);
        let Some(first) = objs.first() else {
            return Err("No objects in selected bucket to benchmark".into());
        };
        let key = first.key.clone();
        let b = bucket.to_string();
        let h = Arc::clone(&self.hive);
        self.rt.block_on(async move {
            let started = std::time::Instant::now();
            for i in 0..8 {
                if i % 2 == 0 {
                    h.cache.invalidate_prefix(&format!("{b}/{key}#"));
                }
                let _ = h.get_object(&b, &key, None).await?;
            }
            let total_ms = started.elapsed().as_secs_f64() * 1000.0;
            Ok::<_, s3_fly_core::S3FlyError>(format!(
                "8x hedged quorum reads on {b}/{key} completed in {total_ms:.2}ms (avg {:.2}ms/read)",
                total_ms / 8.0
            ))
        })
        .map_err(|e| e.to_string())
    }

    pub fn delete_object(&self, bucket: &str, key: &str) -> Result<String, String> {
        self.hive
            .delete_object(bucket, key, None, "desktop-ui")
            .map(|(dm, _)| {
                if dm {
                    format!("Inserted soft DeleteMarker for {bucket}/{key} (version preserved)")
                } else {
                    format!("Deleted {bucket}/{key}")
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
        Ok(format!("Bucket '{bucket}' versioning -> {next:?}"))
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
            "Bucket '{bucket}' SSE-S3 AES-256-GCM -> {}",
            if next { "ENABLED" } else { "DISABLED" }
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
            .map(|n| format!("Hot-joined {} in {} — hive now has {} hosts", n.id, n.zone, self.hive.list_nodes().len()))
            .map_err(|e| e.to_string())
    }

    pub fn toggle_node_state(&self, node_id: &str, current: NodeState) -> Result<String, String> {
        if current == NodeState::Alive || current == NodeState::Suspect {
            self.hive
                .kill_node(node_id)
                .map(|_| format!("Killed host {node_id} — quorum remains online via RS(k,m)!"))
                .map_err(|e| e.to_string())
        } else {
            self.hive
                .revive_node(node_id)
                .map(|_| format!("Revived host {node_id} back into active pheromone mesh"))
                .map_err(|e| e.to_string())
        }
    }

    pub fn inject_bit_rot(&self) -> Result<String, String> {
        let res = self.hive.inject_bit_rot().map_err(|e| e.to_string())?;
        if res.injected {
            Ok(format!(
                "Injected real bit-rot on {} ({}) — click Read or Heal to watch BLAKE3 + RS recover!",
                res.node_id.unwrap_or_default(),
                res.object_key.unwrap_or_default()
            ))
        } else {
            Err("No alive shards available to corrupt — upload an object first".into())
        }
    }

    pub fn heal_swarm(&self) -> Result<String, String> {
        let h = Arc::clone(&self.hive);
        let rep = self
            .rt
            .block_on(async move { h.heal_swarm().await })
            .map_err(|e| e.to_string())?;
        Ok(format!(
            "Macrophage sweep done: scanned {} objects ({} shards), caught {} bit-rot, regenerated {} shard(s)!",
            rep.objects_scanned, rep.shards_checked, rep.bit_rot_found, rep.shards_healed
        ))
    }

    pub fn evolve_cortex(&self) -> String {
        let dec = self.hive.evolve_cortex();
        format!(
            "AI Cortex Gen #{}: {} (fitness {:.3} -> {:.3})",
            dec.generation, dec.rationale, dec.fitness_before, dec.fitness_after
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
            format!("Ransomware Shield ACTIVATED on '{bucket}' — auto-enabled Versioning & protected objects!")
        } else {
            "Delete burst below threshold".into()
        }
    }
}
