use crate::organism::GossipMessage;
use crate::p2p::{IrohP2pNode, P2pRequest, P2pResponse};
use chrono::Utc;
use reqwest::Client;
use s3_fly_core::crypto::blake3_hex;
use s3_fly_core::{NodeInfo, PeerAuthKey, Result, S3FlyError};
use s3_fly_storage::DiskShardStore;
use std::sync::Arc;
use std::time::{Duration, Instant};

/// Header name carrying timestamped BLAKE3 keyed-MAC mutual peer authentication.
pub const PEER_AUTH_HEADER: &str = "x-hive-auth";

/// Backing transport for a host in the S3-Hive mesh:
/// - `Local`: isolated on-disk `DiskShardStore`
/// - `IrohQuic`: encrypted NAT-traversing `iroh` QUIC with binary `postcard` framing (zero JSON bloat!)
/// - `Remote`: authenticated HTTP peer transport (LAN / Docker bridge) signed with `X-Hive-Auth` MAC
#[derive(Clone)]
pub enum PeerBackend {
    Local(DiskShardStore),
    IrohQuic {
        endpoint_id: String,
        node: Arc<IrohP2pNode>,
        auth_key: PeerAuthKey,
    },
    Remote {
        base_url: String,
        client: Client,
        auth_key: PeerAuthKey,
    },
}

/// Complete peer handle combining live swarm metadata and storage/network transport.
#[derive(Clone)]
pub struct PeerHandle {
    pub info: NodeInfo,
    pub backend: PeerBackend,
}

impl PeerHandle {
    pub fn is_remote(&self) -> bool {
        !matches!(self.backend, PeerBackend::Local(_))
    }

