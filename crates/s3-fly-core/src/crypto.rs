use crate::error::{Result, S3FlyError};
use aes_gcm::{
    aead::{Aead, KeyInit, Payload},
    Aes256Gcm, Nonce,
};
use base64::{engine::general_purpose::STANDARD as B64, Engine as _};
use chrono::{DateTime, Duration, Utc};
use hmac::{Hmac, Mac};
use md5::{Digest as Md5Digest, Md5};
use percent_encoding::{utf8_percent_encode, AsciiSet, NON_ALPHANUMERIC};
use rand::RngCore;
use sha2::Sha256;
use std::collections::BTreeMap;

type HmacSha256 = Hmac<Sha256>;

/// RFC 3986 unreserved characters (AWS SigV4 URI encoding set).
const AWS_URI_ENCODE_SET: &AsciiSet = &NON_ALPHANUMERIC
    .remove(b'-')
    .remove(b'_')
    .remove(b'.')
    .remove(b'~');

const AWS_PATH_ENCODE_SET: &AsciiSet = &AWS_URI_ENCODE_SET.remove(b'/');

/// Compute hex-encoded 256-bit BLAKE3 digest.
pub fn blake3_hex(data: &[u8]) -> String {
    blake3::hash(data).to_hex().to_string()
}

/// Compute a deterministic BLAKE3 Merkle root over an ordered slice of shard hashes.
pub fn merkle_root(hashes: &[String]) -> String {
    if hashes.is_empty() {
        return blake3_hex(b"");
    }
    let mut level: Vec<[u8; 32]> = hashes
        .iter()
        .map(|h| *blake3::hash(h.as_bytes()).as_bytes())
        .collect();
    while level.len() > 1 {
        let mut next = Vec::with_capacity(level.len().div_ceil(2));
        for pair in level.chunks(2) {
            let mut hasher = blake3::Hasher::new();
            hasher.update(&pair[0]);
            if pair.len() == 2 {
                hasher.update(&pair[1]);
            } else {
                hasher.update(&pair[0]);
            }
            next.push(*hasher.finalize().as_bytes());
        }
        level = next;
    }
    hex::encode(level[0])
}

/// Standard AWS S3 single-part ETag (MD5 hex without surrounding quotes).
pub fn md5_etag(data: &[u8]) -> String {
    let mut hasher = Md5::new();
    hasher.update(data);
    hex::encode(hasher.finalize())
}

/// Standard AWS S3 multipart ETag: `md5(concat(raw_md5_of_parts))-{part_count}`.
pub fn multipart_etag(part_hex_etags: &[String]) -> String {
    let mut hasher = Md5::new();
    for etag in part_hex_etags {
        let clean = etag.trim_matches('"');
        if let Ok(raw) = hex::decode(clean) {
            hasher.update(raw);
        } else {
            hasher.update(clean.as_bytes());
        }
    }
    format!("{}-{}", hex::encode(hasher.finalize()), part_hex_etags.len())
}

pub fn sha256_hex(data: &[u8]) -> String {
    let mut hasher = Sha256::new();
    hasher.update(data);
    hex::encode(hasher.finalize())
}

/// Server-Side Encryption (SSE-S3) master key using AES-256-GCM authenticated encryption.
#[derive(Clone)]
pub struct SseKey {
    key_bytes: [u8; 32],
}

impl SseKey {
    /// Derive a 256-bit AES key from an arbitrary passphrase/cluster secret via BLAKE3 KDF.
    pub fn from_secret(secret: &str) -> Self {
        let derived = blake3::derive_key("s3-fly-sse-s3-aes256gcm-v1", secret.as_bytes());
        Self { key_bytes: derived }
    }

    /// Generate a fresh random 256-bit key.
    pub fn generate() -> Self {
        let mut key_bytes = [0u8; 32];
        rand::thread_rng().fill_bytes(&mut key_bytes);
        Self { key_bytes }
    }

