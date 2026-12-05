use axum::http::HeaderMap;
use parking_lot::RwLock;
use s3_fly_core::crypto::{enforce_private_file_perms, hash_passcode_argon2, verify_passcode_hash};
use std::collections::HashSet;
use std::path::{Path, PathBuf};
use uuid::Uuid;

/// Optional passcode protection for LAN / iPhone browsers opening the Aero Hive 3D Web UI (`/ui`).
/// Localhost (`127.0.0.1` / `localhost` / `[::1]`) always stays frictionless unless locked, while
/// external Wi-Fi/LAN browsers prompt for the passcode whenever one is configured.
pub struct WebUiAuth {
    hash_path: PathBuf,
    passcode_hash: RwLock<Option<String>>,
    sessions: RwLock<HashSet<String>>,
}

impl WebUiAuth {
    pub fn open(data_dir: &Path) -> Self {
        let hash_path = data_dir.join("web_ui_passcode.hash");
        let existing = std::fs::read_to_string(&hash_path)
            .ok()
            .map(|s| s.trim().to_string())
            .filter(|s| !s.is_empty());
        Self {
            hash_path,
            passcode_hash: RwLock::new(existing),
            sessions: RwLock::new(HashSet::new()),
        }
    }

    pub fn is_enabled(&self) -> bool {
        self.passcode_hash.read().is_some()
    }

    pub fn set_passcode(&self, passcode: Option<&str>) {
        match passcode.map(str::trim).filter(|s| !s.is_empty()) {
            Some(code) => {
                let h = hash_passcode_argon2(code);
                if let Some(parent) = self.hash_path.parent() {
                    let _ = std::fs::create_dir_all(parent);
                }
                let _ = std::fs::write(&self.hash_path, &h);
                enforce_private_file_perms(&self.hash_path);
                *self.passcode_hash.write() = Some(h);
                self.sessions.write().clear();
            }
            None => {
                let _ = std::fs::remove_file(&self.hash_path);
                *self.passcode_hash.write() = None;
                self.sessions.write().clear();
            }
        }
    }

    pub fn verify_and_issue_token(&self, passcode: &str) -> Option<String> {
        let guard = self.passcode_hash.read();
        let expected = guard.as_deref()?;
        if !verify_passcode_hash(passcode, expected) {
            return None;
        }
        drop(guard);
        let token = format!("s3f-{}", Uuid::new_v4().simple());
        self.sessions.write().insert(token.clone());
        Some(token)
    }

    pub fn is_localhost_request(headers: &HeaderMap) -> bool {
        let host = headers
            .get("host")
            .and_then(|v| v.to_str().ok())
            .unwrap_or("")
            .to_ascii_lowercase();
        let host_only = host.split(':').next().unwrap_or("");
        matches!(host_only, "127.0.0.1" | "localhost" | "[::1]" | "::1" | "")
    }

    pub fn is_authorized(&self, headers: &HeaderMap) -> bool {
        if !self.is_enabled() {
            return true;
        }
        if Self::is_localhost_request(headers) {
            return true;
        }
        if let Some(tok) = extract_token(headers) {
            return self.sessions.read().contains(&tok);
        }
        false
    }
}

fn extract_token(headers: &HeaderMap) -> Option<String> {
    if let Some(val) = headers.get("x-s3fly-token").and_then(|v| v.to_str().ok()) {
        let t = val.trim();
        if !t.is_empty() {
            return Some(t.to_string());
        }
    }
    if let Some(cookie_hdr) = headers.get("cookie").and_then(|v| v.to_str().ok()) {
        for part in cookie_hdr.split(';') {
            if let Some((k, v)) = part.trim().split_once('=') {
                if k.trim() == "s3fly_ui_session" && !v.trim().is_empty() {
                    return Some(v.trim().to_string());
                }
            }
        }
    }
    None
}
