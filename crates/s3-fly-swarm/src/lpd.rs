use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine as _};
use s3_fly_core::{Result, S3FlyError, SwarmGroup};
use serde::{Deserialize, Serialize};
use std::net::{Ipv4Addr, SocketAddrV4};
use subtle::ConstantTimeEq;
use tokio::net::UdpSocket;

/// BitTorrent BEP-14 inspired Local Peer Discovery (LPD) UDP multicast group on LAN/Wi-Fi.
pub const LPD_MULTICAST_ADDR: Ipv4Addr = Ipv4Addr::new(239, 192, 152, 143);
pub const LPD_PORT: u16 = 6772;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct LpdBeacon {
    pub group_id: String,
    pub device_id: String,
    pub http_url: String,
    #[serde(default)]
    pub iroh_node_id: Option<String>,
    pub metadata_info_hash: String,
    pub revision: u64,
    /// Unsigned legacy beacons decode for compatibility and fail verification.
    #[serde(default)]
    pub auth_tag: String,
}

impl LpdBeacon {
    pub fn sign(&mut self, group: &SwarmGroup) -> Result<()> {
        self.auth_tag = self.authentication_hash(group)?.to_hex().to_string();
        Ok(())
    }

    pub fn verify(&self, group: &SwarmGroup) -> bool {
        let mut tag = [0; 32];
        if hex::decode_to_slice(&self.auth_tag, &mut tag).is_err() {
            return false;
        }
        self.authentication_hash(group)
            .is_ok_and(|expected| bool::from(expected.as_bytes().ct_eq(&tag)))
    }

    fn authentication_hash(&self, group: &SwarmGroup) -> Result<blake3::Hash> {
        if self.group_id != group.id
            || self.device_id.is_empty()
            || group.is_device_revoked(&self.device_id)
        {
            return Err(S3FlyError::AccessDenied(
                "LAN beacon has no group authorization".into(),
            ));
        }
        let secret = URL_SAFE_NO_PAD
            .decode(&group.secret_b64)
            .map_err(|e| S3FlyError::Crypto(e.to_string()))?;
        let key: [u8; 32] = secret
            .try_into()
            .map_err(|_| S3FlyError::Crypto("invalid group secret length".into()))?;
        let contents = serde_json::to_vec(&(
            &self.group_id,
            &self.device_id,
            &self.http_url,
            &self.iroh_node_id,
            &self.metadata_info_hash,
            self.revision,
        ))
        .map_err(|e| S3FlyError::Serialization(e.to_string()))?;
        let mut hasher = blake3::Hasher::new_keyed(&key);
        hasher.update(b"s3-hive-lpd-beacon-v1\0");
        hasher.update(&contents);
        Ok(hasher.finalize())
    }
}

/// Broadcast a lightweight LAN peer discovery beacon for a Swarm Group.
/// Silently returns if UDP multicast is blocked by firewall/sandbox.
pub async fn broadcast_beacon(beacon: &LpdBeacon) {
    let Ok(sock) = UdpSocket::bind("0.0.0.0:0").await else {
        return;
    };
    let Ok(payload) = serde_json::to_vec(beacon) else {
        return;
    };
    let dest = SocketAddrV4::new(LPD_MULTICAST_ADDR, LPD_PORT);
    let _ = sock.send_to(&payload, dest).await;
}

/// Bind a reusable UDP multicast socket for receiving LAN group beacons (returns None if restricted).
pub async fn bind_lpd_listener() -> Option<UdpSocket> {
    let sock = UdpSocket::bind(SocketAddrV4::new(Ipv4Addr::UNSPECIFIED, LPD_PORT))
        .await
        .ok()?;
    let _ = sock.join_multicast_v4(LPD_MULTICAST_ADDR, Ipv4Addr::UNSPECIFIED);
    Some(sock)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn discovery_requires_the_current_group_key_and_authenticates_the_route() {
        let mut group = SwarmGroup::create("Android Hive", "host", "", "android-hive");
        let mut beacon = LpdBeacon {
            group_id: group.id.clone(),
            device_id: "phone".into(),
            http_url: "http://localhost:9000".into(),
            iroh_node_id: Some("endpoint".into()),
            metadata_info_hash: "metadata".into(),
            revision: 7,
            auth_tag: String::new(),
        };
        assert!(!beacon.verify(&group));
        beacon.sign(&group).unwrap();
        let encoded = serde_json::to_vec(&beacon).unwrap();
        let received: LpdBeacon = serde_json::from_slice(&encoded).unwrap();
        assert!(received.verify(&group));

        let changed_route = LpdBeacon {
            http_url: "http://localhost:9001".into(),
            ..received.clone()
        };
        assert!(!changed_route.verify(&group));
        group.rotate_key(None);
        assert!(!received.verify(&group));
        beacon.sign(&group).unwrap();
        assert!(beacon.verify(&group));
        group.rotate_key(Some("phone"));
        assert!(!beacon.verify(&group));
        assert!(beacon.sign(&group).is_err());
    }
}
