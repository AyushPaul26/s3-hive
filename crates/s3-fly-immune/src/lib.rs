use chrono::{DateTime, Utc};
use dashmap::DashMap;
use parking_lot::RwLock;
use s3_fly_core::NodeId;
use serde::{Deserialize, Serialize};
use std::collections::{HashSet, VecDeque};
use std::sync::atomic::{AtomicU32, AtomicU64, Ordering};
use std::time::{Duration, Instant};

/// Security/immune alert recorded when S3-Fly detects bit-rot, Byzantine peers,
/// flood attacks, or ransomware-like mass deletions.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ImmuneAlert {
    pub timestamp: DateTime<Utc>,
    pub kind: String,
    pub target: String,
    pub action_taken: String,
}

/// Live telemetry snapshot of the adaptive immune system.
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ImmuneStatus {
    pub quarantined_nodes: Vec<NodeId>,
    pub bit_rot_neutralized: u64,
    pub byzantine_strikes_total: u64,
    pub throttled_requests: u64,
    pub ransomware_shields_triggered: u64,
    pub rate_limit_rps: u32,
    pub ransomware_delete_threshold: u32,
    pub recent_alerts: Vec<ImmuneAlert>,
}

struct TokenBucket {
    tokens: f64,
    last_refill: Instant,
}

struct DeleteWindow {
    timestamps: VecDeque<Instant>,
}

/// Adaptive Immune System ("T-Cells & Antibodies") for S3-Fly:
/// 1. Byzantine & Bit-Rot Peer Quarantine via cryptographic BLAKE3 trust decay
/// 2. Per-client adaptive token-bucket rate limiter (tuned live by AI Cortex)
/// 3. Ransomware / mass-delete anomaly shield (converts destructive bursts into versioned soft deletes)
pub struct ImmuneSystem {
    node_trust: DashMap<NodeId, f64>,
    node_strikes: DashMap<NodeId, u32>,
    quarantined: RwLock<HashSet<NodeId>>,
    rate_buckets: DashMap<String, TokenBucket>,
    delete_windows: DashMap<String, DeleteWindow>,
    alerts: RwLock<VecDeque<ImmuneAlert>>,

    rate_limit_rps: AtomicU32,
    ransomware_delete_threshold: AtomicU32,
    bit_rot_neutralized: AtomicU64,
    byzantine_strikes_total: AtomicU64,
    throttled_requests: AtomicU64,
    ransomware_shields_triggered: AtomicU64,
}

impl Default for ImmuneSystem {
    fn default() -> Self {
        Self::new(500, 12)
    }
}

impl ImmuneSystem {
    pub fn new(rate_limit_rps: u32, ransomware_delete_threshold: u32) -> Self {
        Self {
            node_trust: DashMap::new(),
            node_strikes: DashMap::new(),
            quarantined: RwLock::new(HashSet::new()),
            rate_buckets: DashMap::new(),
            delete_windows: DashMap::new(),
            alerts: RwLock::new(VecDeque::with_capacity(64)),
            rate_limit_rps: AtomicU32::new(rate_limit_rps.max(10)),
            ransomware_delete_threshold: AtomicU32::new(ransomware_delete_threshold.max(3)),
            bit_rot_neutralized: AtomicU64::new(0),
            byzantine_strikes_total: AtomicU64::new(0),
            throttled_requests: AtomicU64::new(0),
            ransomware_shields_triggered: AtomicU64::new(0),
        }
    }

    pub fn set_rate_limit_rps(&self, rps: u32) {
        self.rate_limit_rps.store(rps.clamp(20, 10_000), Ordering::Relaxed);
    }

    pub fn rate_limit_rps(&self) -> u32 {
        self.rate_limit_rps.load(Ordering::Relaxed)
    }

