use crate::organism::GossipMessage;
use crate::p2p::{IrohP2pNode, P2pRequest, P2pResponse};
use chrono::Utc;
use reqwest::Client;
use s3_fly_core::crypto::{blake3_hex, sign_sigv4_headers, SigV4Credentials};
use s3_fly_core::{NodeInfo, PeerAuthKey, Result, S3FlyError};
use s3_fly_storage::DiskShardStore;
use serde::{Deserialize, Serialize};
use std::sync::Arc;
use std::time::{Duration, Instant};

/// Header name carrying timestamped BLAKE3 keyed-MAC mutual peer authentication.
pub const PEER_AUTH_HEADER: &str = "x-hive-auth";

fn default_witness_region() -> String {
    "us-east-1".to_string()
}

fn default_witness_zone() -> String {
    "cloud-witness".to_string()
}

/// Configuration for a "Dumb Encrypted Cloud Witness" — any standard S3-compatible bucket
/// (AWS S3, Backblaze B2, Cloudflare R2, Hetzner Object Storage, MinIO, or another S3-Hive node)
/// that holds opaque encrypted Reed-Solomon parity shards for 24/7 quorum & offsite disaster recovery
/// while never seeing full files, filenames, or encryption keys.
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
    pub fn host_header(&self) -> String {
        self.endpoint
            .trim()
            .trim_start_matches("https://")
            .trim_start_matches("http://")
            .trim_end_matches('/')
            .split('/')
            .next()
            .unwrap_or("localhost")
            .to_string()
    }

    pub fn shard_uri(&self, hash: &str) -> String {
        let pfx = self.prefix.trim().trim_matches('/');
        let sub = &hash[..2.min(hash.len())];
        if pfx.is_empty() {
            format!("/{}/shards/{sub}/{hash}.shard", self.bucket.trim())
        } else {
            format!("/{}/{pfx}/shards/{sub}/{hash}.shard", self.bucket.trim())
        }
    }

    pub fn bucket_uri(&self) -> String {
        format!("/{}", self.bucket.trim())
    }

    pub fn creds(&self) -> SigV4Credentials {
        SigV4Credentials {
            access_key: self.access_key.clone(),
            secret_key: self.secret_key.clone(),
            region: self.region.clone(),
        }
    }
}

/// Redacted view of an attached S3 Cloud Witness safe to return over `/_fly/witnesses`.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct S3WitnessView {
    pub node_id: String,
    pub endpoint: String,
    pub bucket: String,
    pub prefix: String,
    pub region: String,
    pub zone: String,
    pub access_key_preview: String,
}

impl From<&S3WitnessConfig> for S3WitnessView {
    fn from(c: &S3WitnessConfig) -> Self {
        let preview = if c.access_key.len() > 6 {
            format!("{}…", &c.access_key[..6])
        } else {
            "***".to_string()
        };
        Self {
            node_id: c.node_id.clone(),
            endpoint: c.endpoint.clone(),
            bucket: c.bucket.clone(),
            prefix: c.prefix.clone(),
            region: c.region.clone(),
            zone: c.zone.clone(),
            access_key_preview: preview,
        }
    }
}

