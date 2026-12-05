use reqwest::Client;
use s3_fly_core::{NodeInfo, Result, S3FlyError};
use s3_fly_storage::DiskShardStore;
use std::time::{Duration, Instant};

/// Backing transport for a host in the S3-Fly hive:
/// either an isolated on-disk store (local node or virtual host) or a remote peer over HTTP.
#[derive(Clone)]
pub enum PeerBackend {
    Local(DiskShardStore),
    Remote { base_url: String, client: Client },
}

/// Complete peer handle combining live swarm metadata and storage/network transport.
#[derive(Clone)]
pub struct PeerHandle {
    pub info: NodeInfo,
    pub backend: PeerBackend,
}

impl PeerHandle {
    pub async fn put_shard(&self, hash: &str, data: &[u8]) -> Result<f64> {
        let started = Instant::now();
        match &self.backend {
            PeerBackend::Local(store) => {
                let store = store.clone();
                let hash = hash.to_string();
                let data = data.to_vec();
                tokio::task::spawn_blocking(move || store.put_shard(&hash, &data))
                    .await
                    .map_err(|e| S3FlyError::Internal(format!("blocking shard put failed: {e}")))??;
            }
            PeerBackend::Remote { base_url, client } => {
                let url = format!("{}/_peer/shard/{hash}", base_url.trim_end_matches('/'));
                let resp = client
                    .put(&url)
                    .timeout(Duration::from_secs(30))
                    .body(data.to_vec())
                    .send()
                    .await
                    .map_err(|e| S3FlyError::Internal(format!("peer put failed ({url}): {e}")))?;
                if !resp.status().is_success() {
                    return Err(S3FlyError::Internal(format!(
                        "peer {} rejected shard {hash}: HTTP {}",
                        self.info.id,
                        resp.status()
                    )));
                }
            }
        }
        Ok(started.elapsed().as_secs_f64() * 1000.0)
    }

    pub async fn overwrite_healed_shard(&self, hash: &str, data: &[u8]) -> Result<f64> {
        let started = Instant::now();
        match &self.backend {
            PeerBackend::Local(store) => {
                let store = store.clone();
                let hash = hash.to_string();
                let data = data.to_vec();
                tokio::task::spawn_blocking(move || store.overwrite_healed_shard(&hash, &data))
                    .await
                    .map_err(|e| S3FlyError::Internal(format!("blocking shard heal failed: {e}")))??;
            }
            PeerBackend::Remote { base_url, client } => {
                let url = format!("{}/_peer/shard/{hash}?heal=1", base_url.trim_end_matches('/'));
                let resp = client
                    .put(&url)
                    .timeout(Duration::from_secs(30))
                    .body(data.to_vec())
                    .send()
                    .await
                    .map_err(|e| S3FlyError::Internal(format!("peer heal put failed: {e}")))?;
                if !resp.status().is_success() {
                    return Err(S3FlyError::Internal(format!(
                        "peer {} heal failed: HTTP {}",
                        self.info.id,
                        resp.status()
                    )));
                }
            }
        }
        Ok(started.elapsed().as_secs_f64() * 1000.0)
    }

    /// Fetch raw shard bytes from this peer without hiding bit-rot (caller verifies BLAKE3
    /// so the Immune System can catch and quarantine corrupt/Byzantine peers).
    pub async fn get_shard_raw(&self, hash: &str) -> Result<(Option<Vec<u8>>, f64)> {
        let started = Instant::now();
        let data = match &self.backend {
            PeerBackend::Local(store) => {
                let store = store.clone();
                let hash = hash.to_string();
                tokio::task::spawn_blocking(move || store.get_shard_raw(&hash))
                    .await
                    .map_err(|e| S3FlyError::Internal(format!("blocking shard get failed: {e}")))??
            }
            PeerBackend::Remote { base_url, client } => {
                let url = format!("{}/_peer/shard/{hash}", base_url.trim_end_matches('/'));
                let resp = client
                    .get(&url)
                    .timeout(Duration::from_secs(3))
                    .send()
                    .await
                    .map_err(|e| S3FlyError::Internal(format!("peer get failed ({url}): {e}")))?;
                if resp.status().as_u16() == 404 {
                    None
                } else if resp.status().is_success() {
                    let bytes = resp
                        .bytes()
                        .await
                        .map_err(|e| S3FlyError::Internal(format!("peer read body failed: {e}")))?;
                    Some(bytes.to_vec())
                } else {
                    return Err(S3FlyError::Internal(format!(
                        "peer {} returned HTTP {}",
                        self.info.id,
                        resp.status()
                    )));
                }
            }
        };
        Ok((data, started.elapsed().as_secs_f64() * 1000.0))
    }

    pub async fn ping_rtt_ms(&self) -> Result<f64> {
        let started = Instant::now();
        match &self.backend {
            PeerBackend::Local(_) => Ok(0.3 + rand::random::<f64>() * 0.4),
            PeerBackend::Remote { base_url, client } => {
                let url = format!("{}/_peer/ping", base_url.trim_end_matches('/'));
                let resp = client
                    .get(&url)
                    .timeout(Duration::from_secs(2))
                    .send()
                    .await
                    .map_err(|e| S3FlyError::Internal(format!("ping failed: {e}")))?;
                if !resp.status().is_success() {
                    return Err(S3FlyError::Internal(format!("ping HTTP {}", resp.status())));
                }
                Ok(started.elapsed().as_secs_f64() * 1000.0)
            }
        }
    }

    pub fn inject_bit_rot(&self, hash: &str) -> Result<bool> {
        match &self.backend {
            PeerBackend::Local(store) => store.inject_bit_rot(hash),
            PeerBackend::Remote { .. } => Ok(false),
        }
    }

    pub fn local_stats(&self) -> Option<(usize, u64)> {
        match &self.backend {
            PeerBackend::Local(store) => store.stats().ok().map(|s| (s.shard_count, s.total_bytes)),
            PeerBackend::Remote { .. } => None,
        }
    }
}
