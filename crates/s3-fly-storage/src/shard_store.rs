use s3_fly_core::crypto::blake3_hex;
use s3_fly_core::{Result, S3FlyError};
use std::fs::{self, File};
use std::io::Write;
use std::path::{Path, PathBuf};
use uuid::Uuid;

/// Content-addressed, crash-safe atomic shard store for a single node/disk.
/// Writes always go through `temp -> fsync -> atomic rename` so torn writes cannot corrupt shards.
#[derive(Debug, Clone)]
pub struct DiskShardStore {
    root: PathBuf,
}

#[derive(Debug, Clone, Default)]
pub struct ShardStoreStats {
    pub shard_count: usize,
    pub total_bytes: u64,
}

impl DiskShardStore {
    pub fn open(root: impl AsRef<Path>) -> Result<Self> {
        let root = root.as_ref().to_path_buf();
        fs::create_dir_all(root.join("shards"))?;
        fs::create_dir_all(root.join("tmp"))?;
        Ok(Self { root })
    }

    pub fn root(&self) -> &Path {
        &self.root
    }

    fn shard_path(&self, hash: &str) -> Result<PathBuf> {
        if hash.len() < 8 || !hash.chars().all(|c| c.is_ascii_hexdigit()) {
            return Err(S3FlyError::InvalidArgument(format!(
                "invalid shard hash '{hash}'"
            )));
        }
        Ok(self
            .root
            .join("shards")
            .join(&hash[0..2])
            .join(&hash[2..4])
            .join(format!("{hash}.shard")))
    }

    /// Atomically persist a shard and verify its BLAKE3 content hash matches `expected_hash`.
    pub fn put_shard(&self, expected_hash: &str, data: &[u8]) -> Result<()> {
        let actual = blake3_hex(data);
        if actual != expected_hash {
            return Err(S3FlyError::DataCorrupted(format!(
                "shard hash mismatch on write: expected {expected_hash}, got {actual}"
            )));
        }

        let target = self.shard_path(expected_hash)?;
        if target.exists() {
            return Ok(());
        }
        if let Some(parent) = target.parent() {
            fs::create_dir_all(parent)?;
        }

        let tmp_path = self.root.join("tmp").join(format!("{}.tmp", Uuid::new_v4()));
        {
            let mut file = File::create(&tmp_path)?;
            file.write_all(data)?;
            file.sync_all()?;
        }
        fs::rename(&tmp_path, &target)?;
        Ok(())
    }

    /// Read raw shard bytes (caller/erasure decoder verifies BLAKE3 to detect silent disk bit-rot).
    pub fn get_shard_raw(&self, hash: &str) -> Result<Option<Vec<u8>>> {
        let path = self.shard_path(hash)?;
        if !path.exists() {
            return Ok(None);
        }
        Ok(Some(fs::read(path)?))
    }

    /// Read and cryptographically verify a shard via BLAKE3.
    pub fn get_shard_verified(&self, hash: &str) -> Result<Option<Vec<u8>>> {
        let Some(bytes) = self.get_shard_raw(hash)? else {
            return Ok(None);
        };
        if blake3_hex(&bytes) != hash {
            return Err(S3FlyError::DataCorrupted(format!(
                "silent bit-rot detected in shard {hash}"
            )));
        }
        Ok(Some(bytes))
    }

    pub fn has_shard(&self, hash: &str) -> bool {
        self.shard_path(hash).map(|p| p.exists()).unwrap_or(false)
    }

    pub fn delete_shard(&self, hash: &str) -> Result<()> {
        let path = self.shard_path(hash)?;
        if path.exists() {
            fs::remove_file(path)?;
        }
        Ok(())
    }

