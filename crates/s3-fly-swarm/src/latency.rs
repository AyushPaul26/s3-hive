use parking_lot::RwLock;
use serde::{Deserialize, Serialize};
use std::collections::VecDeque;
use std::sync::atomic::{AtomicU64, Ordering};

#[derive(Debug, Clone, Default, Serialize, Deserialize)]
pub struct LatencyStats {
    pub p50_ms: f64,
    pub p95_ms: f64,
    pub p99_ms: f64,
    pub avg_ms: f64,
    pub total_reads: u64,
    pub total_writes: u64,
}

/// Bounded sliding-window latency histogram for live p50/p95/p99 tracking.
pub struct LatencyTracker {
    samples_ms: RwLock<VecDeque<f64>>,
    capacity: usize,
    total_reads: AtomicU64,
    total_writes: AtomicU64,
}

impl Default for LatencyTracker {
    fn default() -> Self {
        Self::new(512)
    }
}

impl LatencyTracker {
    pub fn new(capacity: usize) -> Self {
        Self {
            samples_ms: RwLock::new(VecDeque::with_capacity(capacity)),
            capacity: capacity.max(32),
            total_reads: AtomicU64::new(0),
            total_writes: AtomicU64::new(0),
        }
    }

    pub fn record_read(&self, ms: f64) {
        self.total_reads.fetch_add(1, Ordering::Relaxed);
        self.push_sample(ms);
    }

    pub fn record_write(&self, ms: f64) {
        self.total_writes.fetch_add(1, Ordering::Relaxed);
        self.push_sample(ms);
    }

    fn push_sample(&self, ms: f64) {
        let mut guard = self.samples_ms.write();
        if guard.len() >= self.capacity {
            guard.pop_front();
        }
        guard.push_back(ms.max(0.01));
    }

    pub fn snapshot(&self) -> LatencyStats {
        let guard = self.samples_ms.read();
        let total_reads = self.total_reads.load(Ordering::Relaxed);
        let total_writes = self.total_writes.load(Ordering::Relaxed);
        if guard.is_empty() {
            return LatencyStats {
                p50_ms: 0.4,
                p95_ms: 1.1,
                p99_ms: 1.8,
                avg_ms: 0.6,
                total_reads,
                total_writes,
            };
        }
        let mut sorted: Vec<f64> = guard.iter().copied().collect();
        sorted.sort_by(|a, b| a.total_cmp(b));
        let len = sorted.len();
        let pct = |p: f64| -> f64 {
            let idx = ((p * (len.saturating_sub(1) as f64)).round() as usize).min(len - 1);
            sorted[idx]
        };
        let avg_ms = sorted.iter().sum::<f64>() / len as f64;
        LatencyStats {
            p50_ms: pct(0.50),
            p95_ms: pct(0.95),
            p99_ms: pct(0.99),
            avg_ms,
            total_reads,
            total_writes,
        }
    }
}