    /// Encrypt plaintext with a unique 96-bit random nonce and AAD (e.g., `bucket/key/version`).
    /// Returns `(ciphertext, base64_nonce)`.
    pub fn encrypt(&self, aad: &[u8], plaintext: &[u8]) -> Result<(Vec<u8>, String)> {
        let cipher = Aes256Gcm::new_from_slice(&self.key_bytes)
            .map_err(|e| S3FlyError::Crypto(e.to_string()))?;
        let mut nonce_bytes = [0u8; 12];
        rand::thread_rng().fill_bytes(&mut nonce_bytes);
        let nonce = Nonce::from_slice(&nonce_bytes);
        let ciphertext = cipher
            .encrypt(
                nonce,
                Payload {
                    msg: plaintext,
                    aad,
                },
            )
            .map_err(|e| S3FlyError::Crypto(format!("AES-256-GCM encrypt failed: {e}")))?;
        Ok((ciphertext, B64.encode(nonce_bytes)))
    }

    /// Decrypt ciphertext using the stored base64 nonce and matching AAD.
    pub fn decrypt(&self, aad: &[u8], ciphertext: &[u8], nonce_b64: &str) -> Result<Vec<u8>> {
        let cipher = Aes256Gcm::new_from_slice(&self.key_bytes)
            .map_err(|e| S3FlyError::Crypto(e.to_string()))?;
        let nonce_raw = B64
            .decode(nonce_b64)
            .map_err(|e| S3FlyError::Crypto(format!("invalid nonce base64: {e}")))?;
        if nonce_raw.len() != 12 {
            return Err(S3FlyError::Crypto("invalid AES-GCM nonce length".to_string()));
        }
        let nonce = Nonce::from_slice(&nonce_raw);
        cipher
            .decrypt(
                nonce,
                Payload {
                    msg: ciphertext,
                    aad,
                },
            )
            .map_err(|e| S3FlyError::Crypto(format!("AES-256-GCM decrypt/auth failed: {e}")))
    }
}

/// Curated 64-word phonetic vocabulary used to generate human-friendly Private Vault recovery phrases.
const VAULT_WORDS: [&str; 64] = [
    "amber", "apex", "aurora", "basalt", "birch", "bloom", "breeze", "cedar",
    "cipher", "clover", "cobalt", "comet", "coral", "cosmos", "crest", "crystal",
    "cypress", "dawn", "delta", "drift", "echo", "ember", "falcon", "fern",
    "flint", "frost", "glacier", "grove", "harbor", "hazel", "honey", "indigo",
    "ivory", "jasper", "kelp", "lagoon", "larch", "laurel", "lotus", "lunar",
    "maple", "meadow", "mesa", "mist", "moss", "nectar", "nebula", "nimbus",
    "obsidian", "onyx", "orchid", "orion", "pearl", "pine", "pollen", "prism",
    "quartz", "river", "saffron", "sage", "solar", "spruce", "velvet", "zephyr",
];

/// Personal Zero-Knowledge Vault Key that never leaves the owner's own devices.
/// Enables Private Vault spaces whose encrypted RS shards are safely backed up across
/// group peers for multi-machine durability while remaining 100% unreadable to other members.
#[derive(Clone)]
pub struct PersonalVaultKey {
    recovery_phrase: String,
    owner_id: String,
    sse_key: SseKey,
}

impl PersonalVaultKey {
    /// Generate a fresh random 8-word recovery phrase (~48 bits of human words + 256-bit KDF).
    pub fn generate() -> Self {
        let mut raw = [0u8; 8];
        rand::thread_rng().fill_bytes(&mut raw);
        let words: Vec<&str> = raw
            .iter()
            .map(|b| VAULT_WORDS[(*b as usize) % VAULT_WORDS.len()])
            .collect();
        Self::from_recovery_phrase(&words.join("-"))
    }

