use crate::groups::{TorrentHandshakeReq, TorrentHandshakeResp, TorrentSyncMsg};
use crate::organism::HiveOrganism;
use iroh::endpoint::presets;
use iroh::{Endpoint, EndpointId, SecretKey};
use s3_fly_core::crypto::blake3_hex;
use s3_fly_core::{Result, S3FlyError};
use serde::{Deserialize, Serialize};
use std::net::UdpSocket;
use std::path::Path;
use std::str::FromStr;
use std::sync::Arc;
use std::time::Duration;
use tokio::task::JoinHandle;

/// QUIC ALPN identifier for S3-Fly NAT-traversing internet P2P swarm RPCs.
pub const S3_FLY_P2P_ALPN: &[u8] = b"s3-fly/p2p/1";

/// Maximum framed RPC payload (64 MiB — supports large RS erasure-coded shards cleanly).
const MAX_FRAME_BYTES: usize = 64 * 1024 * 1024;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum P2pRequest {
    Handshake(TorrentHandshakeReq),
    Sync(TorrentSyncMsg),
    GetPiece {
        hash: String,
    },
    PutPiece {
        group_id: String,
        device_id: String,
        join_proof: String,
        hash: String,
        bytes: Vec<u8>,
    },
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub enum P2pResponse {
    Handshake(TorrentHandshakeResp),
    Sync(TorrentSyncMsg),
    Piece {
        hash: String,
        bytes: Option<Vec<u8>>,
    },
    Ack {
        ok: bool,
    },
    Error {
        message: String,
    },
}

/// Persistent NAT-traversing internet P2P transport powered by `iroh 1.6` (QUIC + N0 DERP relays +
/// Pkarr/DNS global endpoint discovery + UDP hole-punching).
pub struct IrohP2pNode {
    endpoint: Endpoint,
    node_id_str: String,
}

impl IrohP2pNode {
    /// Load or generate a persistent Ed25519 key in `<data_dir>/iroh.key` and bind an `iroh`
    /// QUIC endpoint with global N0 relays & NAT hole-punching enabled.
    pub async fn bind(data_dir: &Path) -> Result<Arc<Self>> {
        let key_path = data_dir.join("iroh.key");
        let secret_key = load_or_create_secret_key(&key_path)?;

        let builder = Endpoint::builder(presets::N0)
            .secret_key(secret_key)
            .alpns(vec![S3_FLY_P2P_ALPN.to_vec()]);

        let endpoint = builder
            .bind()
            .await
            .map_err(|e| S3FlyError::Internal(format!("iroh P2P bind failed: {e}")))?;

        let node_id_str = endpoint.id().to_string();
        tracing::info!("iroh NAT-traversing P2P online: EndpointId={node_id_str}");

        Ok(Arc::new(Self {
            endpoint,
            node_id_str,
        }))
    }

    /// Persistent globally dialable `iroh` EndpointId (Ed25519 public key hex).
    pub fn node_id(&self) -> &str {
        &self.node_id_str
    }

    pub fn endpoint(&self) -> &Endpoint {
        &self.endpoint
    }

    /// Dial a remote Mac anywhere on the internet by its `iroh` EndpointId (automatically uses
    /// N0 DNS/Pkarr discovery, DERP relay, and UDP NAT hole-punching!) and execute a framed RPC.
    pub async fn request(&self, remote_id_str: &str, req: &P2pRequest) -> Result<P2pResponse> {
        let remote_id = EndpointId::from_str(remote_id_str.trim())
            .map_err(|e| S3FlyError::InvalidArgument(format!("invalid iroh peer id: {e}")))?;

        let conn = tokio::time::timeout(
            Duration::from_secs(12),
            self.endpoint.connect(remote_id, S3_FLY_P2P_ALPN),
        )
        .await
        .map_err(|_| S3FlyError::QuorumUnavailable(format!("iroh connect timeout to {remote_id_str}")))?
        .map_err(|e| S3FlyError::QuorumUnavailable(format!("iroh connect failed: {e}")))?;

        let (mut send, mut recv) = conn
            .open_bi()
            .await
            .map_err(|e| S3FlyError::Internal(format!("iroh open_bi failed: {e}")))?;

        let payload =
            serde_json::to_vec(req).map_err(|e| S3FlyError::Serialization(e.to_string()))?;
        let len_bytes = (payload.len() as u32).to_be_bytes();
        send.write_all(&len_bytes)
            .await
            .map_err(|e| S3FlyError::Internal(format!("iroh write len failed: {e}")))?;
        send.write_all(&payload)
            .await
            .map_err(|e| S3FlyError::Internal(format!("iroh write payload failed: {e}")))?;
        let _ = send.finish();

        let mut resp_len_buf = [0u8; 4];
        recv.read_exact(&mut resp_len_buf)
            .await
            .map_err(|e| S3FlyError::Internal(format!("iroh read resp len failed: {e}")))?;
        let resp_len = u32::from_be_bytes(resp_len_buf) as usize;
        if resp_len > MAX_FRAME_BYTES {
            return Err(S3FlyError::InvalidArgument("iroh frame exceeds limit".into()));
        }
        let mut resp_buf = vec![0u8; resp_len];
        recv.read_exact(&mut resp_buf)
            .await
            .map_err(|e| S3FlyError::Internal(format!("iroh read resp body failed: {e}")))?;

        let resp: P2pResponse = serde_json::from_slice(&resp_buf)
            .map_err(|e| S3FlyError::Serialization(e.to_string()))?;
        Ok(resp)
    }

    /// Spawn the background QUIC accept loop handling incoming internet P2P group joins,
    /// BitTorrent MetadataTorrent syncs, and RS erasure-coded piece transfers.
    pub fn spawn_accept_loop(self: Arc<Self>, hive: Arc<HiveOrganism>) -> JoinHandle<()> {
        tokio::spawn(async move {
            while let Some(incoming) = self.endpoint.accept().await {
                let hive_c = Arc::clone(&hive);
                tokio::spawn(async move {
                    let Ok(conn) = incoming.await else {
                        return;
                    };
                    loop {
                        let Ok((mut send, mut recv)) = conn.accept_bi().await else {
                            break;
                        };
                        let hive_inner = Arc::clone(&hive_c);
                        tokio::spawn(async move {
                            let mut len_buf = [0u8; 4];
                            if recv.read_exact(&mut len_buf).await.is_err() {
                                return;
                            }
                            let len = u32::from_be_bytes(len_buf) as usize;
                            if len > MAX_FRAME_BYTES {
                                return;
                            }
                            let mut body = vec![0u8; len];
                            if recv.read_exact(&mut body).await.is_err() {
                                return;
                            }
                            let resp = match serde_json::from_slice::<P2pRequest>(&body) {
                                Ok(req) => handle_p2p_request(&hive_inner, req).await,
                                Err(e) => P2pResponse::Error {
                                    message: format!("invalid p2p payload: {e}"),
                                },
                            };
                            if let Ok(encoded) = serde_json::to_vec(&resp) {
                                let out_len = (encoded.len() as u32).to_be_bytes();
                                let _ = send.write_all(&out_len).await;
                                let _ = send.write_all(&encoded).await;
                                let _ = send.finish();
                            }
                        });
                    }
                });
            }
        })
    }
}

async fn handle_p2p_request(hive: &HiveOrganism, req: P2pRequest) -> P2pResponse {
    match req {
        P2pRequest::Handshake(hreq) => match hive.handle_torrent_handshake(hreq) {
            Ok(resp) => P2pResponse::Handshake(resp),
            Err(e) => P2pResponse::Error {
                message: e.to_string(),
            },
        },
        P2pRequest::Sync(smsg) => match hive.handle_torrent_sync(smsg) {
            Ok(reply) => P2pResponse::Sync(reply),
            Err(e) => P2pResponse::Error {
                message: e.to_string(),
            },
        },
        P2pRequest::GetPiece { hash } => match hive.get_piece_from_cluster(&hash).await {
            Ok(bytes) => P2pResponse::Piece { hash, bytes },
            Err(e) => P2pResponse::Error {
                message: e.to_string(),
            },
        },
        P2pRequest::PutPiece {
            group_id,
            device_id,
            join_proof,
            hash,
            bytes,
        } => {
            // Verify group authorization & cryptographic BLAKE3 integrity before writing to disk
            let Ok(group) = hive.groups.get(&group_id) else {
                return P2pResponse::Error {
                    message: format!("unknown group {group_id}"),
                };
            };
            if !group.verify_join_proof(&device_id, &join_proof) {
                return P2pResponse::Error {
                    message: "unauthorized piece push".into(),
                };
            }
            if blake3_hex(&bytes) != hash {
                return P2pResponse::Error {
                    message: "BLAKE3 shard integrity mismatch".into(),
                };
            }
            match hive.store_incoming_group_piece(&group_id, &hash, &bytes) {
                Ok(()) => P2pResponse::Ack { ok: true },
                Err(e) => P2pResponse::Error {
                    message: e.to_string(),
                },
            }
        }
    }
}

fn load_or_create_secret_key(path: &Path) -> Result<SecretKey> {
    if path.exists() {
        if let Ok(raw) = std::fs::read_to_string(path) {
            if let Ok(bytes) = hex::decode(raw.trim()) {
                if bytes.len() == 32 {
                    let arr: [u8; 32] = bytes.try_into().unwrap();
                    return Ok(SecretKey::from_bytes(&arr));
                }
            }
        }
    }
    let key = SecretKey::generate();
    if let Some(parent) = path.parent() {
        let _ = std::fs::create_dir_all(parent);
    }
    let _ = std::fs::write(path, hex::encode(key.to_bytes()));
    Ok(key)
}

/// Detect this Mac's primary LAN IPv4 address (for Wi-Fi / iPhone Web UI & local tracker URLs)
/// without sending any network packets.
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
}