/// Backing transport for a host in the S3-Hive mesh:
/// - `Local`: isolated on-disk `DiskShardStore`
/// - `IrohQuic`: encrypted NAT-traversing `iroh` QUIC with binary `postcard` framing (zero JSON bloat!)
/// - `Remote`: authenticated HTTP peer transport (LAN / Docker bridge) signed with `X-Hive-Auth` MAC
/// - `S3Witness`: standard AWS SigV4 S3 bucket holding opaque encrypted parity shards (B2/R2/S3/MinIO)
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
    S3Witness {
        config: S3WitnessConfig,
        client: Client,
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

    /// True if this peer participates in SWIM gossip (false for local stores and dumb S3 Witness buckets).
    pub fn is_gossip_peer(&self) -> bool {
        matches!(
            self.backend,
            PeerBackend::Remote { .. } | PeerBackend::IrohQuic { .. }
        )
    }

    pub fn is_s3_witness(&self) -> bool {
        matches!(self.backend, PeerBackend::S3Witness { .. })
    }

    async fn s3_witness_put(config: &S3WitnessConfig, client: &Client, hash: &str, data: &[u8]) -> Result<()> {
        let uri = config.shard_uri(hash);
        let url = format!("{}{uri}", config.endpoint.trim_end_matches('/'));
        let host = config.host_header();
        let creds = config.creds();

        let signed = sign_sigv4_headers("PUT", &uri, "", &host, data, &creds, Utc::now());
        let mut req = client
            .put(&url)
            .timeout(Duration::from_secs(30))
            .header("content-type", "application/octet-stream");
        for (k, v) in &signed {
            if k != "host" {
                req = req.header(k.as_str(), v.as_str());
            }
        }
        let resp = req
            .body(data.to_vec())
            .send()
            .await
            .map_err(|e| S3FlyError::Internal(format!("S3 witness PUT failed ({url}): {e}")))?;

        // Auto-create bucket on self-hosted S3/MinIO/S3-Hive if it doesn't exist yet (404)
        if resp.status().as_u16() == 404 {
            let b_uri = config.bucket_uri();
            let b_url = format!("{}{b_uri}", config.endpoint.trim_end_matches('/'));
            let b_signed = sign_sigv4_headers("PUT", &b_uri, "", &host, b"", &creds, Utc::now());
            let mut breq = client.put(&b_url).timeout(Duration::from_secs(10));
            for (k, v) in &b_signed {
                if k != "host" {
                    breq = breq.header(k.as_str(), v.as_str());
                }
            }
            let _ = breq.send().await;

            // Retry shard PUT once
            let signed2 = sign_sigv4_headers("PUT", &uri, "", &host, data, &creds, Utc::now());
            let mut req2 = client
                .put(&url)
                .timeout(Duration::from_secs(30))
                .header("content-type", "application/octet-stream");
            for (k, v) in &signed2 {
                if k != "host" {
                    req2 = req2.header(k.as_str(), v.as_str());
                }
            }
            let resp2 = req2
                .body(data.to_vec())
                .send()
                .await
                .map_err(|e| S3FlyError::Internal(format!("S3 witness PUT retry failed: {e}")))?;
            if !resp2.status().is_success() {
                return Err(S3FlyError::Internal(format!(
                    "S3 witness {} rejected shard: HTTP {}",
                    config.node_id,
                    resp2.status()
                )));
            }
            return Ok(());
        }

        if !resp.status().is_success() {
            return Err(S3FlyError::Internal(format!(
                "S3 witness {} rejected shard {hash}: HTTP {}",
                config.node_id,
                resp.status()
            )));
        }
        Ok(())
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
            PeerBackend::S3Witness { config, client } => {
                Self::s3_witness_put(config, client, hash, data).await?;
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
            PeerBackend::S3Witness { config, client } => {
                Self::s3_witness_put(config, client, hash, data).await?;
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
            PeerBackend::S3Witness { config, client } => {
                let uri = config.shard_uri(hash);
                let url = format!("{}{uri}", config.endpoint.trim_end_matches('/'));
                let host = config.host_header();
                let creds = config.creds();
                let signed = sign_sigv4_headers("GET", &uri, "", &host, b"", &creds, Utc::now());
                let mut req = client.get(&url).timeout(Duration::from_secs(8));
                for (k, v) in &signed {
                    if k != "host" {
                        req = req.header(k.as_str(), v.as_str());
                    }
                }
                let resp = req.send().await.map_err(|e| {
                    S3FlyError::Internal(format!("S3 witness GET failed ({url}): {e}"))
                })?;
                if resp.status().as_u16() == 404 {
                    None
                } else if resp.status().is_success() {
                    let bytes = resp.bytes().await.map_err(|e| {
                        S3FlyError::Internal(format!("S3 witness body read failed: {e}"))
                    })?;
                    Some(bytes.to_vec())
                } else {
                    return Err(S3FlyError::Internal(format!(
                        "S3 witness {} returned HTTP {}",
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
            PeerBackend::S3Witness { config, client } => {
                let b_uri = config.bucket_uri();
                let b_url = format!("{}{b_uri}", config.endpoint.trim_end_matches('/'));
                let host = config.host_header();
                let creds = config.creds();
                let signed = sign_sigv4_headers("HEAD", &b_uri, "", &host, b"", &creds, Utc::now());
                let mut req = client.head(&b_url).timeout(Duration::from_secs(4));
                for (k, v) in &signed {
                    if k != "host" {
                        req = req.header(k.as_str(), v.as_str());
                    }
                }
                let resp = req
                    .send()
                    .await
                    .map_err(|e| S3FlyError::Internal(format!("S3 witness ping failed: {e}")))?;
                let code = resp.status().as_u16();
                if code == 200 || code == 204 || code == 404 {
                    Ok(started.elapsed().as_secs_f64() * 1000.0)
                } else {
                    Err(S3FlyError::Internal(format!("S3 witness ping HTTP {code}")))
                }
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
            PeerBackend::Local(_) | PeerBackend::S3Witness { .. } => {
                Err(S3FlyError::InvalidArgument("peer does not run SWIM gossip".into()))
            }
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