    /// Overwrite a shard cleanly (used by Macrophage self-healing after bit-rot detection).
    pub fn overwrite_healed_shard(&self, expected_hash: &str, data: &[u8]) -> Result<()> {
        let actual = blake3_hex(data);
        if actual != expected_hash {
            return Err(S3FlyError::DataCorrupted(
                "refusing to heal with invalid shard bytes".to_string(),
            ));
        }
        let target = self.shard_path(expected_hash)?;
        if let Some(parent) = target.parent() {
            fs::create_dir_all(parent)?;
        }
        let tmp_path = self.root.join("tmp").join(format!("{}.heal", Uuid::new_v4()));
        {
            let mut file = File::create(&tmp_path)?;
            file.write_all(data)?;
            file.sync_all()?;
        }
        fs::rename(&tmp_path, &target)?;
        Ok(())
    }

    /// Deliberately flip bits in an on-disk shard (Chaos Engineering tool to demonstrate
    /// real-time BLAKE3 bit-rot detection & Reed-Solomon tissue regeneration!).
    pub fn inject_bit_rot(&self, hash: &str) -> Result<bool> {
        let path = self.shard_path(hash)?;
        if !path.exists() {
            return Ok(false);
        }
        let mut bytes = fs::read(&path)?;
        if bytes.is_empty() {
            bytes.push(0xFF);
        } else {
            bytes[0] ^= 0xFF;
            let mid = bytes.len() / 2;
            bytes[mid] ^= 0xA5;
        }
        fs::write(&path, bytes)?;
        Ok(true)
    }

    /// Enumerate all shard hashes currently on disk.
    pub fn list_shard_hashes(&self) -> Result<Vec<String>> {
        let mut hashes = Vec::new();
        let shards_dir = self.root.join("shards");
        if !shards_dir.exists() {
            return Ok(hashes);
        }
        for l1 in fs::read_dir(shards_dir)? {
            let l1 = l1?;
            if !l1.file_type()?.is_dir() {
                continue;
            }
            for l2 in fs::read_dir(l1.path())? {
                let l2 = l2?;
                if !l2.file_type()?.is_dir() {
                    continue;
                }
                for entry in fs::read_dir(l2.path())? {
                    let entry = entry?;
                    let name = entry.file_name().to_string_lossy().to_string();
                    if let Some(hash) = name.strip_suffix(".shard") {
                        hashes.push(hash.to_string());
                    }
                }
            }
        }
        Ok(hashes)
    }

    pub fn stats(&self) -> Result<ShardStoreStats> {
        let mut stats = ShardStoreStats::default();
        let shards_dir = self.root.join("shards");
        if !shards_dir.exists() {
            return Ok(stats);
        }
        for l1 in fs::read_dir(shards_dir)? {
            let l1 = l1?;
            if !l1.file_type()?.is_dir() {
                continue;
            }
            for l2 in fs::read_dir(l1.path())? {
                let l2 = l2?;
                if !l2.file_type()?.is_dir() {
                    continue;
                }
                for entry in fs::read_dir(l2.path())? {
                    let entry = entry?;
                    if entry.file_type()?.is_file() {
                        stats.shard_count += 1;
                        stats.total_bytes += entry.metadata()?.len();
                    }
                }
            }
        }
        Ok(stats)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn atomic_shard_write_bitrot_detection_and_heal() {
        let dir = std::env::temp_dir().join(format!("s3-fly-shard-{}", Uuid::new_v4()));
        let store = DiskShardStore::open(&dir).unwrap();
        let data = b"erasure coded shard payload bytes 99.999999999%";
        let hash = blake3_hex(data);

        store.put_shard(&hash, data).unwrap();
        assert_eq!(store.get_shard_verified(&hash).unwrap().unwrap(), data);

        // Inject silent disk bit-rot
        assert!(store.inject_bit_rot(&hash).unwrap());
        assert!(store.get_shard_verified(&hash).is_err());

        // Macrophage overwrites with reconstructed healthy shard
        store.overwrite_healed_shard(&hash, data).unwrap();
        assert_eq!(store.get_shard_verified(&hash).unwrap().unwrap(), data);

        let _ = fs::remove_dir_all(&dir);
    }
}