    /// Deterministically reconstruct the Personal Vault Key from a recovery phrase or passphrase.
    pub fn from_recovery_phrase(phrase: &str) -> Self {
        let normalized = phrase
            .trim()
            .to_ascii_lowercase()
            .split_whitespace()
            .collect::<Vec<_>>()
            .join("-");
        let sse_key = SseKey::from_secret(&format!("s3fly-personal-vault-v1::{normalized}"));
        let pub_fp = blake3::derive_key("s3fly-vault-owner-id-v1", normalized.as_bytes());
        let owner_id = format!("vault-{}", hex::encode(&pub_fp[..8]));
        Self {
            recovery_phrase: normalized,
            owner_id,
            sse_key,
        }
    }

    pub fn recovery_phrase(&self) -> &str {
        &self.recovery_phrase
    }

    /// Public non-secret owner fingerprint (`vault-<16hex>`) safe to store in synced group metadata.
    pub fn owner_id(&self) -> &str {
        &self.owner_id
    }

    pub fn sse_key(&self) -> &SseKey {
        &self.sse_key
    }

    /// Encrypt a plaintext object key so peer devices never learn filenames inside a Private Vault.
    pub fn encrypt_key(&self, bucket: &str, key: &str) -> Result<(String, String)> {
        let aad = format!("vault-key:{}:{bucket}", self.owner_id);
        let (ct, nonce) = self.sse_key.encrypt(aad.as_bytes(), key.as_bytes())?;
        Ok((B64.encode(ct), nonce))
    }

    /// Decrypt an encrypted vault filename back to the readable path.
    pub fn decrypt_key(&self, bucket: &str, cipher_b64: &str, nonce_b64: &str) -> Result<String> {
        let aad = format!("vault-key:{}:{bucket}", self.owner_id);
        let raw = B64
            .decode(cipher_b64)
            .map_err(|e| S3FlyError::Crypto(format!("invalid vault key b64: {e}")))?;
        let pt = self.sse_key.decrypt(aad.as_bytes(), &raw, nonce_b64)?;
        String::from_utf8(pt).map_err(|e| S3FlyError::Crypto(format!("vault key utf8: {e}")))
    }

    /// Compute an opaque storage alias safe to expose to untrusted group peers.
    pub fn opaque_key_alias(&self, bucket: &str, key: &str) -> String {
        let mut h = blake3::Hasher::new();
        h.update(b"s3fly-opaque-alias-v1::");
        h.update(self.owner_id.as_bytes());
        h.update(b"::");
        h.update(bucket.as_bytes());
        h.update(b"::");
        h.update(key.as_bytes());
        format!("vault/{}.enc", &h.finalize().to_hex()[..24])
    }
}

/// AWS SigV4 credentials for S3 authentication and presigned URLs.
#[derive(Debug, Clone)]
pub struct SigV4Credentials {
    pub access_key: String,
    pub secret_key: String,
    pub region: String,
}

impl Default for SigV4Credentials {
    fn default() -> Self {
        Self {
            access_key: "s3flyadmin".to_string(),
            secret_key: "s3flysecretkey".to_string(),
            region: "us-east-1".to_string(),
        }
    }
}

fn hmac_sha256(key: &[u8], data: &[u8]) -> Vec<u8> {
    let mut mac = <HmacSha256 as Mac>::new_from_slice(key).expect("HMAC accepts any key length");
    mac.update(data);
    mac.finalize().into_bytes().to_vec()
}

/// Derive AWS SigV4 signing key: `HMAC(HMAC(HMAC(HMAC("AWS4"+secret, date), region), "s3"), "aws4_request")`.
pub fn derive_sigv4_signing_key(secret_key: &str, date_stamp: &str, region: &str) -> Vec<u8> {
    let k_date = hmac_sha256(format!("AWS4{secret_key}").as_bytes(), date_stamp.as_bytes());
    let k_region = hmac_sha256(&k_date, region.as_bytes());
    let k_service = hmac_sha256(&k_region, b"s3");
    hmac_sha256(&k_service, b"aws4_request")
}

/// Generate a standard AWS S3 SigV4 presigned URL (compatible with `curl`, browsers, and AWS SDKs).
pub fn generate_presigned_url(
    endpoint: &str,
    method: &str,
    bucket: &str,
    key: &str,
    creds: &SigV4Credentials,
    expires_secs: u64,
    now: DateTime<Utc>,
) -> String {
    generate_presigned_url_with_params(endpoint, method, bucket, key, creds, expires_secs, now, &[])
}

