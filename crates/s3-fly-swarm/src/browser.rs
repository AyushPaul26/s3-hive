use crate::{groups::GroupRegistry, organism::HiveOrganism};
use base64::{engine::general_purpose::STANDARD as B64, Engine as _};
use chrono::{DateTime, Utc};
use s3_fly_core::{Result, S3FlyError, StorageVisibility, ViewerContext};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};

/// Placeholder filename stored when creating an empty folder in S3 prefix hierarchy.
pub const FOLDER_MARKER_SUFFIX: &str = ".s3fly-folder";

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct Breadcrumb {
    pub label: String,
    pub prefix: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct FolderEntry {
    pub name: String,
    pub prefix: String,
    pub file_count: usize,
    pub total_bytes: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BrowseFileEntry {
    pub name: String,
    pub key: String,
    pub bucket: String,
    pub size: u64,
    pub content_type: String,
    pub created_at: DateTime<Utc>,
    pub blake3_root: String,
    pub shard_count: usize,
    pub access_count: u64,
    pub encrypted: bool,
    pub previewable: bool,
    pub is_image: bool,
    pub is_private_vault: bool,
    pub storage_scope: StorageVisibility,
    pub uploaded_by_id: String,
    pub uploaded_by_name: String,
    #[serde(default)]
    pub uploaded_from_device: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BrowseResponse {
    pub bucket: String,
    pub visibility: StorageVisibility,
    pub active_scope: Option<StorageVisibility>,
    pub owner_group_id: Option<String>,
    pub vault_locked: bool,
    pub peer_vault_shards_hosted: usize,
    pub peer_vault_bytes_hosted: u64,
    pub common_count: usize,
    pub private_count: usize,
    pub local_count: usize,
    pub viewer: ViewerContext,
    pub prefix: String,
    pub breadcrumbs: Vec<Breadcrumb>,
    pub folders: Vec<FolderEntry>,
    pub files: Vec<BrowseFileEntry>,
    /// All known folder prefixes across the active lane for rendering the left folder tree.
    pub all_folder_paths: Vec<String>,
    pub total_files: usize,
    pub total_bytes: u64,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ObjectPreview {
    pub bucket: String,
    pub key: String,
    pub content_type: String,
    pub size: u64,
    /// `"text"`, `"image"`, or `"binary"`.
    pub kind: String,
    pub text_preview: Option<String>,
    pub image_data_url: Option<String>,
    pub truncated: bool,
    pub blake3_root: String,
    pub shard_count: usize,
    pub created_at: DateTime<Utc>,
    pub storage_scope: StorageVisibility,
    pub uploaded_by_name: String,
    #[serde(default)]
    pub uploaded_from_device: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SearchFileHit {
    pub bucket: String,
    pub key: String,
    pub name: String,
    pub folder: String,
    pub size: u64,
    pub visibility: StorageVisibility,
    pub storage_scope: StorageVisibility,
    pub uploaded_by_name: String,
    #[serde(default)]
    pub uploaded_from_device: String,
    pub created_at: DateTime<Utc>,
    pub score: i32,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SearchFolderHit {
    pub bucket: String,
    pub prefix: String,
    pub name: String,
    pub file_count: usize,
    pub visibility: StorageVisibility,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SearchBucketHit {
    pub name: String,
    pub visibility: StorageVisibility,
    pub object_count: usize,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SearchGroupHit {
    pub id: String,
    pub name: String,
    pub device_count: usize,
    pub buckets: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct SearchResponse {
    pub query: String,
    pub files: Vec<SearchFileHit>,
    pub folders: Vec<SearchFolderHit>,
    pub buckets: Vec<SearchBucketHit>,
    pub groups: Vec<SearchGroupHit>,
}

pub fn is_folder_marker(key: &str) -> bool {
    key.ends_with(FOLDER_MARKER_SUFFIX) || key.ends_with('/')
}

pub fn is_image_file(key: &str, content_type: &str) -> bool {
    if content_type.starts_with("image/") {
        return true;
    }
    let ext = key.rsplit('.').next().unwrap_or("").to_ascii_lowercase();
    matches!(ext.as_str(), "png" | "jpg" | "jpeg" | "gif" | "webp" | "svg")
}

pub fn is_text_previewable(key: &str, content_type: &str) -> bool {
    if content_type.starts_with("text/")
        || content_type.contains("json")
        || content_type.contains("xml")
        || content_type.contains("javascript")
        || content_type.contains("toml")
        || content_type.contains("yaml")
    {
        return true;
    }
    let ext = key.rsplit('.').next().unwrap_or("").to_ascii_lowercase();
    matches!(
        ext.as_str(),
        "txt"
            | "md"
            | "json"
            | "toml"
            | "yaml"
            | "yml"
            | "xml"
            | "csv"
            | "log"
            | "rs"
            | "py"
            | "ts"
            | "tsx"
            | "js"
            | "jsx"
            | "html"
            | "css"
            | "sh"
            | "sql"
            | "go"
            | "c"
            | "h"
            | "cpp"
            | "env"
            | "ini"
            | "conf"
    )
}

impl HiveOrganism {
    /// Browse a bucket/space as the local owner across all readable lanes.
    pub fn browse_bucket(&self, bucket: &str, raw_prefix: &str) -> Result<BrowseResponse> {
        let viewer = self.local_viewer();
        self.browse_bucket_for_viewer(bucket, raw_prefix, None, &viewer)
    }

    /// Browse a bucket/space hierarchically at any folder `prefix`, strictly isolated by:
    /// 1. `viewer` identity (`QueenOwner` / `ColonyBee` vs guest `Pollinator`)
    /// 2. Optional `scope_filter` (`Common`, `PrivateVault`, or `LocalOnly`)
    ///
    /// - Files uploaded to `Common` appear ONLY under `Common`.
    /// - Files uploaded to `PrivateVault` appear ONLY under `PrivateVault` and ONLY to their uploader!
    /// - Files uploaded to `LocalOnly` appear ONLY under `LocalOnly` on this Mac and NEVER sync!
    /// - Visiting **Pollinators** can ONLY see `Common` files — Private & Local are strictly locked/hidden.
    pub fn browse_bucket_for_viewer(
        &self,
        bucket: &str,
        raw_prefix: &str,
        scope_filter: Option<StorageVisibility>,
        viewer: &ViewerContext,
    ) -> Result<BrowseResponse> {
        let cfg = self.require_local_bucket_access(bucket)?;
        if viewer.role.is_pollinator()
            && !viewer.allowed_buckets.is_empty()
            && !viewer.allowed_buckets.iter().any(|allowed| allowed == bucket)
        {
            return Err(S3FlyError::AccessDenied(
                "this Pollinator Pass does not grant access to this space".into(),
            ));
        }
        let norm_prefix = normalize_folder_prefix(raw_prefix);
        let list = self.list_objects_v2(bucket, "", None, 10_000, None)?;

        let mut peer_vault_shards = 0usize;
        let mut peer_vault_bytes = 0u64;
        let mut common_count = 0usize;
        let mut private_count = 0usize;
        let mut local_count = 0usize;

        // Pollinators trying to browse Private or Local lanes see a locked notice & zero items
        let pollinator_blocked_lane = viewer.role.is_pollinator()
            && matches!(
                scope_filter,
                Some(StorageVisibility::PrivateVault | StorageVisibility::LocalOnly)
            );
        let bucket_vault_locked = cfg.visibility.is_private_vault()
            && cfg
                .vault_owner_id
                .as_deref()
                .map(|owner| viewer.vault_owner_id.as_deref() != Some(owner))
                .unwrap_or(viewer.role.is_pollinator());
        let vault_locked = pollinator_blocked_lane || bucket_vault_locked;

        let mut folder_stats: BTreeMap<String, (usize, u64)> = BTreeMap::new();
        let mut all_folders: BTreeSet<String> = BTreeSet::new();
        let mut files = Vec::new();
        let mut total_files = 0usize;
        let mut total_bytes = 0u64;

        for obj in &list.contents {
            // Strict identity & Zero-Knowledge privacy boundary check FIRST!
            if !viewer.can_view_object(obj) {
                if obj.storage_scope.is_private_vault() || obj.vault_owner_id.is_some() {
                    peer_vault_shards += obj.shards.len();
                    peer_vault_bytes += obj.size;
                }
                continue;
            }

            let display_key = self.resolve_readable_key(bucket, obj);
            let marker = is_folder_marker(&display_key);

            if !marker {
                match obj.storage_scope {
                    StorageVisibility::Common => common_count += 1,
                    StorageVisibility::PrivateVault => private_count += 1,
                    StorageVisibility::LocalOnly => local_count += 1,
                }
            }

            // Enforce strict per-lane isolation: Common != Private != Local
            if let Some(want_scope) = scope_filter {
                if obj.storage_scope != want_scope {
                    continue;
                }
            }

            if vault_locked {
                continue;
            }

            // Collect every ancestor folder prefix inside the active lane for the sidebar folder tree
            let parts: Vec<&str> = display_key.split('/').collect();
            if parts.len() > 1 {
                let mut acc = String::new();
                for seg in &parts[..parts.len() - 1] {
                    if seg.is_empty() {
                        continue;
                    }
                    acc.push_str(seg);
                    acc.push('/');
                    all_folders.insert(acc.clone());
                }
            }

            if !marker {
                total_files += 1;
                total_bytes += obj.size;
            }

            // Filter by active folder prefix
            let Some(rest) = display_key.strip_prefix(&norm_prefix) else {
                continue;
            };
            if rest.is_empty() {
                continue;
            }

            if let Some((dir_name, _tail)) = rest.split_once('/') {
                if !dir_name.is_empty() {
                    let sub_prefix = format!("{norm_prefix}{dir_name}/");
                    let entry = folder_stats.entry(sub_prefix).or_insert((0, 0));
                    if !marker {
                        entry.0 += 1;
                        entry.1 += obj.size;
                    }
                }
            } else if !marker {
                let is_img = is_image_file(&display_key, &obj.content_type);
                let previewable = is_img || is_text_previewable(&display_key, &obj.content_type);
                let uploader_name = if obj.uploaded_by_name.is_empty() {
                    "Colony Bee".to_string()
                } else {
                    obj.uploaded_by_name.clone()
                };
                let uploaded_from_device = resolve_device_badge(&obj.uploaded_from_device, &uploader_name);
                files.push(BrowseFileEntry {
                    name: rest.to_string(),
                    key: obj.key.clone(),
                    bucket: bucket.to_string(),
                    size: obj.size,
                    content_type: obj.content_type.clone(),
                    created_at: obj.created_at,
                    blake3_root: obj.blake3_root.clone(),
                    shard_count: obj.shards.len(),
                    access_count: obj.access_count,
                    encrypted: obj.encrypted,
                    previewable,
                    is_image: is_img,
                    is_private_vault: obj.storage_scope.is_private_vault()
                        || obj.vault_owner_id.is_some(),
                    storage_scope: obj.storage_scope,
                    uploaded_by_id: obj.uploaded_by_id.clone(),
                    uploaded_by_name: uploader_name,
                    uploaded_from_device,
                });
            }
        }

        let folders = folder_stats
            .into_iter()
            .map(|(prefix, (file_count, total_bytes))| {
                let name = prefix
                    .trim_end_matches('/')
                    .rsplit('/')
                    .next()
                    .unwrap_or(&prefix)
                    .to_string();
                FolderEntry {
                    name,
                    prefix,
                    file_count,
                    total_bytes,
                }
            })
            .collect();

        // Build clickable breadcrumb trail
        let mut breadcrumbs = vec![Breadcrumb {
            label: bucket.to_string(),
            prefix: String::new(),
        }];
        let mut acc = String::new();
        for seg in norm_prefix.split('/').filter(|s| !s.is_empty()) {
            acc.push_str(seg);
            acc.push('/');
            breadcrumbs.push(Breadcrumb {
                label: seg.to_string(),
                prefix: acc.clone(),
            });
        }

        Ok(BrowseResponse {
            bucket: bucket.to_string(),
            visibility: cfg.visibility,
            active_scope: scope_filter,
            owner_group_id: cfg.owner_group_id,
            vault_locked,
            peer_vault_shards_hosted: peer_vault_shards,
            peer_vault_bytes_hosted: peer_vault_bytes,
            common_count,
            private_count,
            local_count,
            viewer: viewer.clone(),
            prefix: norm_prefix,
            breadcrumbs,
            folders,
            files,
            all_folder_paths: all_folders.into_iter().collect(),
            total_files,
            total_bytes,
        })
    }

    /// Create an empty folder inside a bucket (defaulting to the bucket's scope).
    pub async fn create_folder(
        self: &std::sync::Arc<Self>,
        bucket: &str,
        folder_path: &str,
    ) -> Result<String> {
        let viewer = self.local_viewer();
        self.create_folder_scoped(bucket, folder_path, None, &viewer)
            .await
    }

    /// Create an empty folder inside a specific privacy lane (`Common`, `PrivateVault`, or `LocalOnly`).
    pub async fn create_folder_scoped(
        self: &std::sync::Arc<Self>,
        bucket: &str,
        folder_path: &str,
        scope: Option<StorageVisibility>,
        viewer: &ViewerContext,
    ) -> Result<String> {
        let norm = normalize_folder_prefix(folder_path);
        if norm.is_empty() {
            return Err(S3FlyError::InvalidArgument(
                "folder name cannot be empty".into(),
            ));
        }
        let marker_key = format!("{norm}{FOLDER_MARKER_SUFFIX}");
        self.put_object_scoped(
            bucket,
            &marker_key,
            bytes::Bytes::from_static(b"s3fly-folder"),
            "application/x-directory".into(),
            BTreeMap::new(),
            None,
            scope,
            Some(viewer),
        )
        .await?;
        Ok(norm)
    }

    /// Read a quick preview (UTF-8 text snippet or inline image data URL) as the local owner.
    pub async fn preview_object(
        self: &std::sync::Arc<Self>,
        bucket: &str,
        key: &str,
    ) -> Result<ObjectPreview> {
        let viewer = self.local_viewer();
        self.preview_object_for_viewer(bucket, key, &viewer).await
    }

    /// Read a quick preview enforcing `viewer` identity & Zero-Knowledge Private Vault rules!
    pub async fn preview_object_for_viewer(
        self: &std::sync::Arc<Self>,
        bucket: &str,
        key: &str,
        viewer: &ViewerContext,
    ) -> Result<ObjectPreview> {
        let (meta, bytes) = self
            .get_object_for_viewer(bucket, key, None, viewer)
            .await?;
        let display_key = self.resolve_readable_key(bucket, &meta);
        let is_img = is_image_file(&display_key, &meta.content_type);
        let is_txt = is_text_previewable(&display_key, &meta.content_type);
        let uploaded_by_name = if meta.uploaded_by_name.is_empty() {
            "Colony Bee".to_string()
        } else {
            meta.uploaded_by_name.clone()
        };
        let uploaded_from_device =
            resolve_device_badge(&meta.uploaded_from_device, &uploaded_by_name);

        if is_img && bytes.len() <= 8 * 1024 * 1024 {
            let mime = if meta.content_type.starts_with("image/") {
                meta.content_type.clone()
            } else {
                guess_image_mime(&display_key).to_string()
            };
            let data_url = format!("data:{mime};base64,{}", B64.encode(&bytes));
            return Ok(ObjectPreview {
                bucket: bucket.to_string(),
                key: display_key,
                content_type: mime,
                size: meta.size,
                kind: "image".into(),
                text_preview: None,
                image_data_url: Some(data_url),
                truncated: false,
                blake3_root: meta.blake3_root,
                shard_count: meta.shards.len(),
                created_at: meta.created_at,
                storage_scope: meta.storage_scope,
                uploaded_by_name,
                uploaded_from_device,
            });
        }

        let max_preview = 64 * 1024;
        let slice = &bytes[..bytes.len().min(max_preview)];
        let looks_utf8 = is_txt || std::str::from_utf8(slice).is_ok();
        if looks_utf8 {
            let text = String::from_utf8_lossy(slice).to_string();
            return Ok(ObjectPreview {
                bucket: bucket.to_string(),
                key: display_key,
                content_type: meta.content_type,
                size: meta.size,
                kind: "text".into(),
                text_preview: Some(text),
                image_data_url: None,
                truncated: bytes.len() > max_preview,
                blake3_root: meta.blake3_root,
                shard_count: meta.shards.len(),
                created_at: meta.created_at,
                storage_scope: meta.storage_scope,
                uploaded_by_name,
                uploaded_from_device,
            });
        }

        Ok(ObjectPreview {
            bucket: bucket.to_string(),
            key: display_key,
            content_type: meta.content_type,
            size: meta.size,
            kind: "binary".into(),
            text_preview: None,
            image_data_url: None,
            truncated: false,
            blake3_root: meta.blake3_root,
            shard_count: meta.shards.len(),
            created_at: meta.created_at,
            storage_scope: meta.storage_scope,
            uploaded_by_name,
            uploaded_from_device,
        })
    }

    /// Global instant fuzzy/substring search as the local owner.
    pub fn search_all(&self, raw_query: &str) -> SearchResponse {
        let viewer = self.local_viewer();
        self.search_all_for_viewer(raw_query, &viewer)
    }

    /// Global instant fuzzy/substring search strictly respecting `viewer` privacy boundaries
    /// (Pollinators NEVER receive hits for Private Vault or Local files!).
    pub fn search_all_for_viewer(&self, raw_query: &str, viewer: &ViewerContext) -> SearchResponse {
        let query = raw_query.trim().to_string();
        let q = query.to_ascii_lowercase();

        let mut files = Vec::new();
        let mut folders_map: BTreeMap<(String, String), (usize, StorageVisibility)> = BTreeMap::new();
        let mut buckets = Vec::new();

        for bcfg in self.list_buckets() {
            if viewer.role.is_pollinator()
                && !viewer.allowed_buckets.is_empty()
                && !viewer.allowed_buckets.iter().any(|b| b == &bcfg.name)
            {
                continue;
            }
            if viewer.role.is_pollinator() && !bcfg.visibility.replicates_to_group() {
                continue;
            }

            let list = self
                .list_objects_v2(&bcfg.name, "", None, 10_000, None)
                .map(|r| r.contents)
                .unwrap_or_default();

            let mut readable_count = 0usize;
            for obj in &list {
                if !viewer.can_view_object(obj) {
                    continue;
                }
                let display_key = self.resolve_readable_key(&bcfg.name, obj);
                if is_folder_marker(&display_key) {
                    if let Some((parent, _)) = display_key.rsplit_once('/') {
                        let pref = format!("{parent}/");
                        folders_map
                            .entry((bcfg.name.clone(), pref))
                            .or_insert((0, obj.storage_scope));
                    }
                    continue;
                }
                readable_count += 1;

                if let Some((parent, _)) = display_key.rsplit_once('/') {
                    let pref = format!("{parent}/");
                    let e = folders_map
                        .entry((bcfg.name.clone(), pref))
                        .or_insert((0, obj.storage_scope));
                    e.0 += 1;
                }

                let score = fuzzy_match_score(&q, &display_key, &bcfg.name);
                if score > 0 {
                    let (folder, name) = match display_key.rsplit_once('/') {
                        Some((f, n)) => (format!("{f}/"), n.to_string()),
                        None => (String::new(), display_key.clone()),
                    };
                    let uploader_name = if obj.uploaded_by_name.is_empty() {
                        "Colony Bee".to_string()
                    } else {
                        obj.uploaded_by_name.clone()
                    };
                    let uploaded_from_device =
                        resolve_device_badge(&obj.uploaded_from_device, &uploader_name);
                    files.push(SearchFileHit {
                        bucket: bcfg.name.clone(),
                        key: obj.key.clone(),
                        name,
                        folder,
                        size: obj.size,
                        visibility: obj.storage_scope,
                        storage_scope: obj.storage_scope,
                        uploaded_by_name: uploader_name,
                        uploaded_from_device,
                        created_at: obj.created_at,
                        score,
                    });
                }
            }

            if q.is_empty() || bcfg.name.to_ascii_lowercase().contains(&q) {
                buckets.push(SearchBucketHit {
                    name: bcfg.name.clone(),
                    visibility: bcfg.visibility,
                    object_count: readable_count,
                });
            }
        }

        files.sort_by(|a, b| {
            b.score
                .cmp(&a.score)
                .then_with(|| b.created_at.cmp(&a.created_at))
        });
        files.truncate(40);

        let mut folders: Vec<SearchFolderHit> = folders_map
            .into_iter()
            .filter(|((_, pref), _)| q.is_empty() || pref.to_ascii_lowercase().contains(&q))
            .map(|((bucket, prefix), (file_count, visibility))| {
                let name = prefix
                    .trim_end_matches('/')
                    .rsplit('/')
                    .next()
                    .unwrap_or(&prefix)
                    .to_string();
                SearchFolderHit {
                    bucket,
                    prefix,
                    name,
                    file_count,
                    visibility,
                }
            })
            .collect();
        folders.truncate(20);

        let groups: Vec<SearchGroupHit> = if viewer.role.is_pollinator() {
            Vec::new()
        } else {
            self.groups
                .list()
                .into_iter()
                .filter(|group| self.is_local_group_member(group))
                .map(|mut group| {
                    group.buckets = group
                        .buckets
                        .iter()
                        .filter(|name| {
                            self.require_local_bucket_access(name).is_ok_and(|cfg| {
                                GroupRegistry::group_bucket_is_authorized(&group, &cfg)
                            })
                        })
                        .cloned()
                        .collect();
                    group
                })
                .filter(|g| {
                    q.is_empty()
                        || g.name.to_ascii_lowercase().contains(&q)
                        || g.id.to_ascii_lowercase().contains(&q)
                        || g.buckets
                            .iter()
                            .any(|b| b.to_ascii_lowercase().contains(&q))
                })
                .map(|g| SearchGroupHit {
                    id: g.id,
                    name: g.name,
                    device_count: g.devices.len(),
                    buckets: g.buckets,
                })
                .collect()
        };

        SearchResponse {
            query,
            files,
            folders,
            buckets,
            groups,
        }
    }
}

pub fn normalize_folder_prefix(raw: &str) -> String {
    let trimmed = raw.trim().trim_matches('/');
    if trimmed.is_empty() {
        String::new()
    } else {
        let clean: Vec<&str> = trimmed
            .split('/')
            .map(str::trim)
            .filter(|s| !s.is_empty() && *s != "." && *s != "..")
            .collect();
        if clean.is_empty() {
            String::new()
        } else {
            format!("{}/", clean.join("/"))
        }
    }
}

fn fuzzy_match_score(q: &str, key: &str, bucket: &str) -> i32 {
    if q.is_empty() {
        return 10;
    }
    let key_lc = key.to_ascii_lowercase();
    let name_lc = key_lc.rsplit('/').next().unwrap_or(&key_lc);
    if name_lc == q {
        return 120;
    }
    if name_lc.starts_with(q) {
        return 95;
    }
    if name_lc.contains(q) {
        return 75;
    }
    if key_lc.contains(q) {
        return 55;
    }
    if bucket.to_ascii_lowercase().contains(q) {
        return 30;
    }
    let mut chars = q.chars().peekable();
    for c in name_lc.chars() {
        if chars.peek() == Some(&c) {
            chars.next();
        }
    }
    if chars.peek().is_none() {
        25
    } else {
        0
    }
}

fn guess_image_mime(key: &str) -> &'static str {
    match key.rsplit('.').next().unwrap_or("").to_ascii_lowercase().as_str() {
        "png" => "image/png",
        "jpg" | "jpeg" => "image/jpeg",
        "gif" => "image/gif",
        "webp" => "image/webp",
        "svg" => "image/svg+xml",
        _ => "application/octet-stream",
    }
}

fn resolve_device_badge(raw: &str, uploader_name: &str) -> String {
    let trimmed = raw.trim();
    if !trimmed.is_empty() {
        return trimmed.to_string();
    }
    if uploader_name.eq_ignore_ascii_case("mobile") {
        "iPhone".to_string()
    } else {
        String::new()
    }
}