    pub async fn put_shard(&self, hash: &str, data: &[u8]) -> Result<f64> {
        let started = Instant::now();
        let now = Utc::now().timestamp();
        let path = format!("/_peer/shard/{hash}");
        match &self.backend {
            PeerBackend::Local(store) => {
                let store = store.clone();
                let hash = hash.to_string();
                let data = data.to_vec();
                tokio::task::spawn_blocking(move || store.put_shard(&hash, &data))
                    .await
                    .map_err(|e| S3FlyError::Internal(format!("blocking shard put failed: {e}")))??;
            }
            PeerBackend::IrohQuic {
                endpoint_id,
                node,
                auth_key,
            } => {
                let auth_tag = auth_key.sign("PUT", &path, now, &blake3_hex(data));
                let resp = node
                    .request(
                        endpoint_id,
                        &P2pRequest::PutShard {
                            hash: hash.to_string(),
                            heal: false,
                            auth_tag,
                            bytes: data.to_vec(),
                        },
                    )
                    .await?;
                match resp {
                    P2pResponse::Ack { ok: true } => {}
                    P2pResponse::Error { message } => {
                        return Err(S3FlyError::Internal(format!(
                            "iroh peer {} rejected shard: {message}",
                            self.info.id
                        )));
                    }
                    _ => {
                        return Err(S3FlyError::Internal("unexpected iroh PutShard reply".into()));
                    }
                }
            }
            PeerBackend::Remote {
                base_url,
                client,
                auth_key,
            } => {
                let url = format!("{}{path}", base_url.trim_end_matches('/'));
                let auth_tag = auth_key.sign("PUT", &path, now, &blake3_hex(data));
                let resp = client
                    .put(&url)
                    .header(PEER_AUTH_HEADER, auth_tag)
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
        let now = Utc::now().timestamp();
        let path = format!("/_peer/shard/{hash}");
        match &self.backend {
            PeerBackend::Local(store) => {
                let store = store.clone();
                let hash = hash.to_string();
                let data = data.to_vec();
                tokio::task::spawn_blocking(move || store.overwrite_healed_shard(&hash, &data))
                    .await
                    .map_err(|e| S3FlyError::Internal(format!("blocking shard heal failed: {e}")))??;
            }
            PeerBackend::IrohQuic {
                endpoint_id,
                node,
                auth_key,
            } => {
                let auth_tag = auth_key.sign("PUT", &path, now, &blake3_hex(data));
                let resp = node
                    .request(
                        endpoint_id,
                        &P2pRequest::PutShard {
                            hash: hash.to_string(),
                            heal: true,
                            auth_tag,
                            bytes: data.to_vec(),
                        },
                    )
                    .await?;
                match resp {
                    P2pResponse::Ack { ok: true } => {}
                    P2pResponse::Error { message } => {
                        return Err(S3FlyError::Internal(format!(
                            "iroh peer {} heal failed: {message}",
                            self.info.id
                        )));
                    }
                    _ => return Err(S3FlyError::Internal("unexpected iroh heal reply".into())),
                }
            }
            PeerBackend::Remote {
                base_url,
                client,
                auth_key,
            } => {
                let url = format!("{}{path}?heal=1", base_url.trim_end_matches('/'));
                let auth_tag = auth_key.sign("PUT", &path, now, &blake3_hex(data));
                let resp = client
                    .put(&url)
                    .header(PEER_AUTH_HEADER, auth_tag)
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
        let now = Utc::now().timestamp();
        let path = format!("/_peer/shard/{hash}");
        let empty_hash = blake3_hex(b"");
        let data = match &self.backend {
            PeerBackend::Local(store) => {
                let store = store.clone();
                let hash = hash.to_string();
                tokio::task::spawn_blocking(move || store.get_shard_raw(&hash))
                    .await
                    .map_err(|e| S3FlyError::Internal(format!("blocking shard get failed: {e}")))??
            }
            PeerBackend::IrohQuic {
                endpoint_id,
                node,
                auth_key,
            } => {
                let auth_tag = auth_key.sign("GET", &path, now, &empty_hash);
                match node
                    .request(
                        endpoint_id,
                        &P2pRequest::GetShard {
                            hash: hash.to_string(),
                            auth_tag,
                        },
                    )
                    .await?
                {
                    P2pResponse::Piece { bytes, .. } => bytes,
                    P2pResponse::Error { message } => {
                        return Err(S3FlyError::Internal(format!(
                            "iroh peer {} get failed: {message}",
                            self.info.id
                        )));
                    }
                    _ => None,
                }
            }
            PeerBackend::Remote {
                base_url,
                client,
                auth_key,
            } => {
                let url = format!("{}{path}", base_url.trim_end_matches('/'));
                let auth_tag = auth_key.sign("GET", &path, now, &empty_hash);
                let resp = client
                    .get(&url)
                    .header(PEER_AUTH_HEADER, auth_tag)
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
        let now = Utc::now().timestamp();
        let empty_hash = blake3_hex(b"");
        match &self.backend {
            PeerBackend::Local(_) => Ok(0.3 + rand::random::<f64>() * 0.4),
            PeerBackend::IrohQuic {
                endpoint_id,
                node,
                auth_key,
            } => {
                let auth_tag = auth_key.sign("PING", "/_peer/ping", now, &empty_hash);
                match node
                    .request(endpoint_id, &P2pRequest::Ping { auth_tag })
                    .await?
                {
                    P2pResponse::Pong => Ok(started.elapsed().as_secs_f64() * 1000.0),
                    P2pResponse::Error { message } => Err(S3FlyError::Internal(message)),
                    _ => Err(S3FlyError::Internal("unexpected iroh ping reply".into())),
                }
            }
            PeerBackend::Remote {
                base_url,
                client,
                auth_key,
            } => {
                let url = format!("{}/_peer/ping", base_url.trim_end_matches('/'));
                let auth_tag = auth_key.sign("GET", "/_peer/ping", now, &empty_hash);
                let resp = client
                    .get(&url)
                    .header(PEER_AUTH_HEADER, auth_tag)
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

    /// Execute an authenticated delta SWIM gossip exchange over `IrohQuic` or signed HTTP.
    pub async fn gossip_exchange(&self, msg: &GossipMessage) -> Result<GossipMessage> {
        let now = Utc::now().timestamp();
        let body =
            serde_json::to_vec(msg).map_err(|e| S3FlyError::Serialization(e.to_string()))?;
        let body_hash = blake3_hex(&body);
        match &self.backend {
            PeerBackend::Local(_) => Err(S3FlyError::InvalidArgument("cannot gossip local".into())),
            PeerBackend::IrohQuic {
                endpoint_id,
                node,
                auth_key,
            } => {
                let auth_tag = auth_key.sign("POST", "/_peer/gossip", now, &body_hash);
                match node
                    .request(
                        endpoint_id,
                        &P2pRequest::Gossip {
                            auth_tag,
                            msg_json: body,
                        },
                    )
                    .await?
                {
                    P2pResponse::GossipReply { msg_json } => serde_json::from_slice(&msg_json)
                        .map_err(|e| S3FlyError::Serialization(e.to_string())),
                    P2pResponse::Error { message } => Err(S3FlyError::Internal(message)),
                    _ => Err(S3FlyError::Internal("unexpected iroh gossip reply".into())),
                }
            }
            PeerBackend::Remote {
                base_url,
                client,
                auth_key,
            } => {
                let url = format!("{}/_peer/gossip", base_url.trim_end_matches('/'));
                let auth_tag = auth_key.sign("POST", "/_peer/gossip", now, &body_hash);
                let resp = client
                    .post(&url)
                    .header(PEER_AUTH_HEADER, auth_tag)
                    .header("content-type", "application/json")
                    .timeout(Duration::from_secs(4))
                    .body(body)
                    .send()
                    .await
                    .map_err(|e| S3FlyError::Internal(format!("gossip post failed: {e}")))?;
                if !resp.status().is_success() {
                    return Err(S3FlyError::Internal(format!(
                        "gossip HTTP {}",
                        resp.status()
                    )));
                }
                resp.json::<GossipMessage>()
                    .await
                    .map_err(|e| S3FlyError::Serialization(e.to_string()))
            }
        }
    }

    pub fn inject_bit_rot(&self, hash: &str) -> Result<bool> {
        match &self.backend {
            PeerBackend::Local(store) => store.inject_bit_rot(hash),
            _ => Ok(false),
        }
    }

    pub fn local_stats(&self) -> Option<(usize, u64)> {
        match &self.backend {
            PeerBackend::Local(store) => store.stats().ok().map(|s| (s.shard_count, s.total_bytes)),
            _ => None,
        }
    }
}