/// Generate a presigned URL with optional signed S3 query overrides (e.g. `response-content-disposition`).
pub fn generate_presigned_url_with_params(
    endpoint: &str,
    method: &str,
    bucket: &str,
    key: &str,
    creds: &SigV4Credentials,
    expires_secs: u64,
    now: DateTime<Utc>,
    extra_params: &[(&str, &str)],
) -> String {
    let amz_date = now.format("%Y%m%dT%H%M%SZ").to_string();
    let date_stamp = now.format("%Y%m%d").to_string();
    let credential_scope = format!("{date_stamp}/{}/s3/aws4_request", creds.region);
    let credential = format!("{}/{credential_scope}", creds.access_key);

    let host = endpoint
        .trim_start_matches("http://")
        .trim_start_matches("https://")
        .trim_end_matches('/');

    let canonical_uri = format!(
        "/{}/{}",
        utf8_percent_encode(bucket, AWS_URI_ENCODE_SET),
        utf8_percent_encode(key.trim_start_matches('/'), AWS_PATH_ENCODE_SET)
    );

    let mut params = BTreeMap::new();
    for (k, v) in extra_params {
        params.insert((*k).to_string(), (*v).to_string());
    }
    params.insert("X-Amz-Algorithm".to_string(), "AWS4-HMAC-SHA256".to_string());
    params.insert("X-Amz-Credential".to_string(), credential);
    params.insert("X-Amz-Date".to_string(), amz_date.clone());
    params.insert("X-Amz-Expires".to_string(), expires_secs.to_string());
    params.insert("X-Amz-SignedHeaders".to_string(), "host".to_string());

    let canonical_query: String = params
        .iter()
        .map(|(k, v)| {
            format!(
                "{}={}",
                utf8_percent_encode(k, AWS_URI_ENCODE_SET),
                utf8_percent_encode(v, AWS_URI_ENCODE_SET)
            )
        })
        .collect::<Vec<_>>()
        .join("&");

    let canonical_headers = format!("host:{host}\n");
    let canonical_request = format!(
        "{method}\n{canonical_uri}\n{canonical_query}\n{canonical_headers}\nhost\nUNSIGNED-PAYLOAD"
    );

    let string_to_sign = format!(
        "AWS4-HMAC-SHA256\n{amz_date}\n{credential_scope}\n{}",
        sha256_hex(canonical_request.as_bytes())
    );

    let signing_key = derive_sigv4_signing_key(&creds.secret_key, &date_stamp, &creds.region);
    let signature = hex::encode(hmac_sha256(&signing_key, string_to_sign.as_bytes()));

    format!(
        "{}{canonical_uri}?{canonical_query}&X-Amz-Signature={signature}",
        endpoint.trim_end_matches('/')
    )
}

