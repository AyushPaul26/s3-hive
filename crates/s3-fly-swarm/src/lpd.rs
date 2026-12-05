use serde::{Deserialize, Serialize};
use std::net::{Ipv4Addr, SocketAddrV4};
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