    fn push_alert(&self, kind: &str, target: impl Into<String>, action: impl Into<String>) {
        let mut guard = self.alerts.write();
        if guard.len() >= 50 {
            guard.pop_front();
        }
        guard.push_back(ImmuneAlert {
            timestamp: Utc::now(),
            kind: kind.to_string(),
            target: target.into(),
            action_taken: action.into(),
        });
    }

    /// Reinforce trust score when a peer serves a BLAKE3-verified shard cleanly.
    pub fn record_valid_shard(&self, node_id: &str) -> f64 {
        let mut entry = self.node_trust.entry(node_id.to_string()).or_insert(1.0);
        *entry = (*entry + 0.02).min(1.0);
        *entry
    }

    /// Penalize a peer that served a bit-rotted or Byzantine-tampered shard.
    /// Returns `(new_trust, newly_quarantined)`.
    pub fn record_corrupted_shard(&self, node_id: &str, shard_hash: &str) -> (f64, bool) {
        self.bit_rot_neutralized.fetch_add(1, Ordering::Relaxed);
        self.byzantine_strikes_total.fetch_add(1, Ordering::Relaxed);

        let strikes = {
            let mut s = self.node_strikes.entry(node_id.to_string()).or_insert(0);
            *s += 1;
            *s
        };

        let new_trust = {
            let mut t = self.node_trust.entry(node_id.to_string()).or_insert(1.0);
            *t = (*t - 0.35).max(0.0);
            *t
        };

        let newly_quarantined = if new_trust < 0.25 || strikes >= 3 {
            self.quarantined.write().insert(node_id.to_string())
        } else {
            false
        };

        self.push_alert(
            if newly_quarantined {
                "BYZANTINE_QUARANTINE"
            } else {
                "BIT_ROT_DETECTED"
            },
            format!("{node_id} (shard {}..)", &shard_hash[..8.min(shard_hash.len())]),
            if newly_quarantined {
                format!("Quarantined peer (trust={new_trust:.2}, strikes={strikes}) & initiated RS repair")
            } else {
                format!("Rejected corrupt shard (trust={new_trust:.2}), reconstructing from honest quorum")
            },
        );

        (new_trust, newly_quarantined)
    }

    /// Release a healed/recovered peer from quarantine and restore healthy baseline trust.
    pub fn rehabilitate_node(&self, node_id: &str) {
        self.quarantined.write().remove(node_id);
        self.node_strikes.insert(node_id.to_string(), 0);
        self.node_trust.insert(node_id.to_string(), 0.85);
        self.push_alert(
            "NODE_REHABILITATED",
            node_id.to_string(),
            "Cleared quarantine after verification; trust restored to 0.85",
        );
    }

    pub fn is_quarantined(&self, node_id: &str) -> bool {
        self.quarantined.read().contains(node_id)
    }

    pub fn trust_of(&self, node_id: &str) -> f64 {
        self.node_trust.get(node_id).map(|v| *v).unwrap_or(1.0)
    }

    /// T-Cell adaptive rate limiter per client IP / access key.
    /// Returns `Ok(())` if permitted, or `Err(retry_after_ms)` when throttled.
    pub fn check_rate_limit(&self, client_key: &str) -> Result<(), u64> {
        let rps = self.rate_limit_rps.load(Ordering::Relaxed) as f64;
        let burst = (rps * 1.5).max(20.0);
        let now = Instant::now();

        let mut bucket = self
            .rate_buckets
            .entry(client_key.to_string())
            .or_insert_with(|| TokenBucket {
                tokens: burst,
                last_refill: now,
            });

        let elapsed = now.duration_since(bucket.last_refill).as_secs_f64();
        bucket.tokens = (bucket.tokens + elapsed * rps).min(burst);
        bucket.last_refill = now;

        if bucket.tokens >= 1.0 {
            bucket.tokens -= 1.0;
            Ok(())
        } else {
            self.throttled_requests.fetch_add(1, Ordering::Relaxed);
            self.push_alert(
                "T_CELL_THROTTLE",
                client_key.to_string(),
                format!("Rate limit exceeded ({rps:.0} req/s ceiling); returning HTTP 429 SlowDown"),
            );
            let wait_ms = ((1.0 - bucket.tokens) / rps * 1000.0).ceil() as u64;
            Err(wait_ms.max(50))
        }
    }