/// Verify an incoming AWS SigV4 presigned query string.
pub fn verify_presigned_query(
    method: &str,
    canonical_uri: &str,
    host: &str,
    query_params: &BTreeMap<String, String>,
    creds: &SigV4Credentials,
    now: DateTime<Utc>,
) -> Result<()> {
    let algo = query_params
        .get("X-Amz-Algorithm")
        .ok_or_else(|| S3FlyError::SignatureDoesNotMatch("missing X-Amz-Algorithm".into()))?;
    if algo != "AWS4-HMAC-SHA256" {
        return Err(S3FlyError::SignatureDoesNotMatch("unsupported algorithm".into()));
    }
    let amz_date = query_params
        .get("X-Amz-Date")
        .ok_or_else(|| S3FlyError::SignatureDoesNotMatch("missing X-Amz-Date".into()))?;
    let expires: i64 = query_params
        .get("X-Amz-Expires")
        .and_then(|s| s.parse().ok())
        .ok_or_else(|| S3FlyError::SignatureDoesNotMatch("invalid X-Amz-Expires".into()))?;
    let provided_sig = query_params
        .get("X-Amz-Signature")
        .ok_or_else(|| S3FlyError::SignatureDoesNotMatch("missing X-Amz-Signature".into()))?;
    let credential = query_params
        .get("X-Amz-Credential")
        .ok_or_else(|| S3FlyError::SignatureDoesNotMatch("missing X-Amz-Credential".into()))?;

    let parts: Vec<&str> = credential.split('/').collect();
    if parts.len() != 5 || parts[0] != creds.access_key {
        return Err(S3FlyError::AccessDenied("invalid access key in presigned URL".into()));
    }
    let date_stamp = parts[1];
    let region = parts[2];

    let signed_time = chrono::NaiveDateTime::parse_from_str(amz_date, "%Y%m%dT%H%M%SZ")
        .map(|dt| dt.and_utc())
        .map_err(|_| S3FlyError::SignatureDoesNotMatch("invalid X-Amz-Date".into()))?;
    if now > signed_time + Duration::seconds(expires) {
        return Err(S3FlyError::AccessDenied("presigned URL has expired".into()));
    }

    let signed_headers = query_params
        .get("X-Amz-SignedHeaders")
        .map(String::as_str)
        .unwrap_or("host");

    let canonical_query: String = query_params
        .iter()
        .filter(|(k, _)| k.as_str() != "X-Amz-Signature")
        .map(|(k, v)| {
            format!(
                "{}={}",
                utf8_percent_encode(k, AWS_URI_ENCODE_SET),
                utf8_percent_encode(v, AWS_URI_ENCODE_SET)
            )
        })
        .collect::<Vec<_>>()
        .join("&");

    let normalized_uri = {
        let decoded = percent_encoding::percent_decode_str(canonical_uri).decode_utf8_lossy();
        utf8_percent_encode(&decoded, AWS_PATH_ENCODE_SET).to_string()
    };

    let canonical_headers = format!("host:{host}\n");
    let canonical_request = format!(
        "{method}\n{normalized_uri}\n{canonical_query}\n{canonical_headers}\n{signed_headers}\nUNSIGNED-PAYLOAD"
    );
    let scope = format!("{date_stamp}/{region}/s3/aws4_request");
    let string_to_sign = format!(
        "AWS4-HMAC-SHA256\n{amz_date}\n{scope}\n{}",
        sha256_hex(canonical_request.as_bytes())
    );
    let signing_key = derive_sigv4_signing_key(&creds.secret_key, date_stamp, region);
    let expected_sig = hex::encode(hmac_sha256(&signing_key, string_to_sign.as_bytes()));

    if &expected_sig != provided_sig {
        return Err(S3FlyError::SignatureDoesNotMatch(
            "presigned URL signature mismatch".into(),
        ));
    }
    Ok(())
}

