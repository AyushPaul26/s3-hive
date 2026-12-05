use bytes::Bytes;
use parking_lot::RwLock;
use serde::{Deserialize, Serialize};
use std::collections::{HashMap, VecDeque};
use std::sync::atomic::{AtomicU64, AtomicUsize, Ordering};
use std::time::Instant;

#[derive(Debug, Clone)]
struct CacheEntry {
    data: Bytes,
    hits: u64,
    inserted_at: Instant,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CacheStats {
    pub entries: usize,
    pub bytes_used: usize,
    pub max_bytes: usize,
    pub hits: u64,
    pub misses: u64,
    pub evictions: u64,
    pub hit_rate: f64,
}

/// Ultra-low-latency L1 adaptive hot-object cache.
/// Dynamically resized by the AI Cortex based on live hit rate & tail latency.
pub struct HotCache {
    inner: RwLock<CacheInner>,
    max_bytes: AtomicUsize,
    hits: AtomicU64,
    misses: AtomicU64,
    evictions: AtomicU64,
}

struct CacheInner {
    map: HashMap<String, CacheEntry>,
    order: VecDeque<String>,
    bytes_used: usize,
}

impl HotCache {
    pub fn new(max_bytes: usize) -> Self {
        Self {
            inner: RwLock::new(CacheInner {
                map: HashMap::new(),
                order: VecDeque::new(),
                bytes_used: 0,
            }),
            max_bytes: AtomicUsize::new(max_bytes.max(1024 * 1024)),
            hits: AtomicU64::new(0),
            misses: AtomicU64::new(0),
            evictions: AtomicU64::new(0),
        }
    }

    pub fn make_key(bucket: &str, key: &str, version_id: &str) -> String {
        format!("{bucket}/{key}#{version_id}")
    }

    pub fn get(&self, cache_key: &str) -> Option<Bytes> {
        let mut guard = self.inner.write();
        if let Some(entry) = guard.map.get_mut(cache_key) {
            entry.hits += 1;
            let data = entry.data.clone();
            self.hits.fetch_add(1, Ordering::Relaxed);
            return Some(data);
        }
        self.misses.fetch_add(1, Ordering::Relaxed);
        None
    }

    pub fn insert(&self, cache_key: String, data: Bytes) {
        let max_bytes = self.max_bytes.load(Ordering::Relaxed);
        // Do not let a single giant object flush the entire L1 hot cache
        if data.len() > max_bytes / 2 {
            return;
        }
        let mut guard = self.inner.write();
        if let Some(old) = guard.map.remove(&cache_key) {
            guard.bytes_used = guard.bytes_used.saturating_sub(old.data.len());
        }
        while guard.bytes_used + data.len() > max_bytes {
            let Some(oldest_key) = guard.order.pop_front() else {
                break;
            };
            if let Some(removed) = guard.map.remove(&oldest_key) {
                guard.bytes_used = guard.bytes_used.saturating_sub(removed.data.len());
                self.evictions.fetch_add(1, Ordering::Relaxed);
            }
        }
        guard.bytes_used += data.len();
        guard.order.push_back(cache_key.clone());
        guard.map.insert(
            cache_key,
            CacheEntry {
                data,
                hits: 1,
                inserted_at: Instant::now(),
            },
        );
    }

    pub fn invalidate_prefix(&self, prefix: &str) {
        let mut guard = self.inner.write();
        let keys: Vec<String> = guard
            .map
            .keys()
            .filter(|k| k.starts_with(prefix))
            .cloned()
            .collect();
        for k in keys {
            if let Some(removed) = guard.map.remove(&k) {
                guard.bytes_used = guard.bytes_used.saturating_sub(removed.data.len());
            }
        }
    }

    /// Resize L1 cache dynamically (called by the AI Cortex evolutionary loop).
    pub fn set_max_bytes(&self, new_max: usize) {
        let new_max = new_max.clamp(4 * 1024 * 1024, 512 * 1024 * 1024);
        self.max_bytes.store(new_max, Ordering::Relaxed);
        let mut guard = self.inner.write();
        while guard.bytes_used > new_max {
            let Some(oldest_key) = guard.order.pop_front() else {
                break;
            };
            if let Some(removed) = guard.map.remove(&oldest_key) {
                guard.bytes_used = guard.bytes_used.saturating_sub(removed.data.len());
                self.evictions.fetch_add(1, Ordering::Relaxed);
            }
        }
    }

    /// Return hot `(cache_key, hits)` pairs exceeding `min_hits` (used by Viral Mitosis).
    pub fn hot_keys(&self, min_hits: u64) -> Vec<(String, u64)> {
        let guard = self.inner.read();
        let mut hot: Vec<(String, u64)> = guard
            .map
            .iter()
            .filter(|(_, e)| e.hits >= min_hits && e.inserted_at.elapsed().as_secs() < 3600)
            .map(|(k, e)| (k.clone(), e.hits))
            .collect();
        hot.sort_by(|a, b| b.1.cmp(&a.1));
        hot
    }

    pub fn stats(&self) -> CacheStats {
        let guard = self.inner.read();
        let hits = self.hits.load(Ordering::Relaxed);
        let misses = self.misses.load(Ordering::Relaxed);
        let total = hits + misses;
        CacheStats {
            entries: guard.map.len(),
            bytes_used: guard.bytes_used,
            max_bytes: self.max_bytes.load(Ordering::Relaxed),
            hits,
            misses,
            evictions: self.evictions.load(Ordering::Relaxed),
            hit_rate: if total == 0 {
                0.0
            } else {
                hits as f64 / total as f64
            },
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn hot_cache_tracks_hits_and_hot_keys() {
        let cache = HotCache::new(1024 * 1024);
        let key = HotCache::make_key("media", "hero.png", "v1");
        cache.insert(key.clone(), Bytes::from_static(b"image-bytes"));
        for _ in 0..5 {
            assert!(cache.get(&key).is_some());
        }
        let hot = cache.hot_keys(4);
        assert_eq!(hot.len(), 1);
        assert_eq!(hot[0].0, key);
        assert!(cache.stats().hit_rate > 0.9);
    }
}