    /// Detect ransomware-like mass-deletion bursts on a bucket within a 10-second sliding window.
    /// Returns `true` when the shield activates (instructing storage to preserve data via soft DeleteMarkers!).
    pub fn evaluate_delete_burst(&self, bucket: &str, client_key: &str) -> bool {
        let key = format!("{bucket}::{client_key}");
        let now = Instant::now();
        let window = Duration::from_secs(10);
        let threshold = self.ransomware_delete_threshold.load(Ordering::Relaxed) as usize;

        let mut entry = self
            .delete_windows
            .entry(key)
            .or_insert_with(|| DeleteWindow {
                timestamps: VecDeque::new(),
            });

        while let Some(front) = entry.timestamps.front() {
            if now.duration_since(*front) > window {
                entry.timestamps.pop_front();
            } else {
                break;
            }
        }
        entry.timestamps.push_back(now);

        if entry.timestamps.len() >= threshold {
            self.ransomware_shields_triggered
                .fetch_add(1, Ordering::Relaxed);
            self.push_alert(
                "RANSOMWARE_SHIELD",
                format!("bucket={bucket} client={client_key}"),
                format!(
                    "Mass-delete anomaly ({} deletes/10s) -> forced versioning + soft DeleteMarker preservation",
                    entry.timestamps.len()
                ),
            );
            true
        } else {
            false
        }
    }

    pub fn status(&self) -> ImmuneStatus {
        let mut quarantined_nodes: Vec<NodeId> = self.quarantined.read().iter().cloned().collect();
        quarantined_nodes.sort();
        ImmuneStatus {
            quarantined_nodes,
            bit_rot_neutralized: self.bit_rot_neutralized.load(Ordering::Relaxed),
            byzantine_strikes_total: self.byzantine_strikes_total.load(Ordering::Relaxed),
            throttled_requests: self.throttled_requests.load(Ordering::Relaxed),
            ransomware_shields_triggered: self.ransomware_shields_triggered.load(Ordering::Relaxed),
            rate_limit_rps: self.rate_limit_rps.load(Ordering::Relaxed),
            ransomware_delete_threshold: self.ransomware_delete_threshold.load(Ordering::Relaxed),
            recent_alerts: self.alerts.read().iter().cloned().collect(),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn byzantine_peer_is_quarantined_after_repeated_corrupt_shards() {
        let immune = ImmuneSystem::default();
        assert!(!immune.is_quarantined("bee-04"));
        let (t1, q1) = immune.record_corrupted_shard("bee-04", "deadbeef12345678");
        assert!(!q1);
        assert!(t1 < 0.7);
        let (_, q2) = immune.record_corrupted_shard("bee-04", "deadbeef12345678");
        assert!(!q2);
        let (t3, q3) = immune.record_corrupted_shard("bee-04", "deadbeef12345678");
        assert!(q3);
        assert!(t3 < 0.25);
        assert!(immune.is_quarantined("bee-04"));

        immune.rehabilitate_node("bee-04");
        assert!(!immune.is_quarantined("bee-04"));
    }

    #[test]
    fn ransomware_shield_activates_on_delete_storm() {
        let immune = ImmuneSystem::new(500, 4);
        assert!(!immune.evaluate_delete_burst("prod-data", "10.0.0.7"));
        assert!(!immune.evaluate_delete_burst("prod-data", "10.0.0.7"));
        assert!(!immune.evaluate_delete_burst("prod-data", "10.0.0.7"));
        assert!(immune.evaluate_delete_burst("prod-data", "10.0.0.7"));
        assert_eq!(immune.status().ransomware_shields_triggered, 1);
    }
}