/// Verify an `Authorization: AWS4-HMAC-SHA256 Credential=..., SignedHeaders=..., Signature=...` header.
pub fn verify_sigv4_header(
    method: &str,
    canonical_uri: &str,
    canonical_query: &str,
    headers: &BTreeMap<String, String>,
    payload_hash: &str,
    auth_header: &str,
    creds: &SigV4Credentials,
) -> Result<()> {
    let rest = auth_header
        .strip_prefix("AWS4-HMAC-SHA256 ")
        .ok_or_else(|| S3FlyError::SignatureDoesNotMatch("unsupported auth scheme".into()))?;

    let mut credential = "";
    let mut signed_headers = "";
    let mut signature = "";
    for part in rest.split(',') {
        let part = part.trim();
        if let Some(v) = part.strip_prefix("Credential=") {
            credential = v;
        } else if let Some(v) = part.strip_prefix("SignedHeaders=") {
            signed_headers = v;
        } else if let Some(v) = part.strip_prefix("Signature=") {
            signature = v;
        }
    }

    let cred_parts: Vec<&str> = credential.split('/').collect();
    if cred_parts.len() != 5 || cred_parts[0] != creds.access_key {
        return Err(S3FlyError::AccessDenied("invalid AWS access key".into()));
    }
    let date_stamp = cred_parts[1];
    let region = cred_parts[2];

    let amz_date = headers
        .get("x-amz-date")
        .ok_or_else(|| S3FlyError::SignatureDoesNotMatch("missing x-amz-date".into()))?;

    let mut canonical_headers = String::new();
    for h_name in signed_headers.split(';') {
        let val = headers.get(h_name).map(String::as_str).unwrap_or("");
        canonical_headers.push_str(h_name);
        canonical_headers.push(':');
        canonical_headers.push_str(val.trim());
        canonical_headers.push('\n');
    }

    let canonical_request = format!(
        "{method}\n{canonical_uri}\n{canonical_query}\n{canonical_headers}\n{signed_headers}\n{payload_hash}"
    );
    let scope = format!("{date_stamp}/{region}/s3/aws4_request");
    let string_to_sign = format!(
        "AWS4-HMAC-SHA256\n{amz_date}\n{scope}\n{}",
        sha256_hex(canonical_request.as_bytes())
    );
    let signing_key = derive_sigv4_signing_key(&creds.secret_key, date_stamp, region);
    let expected = hex::encode(hmac_sha256(&signing_key, string_to_sign.as_bytes()));

    if expected != signature {
        return Err(S3FlyError::SignatureDoesNotMatch(
            "SigV4 header signature mismatch".into(),
        ));
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn sse_aes256_gcm_roundtrip_and_aad_binding() {
        let key = SseKey::from_secret("hive-master-secret");
        let aad = b"my-bucket/secret.txt/v1";
        let plaintext = b"ultra-durable encrypted bytes";
        let (ct, nonce) = key.encrypt(aad, plaintext).unwrap();
        assert_ne!(ct, plaintext);
        let pt = key.decrypt(aad, &ct, &nonce).unwrap();
        assert_eq!(pt, plaintext);
        // Wrong AAD must fail authentication
        assert!(key.decrypt(b"other-bucket/secret.txt/v1", &ct, &nonce).is_err());
    }

    #[test]
    fn presigned_url_generation_and_verification() {
        let creds = SigV4Credentials::default();
        let now = Utc::now();
        let url = generate_presigned_url(
            "http://127.0.0.1:9000",
            "GET",
            "photos",
            "hive/bee.png",
            &creds,
            300,
            now,
        );
        let (_, query) = url.split_once('?').unwrap();
        let mut params = BTreeMap::new();
        for pair in query.split('&') {
            let (k, v) = pair.split_once('=').unwrap();
            params.insert(
                percent_encoding::percent_decode_str(k).decode_utf8().unwrap().to_string(),
                percent_encoding::percent_decode_str(v).decode_utf8().unwrap().to_string(),
            );
        }
        verify_presigned_query("GET", "/photos/hive/bee.png", "127.0.0.1:9000", &params, &creds, now)
            .unwrap();
        // Expired check fails
        assert!(verify_presigned_query(
            "GET",
            "/photos/hive/bee.png",
            "127.0.0.1:9000",
            &params,
            &creds,
            now + Duration::seconds(600),
        )
        .is_err());

        // Download attachment presigned link with spaces & parens in filename verifies cleanly!
        let dl_url = generate_presigned_url_with_params(
            "http://127.0.0.1:9000",
            "GET",
            "photos",
            "Screenshot (1) test.png",
            &creds,
            300,
            now,
            &[(
                "response-content-disposition",
                "attachment; filename=\"Screenshot (1) test.png\"",
            )],
        );
        let (_, q2) = dl_url.split_once('?').unwrap();
        let mut p2 = BTreeMap::new();
        for pair in q2.split('&') {
            let (k, v) = pair.split_once('=').unwrap();
            p2.insert(
                percent_encoding::percent_decode_str(k).decode_utf8().unwrap().to_string(),
                percent_encoding::percent_decode_str(v).decode_utf8().unwrap().to_string(),
            );
        }
        verify_presigned_query(
            "GET",
            "/photos/Screenshot%20(1)%20test.png",
            "127.0.0.1:9000",
            &p2,
            &creds,
            now,
        )
        .unwrap();
    }
}
