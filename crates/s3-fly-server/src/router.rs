use crate::xml;
use axum::body::Bytes;
use axum::extract::{DefaultBodyLimit, Path, Query, State};
use axum::http::{HeaderMap, HeaderName, HeaderValue, Method, StatusCode, Uri};
use axum::response::{IntoResponse, Response};
use axum::routing::{any, get, post, put};
use axum::{Json, Router};
use chrono::Utc;
use percent_encoding::percent_decode_str;
use s3_fly_core::crypto::{generate_presigned_url, verify_presigned_query};
use s3_fly_core::{EncryptionConfig, S3FlyError, VersioningState};
use s3_fly_swarm::{GossipMessage, HiveOrganism, TorrentHandshakeReq, TorrentSyncMsg};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use std::sync::Arc;
use tower_http::cors::{Any, CorsLayer};
use uuid::Uuid;

#[derive(Clone)]
pub struct AppState {
    pub hive: Arc<HiveOrganism>,
    pub endpoint_url: String,
}

pub fn build_router(hive: Arc<HiveOrganism>, endpoint_url: String) -> Router {
    let state = AppState { hive, endpoint_url };

    let cors = CorsLayer::new()
        .allow_origin(Any)
        .allow_methods(Any)
        .allow_headers(Any);

    Router::new()
        // Organism Control & Telemetry API (JSON)
        .route("/_fly/status", get(fly_status))
        .route("/_fly/nodes", get(fly_nodes))
        .route("/_fly/nodes/join", post(fly_join_node))
        .route("/_fly/nodes/{id}/kill", post(fly_kill_node))
        .route("/_fly/nodes/{id}/revive", post(fly_revive_node))
        .route("/_fly/chaos/corrupt", post(fly_corrupt_shard))
        .route("/_fly/heal", post(fly_heal))
        .route("/_fly/cortex", get(fly_cortex))
        .route("/_fly/cortex/evolve", post(fly_cortex_evolve))
        .route("/_fly/immune", get(fly_immune))
        .route("/_fly/events", get(fly_events))
        .route("/_fly/presign", get(fly_presign))
        // BitTorrent-Style Swarm Group APIs
        .route("/_fly/groups", get(fly_list_groups).post(fly_create_group))
        .route("/_fly/groups/join", post(fly_join_group))
        .route("/_fly/groups/{id}/torrent", get(fly_inspect_group_torrent))
        .route("/_fly/groups/{id}/sync", post(fly_sync_group))
        .route("/_fly/groups/{id}/devices", post(fly_add_group_device))
        // Peer-to-Peer Swarm Mesh & BitTorrent Piece RPC
        .route("/_peer/ping", get(peer_ping))
        .route("/_peer/shard/{hash}", put(peer_put_shard).get(peer_get_shard))
        .route("/_peer/gossip", post(peer_gossip))
        .route("/_peer/torrent/handshake", post(peer_torrent_handshake))
        .route("/_peer/torrent/sync", post(peer_torrent_sync))
        .route("/_peer/torrent/piece/{hash}", get(peer_torrent_piece))
        // Full AWS S3 REST XML API
        .route("/", get(s3_list_buckets))
        .route("/{bucket}", any(s3_bucket_dispatch))
        .route("/{bucket}/", any(s3_bucket_dispatch))
        .route("/{bucket}/{*key}", any(s3_object_dispatch))
        .layer(DefaultBodyLimit::max(2 * 1024 * 1024 * 1024))
        .layer(cors)
        .with_state(state)
}

// =============================================================================
// Error & Response Helpers
// =============================================================================

fn s3_err_response(err: S3FlyError, resource: &str) -> Response {
    let req_id = Uuid::new_v4().to_string();
    let status = StatusCode::from_u16(err.status_code()).unwrap_or(StatusCode::INTERNAL_SERVER_ERROR);
    let body = xml::error_xml(err.s3_code(), &err.to_string(), resource, &req_id);
    (
        status,
        [
            ("content-type", "application/xml"),
            ("x-amz-request-id", req_id.as_str()),
        ],
        body,
    )
        .into_response()
}

fn xml_ok(body: String) -> Response {
    (
        StatusCode::OK,
        [
            ("content-type", "application/xml"),
            ("server", "S3-Fly/0.1 (Bio-Distributed Rust)"),
        ],
        body,
    )
        .into_response()
}

fn parse_query_map(uri: &Uri) -> BTreeMap<String, String> {
    let mut map = BTreeMap::new();
    if let Some(q) = uri.query() {
        for pair in q.split('&') {
            if pair.is_empty() {
                continue;
            }
            if let Some((k, v)) = pair.split_once('=') {
                let kd = percent_decode_str(k).decode_utf8_lossy().to_string();
                let vd = percent_decode_str(v).decode_utf8_lossy().to_string();
                map.insert(kd, vd);
            } else {
                let kd = percent_decode_str(pair).decode_utf8_lossy().to_string();
                map.insert(kd, String::new());
            }
        }
    }
    map
}

fn client_key_from_headers(headers: &HeaderMap) -> String {
    headers
        .get("x-forwarded-for")
        .or_else(|| headers.get("x-fly-client"))
        .and_then(|v| v.to_str().ok())
        .unwrap_or("default-client")
        .to_string()
}

fn check_immune_and_presign(
    state: &AppState,
    method: &Method,
    uri: &Uri,
    headers: &HeaderMap,
    query: &BTreeMap<String, String>,
) -> std::result::Result<(), Response> {
    let client = client_key_from_headers(headers);
    if let Err(wait_ms) = state.hive.immune.check_rate_limit(&client) {
        return Err(s3_err_response(
            S3FlyError::SlowDown(format!("retry after {wait_ms}ms")),
            uri.path(),
        ));
    }

    if query.contains_key("X-Amz-Algorithm") {
        let host = headers
            .get("host")
            .and_then(|v| v.to_str().ok())
            .unwrap_or(&state.hive.bind_addr);
        if let Err(e) = verify_presigned_query(
            method.as_str(),
            uri.path(),
            host,
            query,
            &state.hive.creds,
            Utc::now(),
        ) {
            return Err(s3_err_response(e, uri.path()));
        }
    }
    Ok(())
}

// =============================================================================
// AWS S3 Service & Bucket Endpoints
// =============================================================================

async fn s3_list_buckets(
    State(state): State<AppState>,
    headers: HeaderMap,
    uri: Uri,
) -> Response {
    let query = parse_query_map(&uri);
    if let Err(resp) = check_immune_and_presign(&state, &Method::GET, &uri, &headers, &query) {
        return resp;
    }
    let buckets = state.hive.list_buckets();
    xml_ok(xml::list_buckets_xml(&buckets, &state.hive.local_node_id))
}

async fn s3_bucket_dispatch(
    State(state): State<AppState>,
    method: Method,
    Path(bucket): Path<String>,
    uri: Uri,
    headers: HeaderMap,
    body: Bytes,
) -> Response {
    let query = parse_query_map(&uri);
    if let Err(resp) = check_immune_and_presign(&state, &method, &uri, &headers, &query) {
        return resp;
    }
    let resource = format!("/{bucket}");

    // Sub-resources: versioning, encryption, lifecycle, tagging, policy, cors, versions, uploads, delete
    if query.contains_key("versioning") {
        return match method {
            Method::GET => match state.hive.get_bucket(&bucket) {
                Ok(cfg) => xml_ok(xml::versioning_xml(cfg.versioning)),
                Err(e) => s3_err_response(e, &resource),
            },
            Method::PUT => {
                let text = String::from_utf8_lossy(&body);
                let status = xml::extract_tag_values(&text, "Status")
                    .into_iter()
                    .next()
                    .unwrap_or_default();
                let v = match status.as_str() {
                    "Enabled" => VersioningState::Enabled,
                    "Suspended" => VersioningState::Suspended,
                    _ => VersioningState::Disabled,
                };
                match state.hive.set_bucket_versioning(&bucket, v) {
                    Ok(()) => StatusCode::OK.into_response(),
                    Err(e) => s3_err_response(e, &resource),
                }
            }
            _ => StatusCode::METHOD_NOT_ALLOWED.into_response(),
        };
    }

    if query.contains_key("encryption") {
        return match method {
            Method::GET => match state.hive.get_bucket(&bucket) {
                Ok(cfg) => xml_ok(xml::encryption_xml(
                    cfg.encryption.enabled,
                    &cfg.encryption.algorithm,
                )),
                Err(e) => s3_err_response(e, &resource),
            },
            Method::PUT => {
                let text = String::from_utf8_lossy(&body);
                let algo = xml::extract_tag_values(&text, "SSEAlgorithm")
                    .into_iter()
                    .next()
                    .unwrap_or_else(|| "AES256".to_string());
                match state.hive.set_bucket_encryption(
                    &bucket,
                    EncryptionConfig {
                        enabled: true,
                        algorithm: algo,
                    },
                ) {
                    Ok(()) => StatusCode::OK.into_response(),
                    Err(e) => s3_err_response(e, &resource),
                }
            }
            Method::DELETE => match state.hive.set_bucket_encryption(
                &bucket,
                EncryptionConfig {
                    enabled: false,
                    algorithm: "NONE".to_string(),
                },
            ) {
                Ok(()) => StatusCode::NO_CONTENT.into_response(),
                Err(e) => s3_err_response(e, &resource),
            },
            _ => StatusCode::METHOD_NOT_ALLOWED.into_response(),
        };
    }

    if query.contains_key("lifecycle") {
        return match method {
            Method::GET => match state.hive.get_bucket(&bucket) {
                Ok(cfg) => xml_ok(xml::lifecycle_xml(&cfg.lifecycle_rules)),
                Err(e) => s3_err_response(e, &resource),
            },
            Method::PUT => {
                let rules = xml::parse_lifecycle_xml(&String::from_utf8_lossy(&body));
                match state.hive.set_bucket_lifecycle(&bucket, rules) {
                    Ok(()) => StatusCode::OK.into_response(),
                    Err(e) => s3_err_response(e, &resource),
                }
            }
            Method::DELETE => match state.hive.set_bucket_lifecycle(&bucket, Vec::new()) {
                Ok(()) => StatusCode::NO_CONTENT.into_response(),
                Err(e) => s3_err_response(e, &resource),
            },
            _ => StatusCode::METHOD_NOT_ALLOWED.into_response(),
        };
    }

    if query.contains_key("tagging") {
        return match method {
            Method::GET => match state.hive.get_bucket(&bucket) {
                Ok(cfg) => xml_ok(xml::tagging_xml(&cfg.tags)),
                Err(e) => s3_err_response(e, &resource),
            },
            Method::PUT => {
                let tags = xml::parse_tags_xml(&String::from_utf8_lossy(&body));
                match state.hive.set_bucket_tags(&bucket, tags) {
                    Ok(()) => StatusCode::NO_CONTENT.into_response(),
                    Err(e) => s3_err_response(e, &resource),
                }
            }
            Method::DELETE => match state.hive.set_bucket_tags(&bucket, BTreeMap::new()) {
                Ok(()) => StatusCode::NO_CONTENT.into_response(),
                Err(e) => s3_err_response(e, &resource),
            },
            _ => StatusCode::METHOD_NOT_ALLOWED.into_response(),
        };
    }

    if query.contains_key("policy") {
        return match method {
            Method::GET => match state.hive.get_bucket(&bucket) {
                Ok(cfg) => match cfg.policy_json {
                    Some(pol) => (StatusCode::OK, [("content-type", "application/json")], pol)
                        .into_response(),
                    None => s3_err_response(
                        S3FlyError::NoSuchKey("bucket policy not found".into()),
                        &resource,
                    ),
                },
                Err(e) => s3_err_response(e, &resource),
            },
            Method::PUT => {
                let pol = String::from_utf8_lossy(&body).to_string();
                match state.hive.set_bucket_policy(&bucket, Some(pol)) {
                    Ok(()) => StatusCode::NO_CONTENT.into_response(),
                    Err(e) => s3_err_response(e, &resource),
                }
            }
            Method::DELETE => match state.hive.set_bucket_policy(&bucket, None) {
                Ok(()) => StatusCode::NO_CONTENT.into_response(),
                Err(e) => s3_err_response(e, &resource),
            },
            _ => StatusCode::METHOD_NOT_ALLOWED.into_response(),
        };
    }

    if query.contains_key("cors") {
        return match method {
            Method::GET => match state.hive.get_bucket(&bucket) {
                Ok(cfg) => xml_ok(xml::cors_xml(&cfg.cors_rules)),
                Err(e) => s3_err_response(e, &resource),
            },
            Method::PUT => {
                let rules = xml::parse_cors_xml(&String::from_utf8_lossy(&body));
                match state.hive.set_bucket_cors(&bucket, rules) {
                    Ok(()) => StatusCode::OK.into_response(),
                    Err(e) => s3_err_response(e, &resource),
                }
            }
            Method::DELETE => match state.hive.set_bucket_cors(&bucket, Vec::new()) {
                Ok(()) => StatusCode::NO_CONTENT.into_response(),
                Err(e) => s3_err_response(e, &resource),
            },
            _ => StatusCode::METHOD_NOT_ALLOWED.into_response(),
        };
    }

    if query.contains_key("versions") && method == Method::GET {
        let prefix = query.get("prefix").map(String::as_str).unwrap_or("");
        return match state.hive.list_object_versions(&bucket, prefix) {
            Ok(versions) => xml_ok(xml::list_versions_xml(&bucket, prefix, &versions)),
            Err(e) => s3_err_response(e, &resource),
        };
    }

    if query.contains_key("uploads") && method == Method::GET {
        return match state.hive.list_multipart_uploads(&bucket) {
            Ok(uploads) => xml_ok(xml::list_multipart_uploads_xml(&bucket, &uploads)),
            Err(e) => s3_err_response(e, &resource),
        };
    }

    if query.contains_key("delete") && method == Method::POST {
        let keys = xml::extract_tag_values(&String::from_utf8_lossy(&body), "Key");
        let client = client_key_from_headers(&headers);
        let mut deleted = Vec::new();
        for key in keys {
            if state.hive.delete_object(&bucket, &key, None, &client).is_ok() {
                deleted.push(key);
            }
        }
        return xml_ok(xml::batch_delete_xml(&deleted));
    }

    // Standard bucket lifecycle operations
    match method {
        Method::PUT => match state.hive.create_bucket(&bucket) {
            Ok(_) => (StatusCode::OK, [("location", resource.as_str())]).into_response(),
            Err(e) => s3_err_response(e, &resource),
        },
        Method::DELETE => match state.hive.delete_bucket(&bucket) {
            Ok(()) => StatusCode::NO_CONTENT.into_response(),
            Err(e) => s3_err_response(e, &resource),
        },
        Method::HEAD => match state.hive.get_bucket(&bucket) {
            Ok(cfg) => (
                StatusCode::OK,
                [
                    ("x-amz-bucket-region", cfg.region.as_str()),
                    ("x-fly-erasure-profile", cfg.erasure_profile.label().as_str()),
                ],
            )
                .into_response(),
            Err(e) => s3_err_response(e, &resource),
        },
        Method::GET => {
            let prefix = query.get("prefix").map(String::as_str).unwrap_or("");
            let delimiter = query.get("delimiter").map(String::as_str);
            let max_keys = query
                .get("max-keys")
                .and_then(|s| s.parse::<usize>().ok())
                .unwrap_or(1000);
            let token = query
                .get("continuation-token")
                .or_else(|| query.get("marker"))
                .map(String::as_str);
            match state
                .hive
                .list_objects_v2(&bucket, prefix, delimiter, max_keys, token)
            {
                Ok(res) => xml_ok(xml::list_objects_v2_xml(&res)),
                Err(e) => s3_err_response(e, &resource),
            }
        }
        _ => StatusCode::METHOD_NOT_ALLOWED.into_response(),
    }
}

// =============================================================================
// AWS S3 Object & Multipart Endpoints
// =============================================================================

async fn s3_object_dispatch(
    State(state): State<AppState>,
    method: Method,
    Path((bucket, key)): Path<(String, String)>,
    uri: Uri,
    headers: HeaderMap,
    body: Bytes,
) -> Response {
    let query = parse_query_map(&uri);
    if let Err(resp) = check_immune_and_presign(&state, &method, &uri, &headers, &query) {
        return resp;
    }
    let resource = format!("/{bucket}/{key}");
    let version_id = query.get("versionId").map(String::as_str);

    // Object Tagging sub-resource
    if query.contains_key("tagging") {
        return match method {
            Method::GET => match state.hive.head_object(&bucket, &key, version_id) {
                Ok(meta) => xml_ok(xml::tagging_xml(&meta.tags)),
                Err(e) => s3_err_response(e, &resource),
            },
            Method::PUT => {
                let tags = xml::parse_tags_xml(&String::from_utf8_lossy(&body));
                match state.hive.set_object_tags(&bucket, &key, version_id, tags) {
                    Ok(()) => StatusCode::OK.into_response(),
                    Err(e) => s3_err_response(e, &resource),
                }
            }
            Method::DELETE => match state
                .hive
                .set_object_tags(&bucket, &key, version_id, BTreeMap::new())
            {
                Ok(()) => StatusCode::NO_CONTENT.into_response(),
                Err(e) => s3_err_response(e, &resource),
            },
            _ => StatusCode::METHOD_NOT_ALLOWED.into_response(),
        };
    }

    // Multipart upload initiation: POST /{bucket}/{key}?uploads
    if query.contains_key("uploads") && method == Method::POST {
        let ct = headers
            .get("content-type")
            .and_then(|v| v.to_str().ok())
            .unwrap_or("application/octet-stream")
            .to_string();
        let user_meta = extract_user_metadata(&headers);
        return match state
            .hive
            .create_multipart_upload(&bucket, &key, ct, user_meta)
        {
            Ok(up) => xml_ok(xml::initiate_multipart_xml(&up)),
            Err(e) => s3_err_response(e, &resource),
        };
    }

    // Multipart operations keyed by ?uploadId=...
    if let Some(upload_id) = query.get("uploadId") {
        return match method {
            Method::PUT => {
                let Some(part_num) = query.get("partNumber").and_then(|p| p.parse::<u32>().ok()) else {
                    return s3_err_response(
                        S3FlyError::InvalidPart("missing partNumber".into()),
                        &resource,
                    );
                };
                match state.hive.upload_part(upload_id, part_num, &body) {
                    Ok(part) => (
                        StatusCode::OK,
                        [("etag", format!("\"{}\"", part.etag))],
                    )
                        .into_response(),
                    Err(e) => s3_err_response(e, &resource),
                }
            }
            Method::POST => {
                let parts = xml::parse_complete_parts_xml(&String::from_utf8_lossy(&body));
                match state.hive.complete_multipart_upload(upload_id, &parts).await {
                    Ok(meta) => {
                        let loc = format!("{}/{}/{}", state.endpoint_url, meta.bucket, meta.key);
                        xml_ok(xml::complete_multipart_xml(&meta, &loc))
                    }
                    Err(e) => s3_err_response(e, &resource),
                }
            }
            Method::DELETE => match state.hive.abort_multipart_upload(upload_id) {
                Ok(()) => StatusCode::NO_CONTENT.into_response(),
                Err(e) => s3_err_response(e, &resource),
            },
            Method::GET => match state.hive.get_multipart_upload(upload_id) {
                Ok(up) => xml_ok(xml::list_parts_xml(&up)),
                Err(e) => s3_err_response(e, &resource),
            },
            _ => StatusCode::METHOD_NOT_ALLOWED.into_response(),
        };
    }

    match method {
        Method::PUT => {
            // CopyObject when x-amz-copy-source header is present
            if let Some(copy_src) = headers.get("x-amz-copy-source").and_then(|v| v.to_str().ok()) {
                let decoded = percent_decode_str(copy_src).decode_utf8_lossy();
                let trimmed = decoded.trim_start_matches('/');
                let Some((src_b, src_k)) = trimmed.split_once('/') else {
                    return s3_err_response(
                        S3FlyError::InvalidArgument("invalid x-amz-copy-source".into()),
                        &resource,
                    );
                };
                return match state.hive.copy_object(src_b, src_k, &bucket, &key).await {
                    Ok(meta) => xml_ok(xml::copy_object_xml(&meta)),
                    Err(e) => s3_err_response(e, &resource),
                };
            }

            let ct = headers
                .get("content-type")
                .and_then(|v| v.to_str().ok())
                .unwrap_or("application/octet-stream")
                .to_string();
            let user_meta = extract_user_metadata(&headers);
            match state
                .hive
                .put_object(&bucket, &key, body, ct, user_meta, None)
                .await
            {
                Ok(meta) => {
                    let mut resp_headers = HeaderMap::new();
                    insert_header(&mut resp_headers, "etag", &format!("\"{}\"", meta.etag));
                    insert_header(&mut resp_headers, "x-amz-version-id", &meta.version_id);
                    insert_header(
                        &mut resp_headers,
                        "x-fly-erasure-profile",
                        &meta.erasure_profile.label(),
                    );
                    insert_header(&mut resp_headers, "x-fly-blake3-root", &meta.blake3_root);
                    if meta.encrypted {
                        insert_header(&mut resp_headers, "x-amz-server-side-encryption", "AES256");
                    }
                    (StatusCode::OK, resp_headers).into_response()
                }
                Err(e) => s3_err_response(e, &resource),
            }
        }

        Method::GET => match state.hive.get_object(&bucket, &key, version_id).await {
            Ok((meta, bytes)) => {
                // Conditional headers: If-None-Match / If-Match
                let quoted_etag = format!("\"{}\"", meta.etag);
                if let Some(inm) = headers.get("if-none-match").and_then(|v| v.to_str().ok()) {
                    if inm.trim_matches('"') == meta.etag {
                        return (StatusCode::NOT_MODIFIED, [("etag", quoted_etag)]).into_response();
                    }
                }
                if let Some(im) = headers.get("if-match").and_then(|v| v.to_str().ok()) {
                    if im.trim_matches('"') != meta.etag {
                        return s3_err_response(
                            S3FlyError::PreconditionFailed("ETag mismatch".into()),
                            &resource,
                        );
                    }
                }

                let mut resp_headers = build_object_headers(&meta);
                if let Some(disp) = query.get("response-content-disposition") {
                    insert_header(&mut resp_headers, "content-disposition", disp);
                } else if query.contains_key("download") {
                    let fname = key.rsplit('/').next().unwrap_or(&key);
                    insert_header(
                        &mut resp_headers,
                        "content-disposition",
                        &format!("attachment; filename=\"{fname}\""),
                    );
                }

                // HTTP Range Request support (206 Partial Content)
                if let Some(range_hdr) = headers.get("range").and_then(|v| v.to_str().ok()) {
                    match parse_byte_range(range_hdr, bytes.len()) {
                        Ok((start, end)) => {
                            let slice = bytes.slice(start..=end);
                            insert_header(
                                &mut resp_headers,
                                "content-range",
                                &format!("bytes {start}-{end}/{}", bytes.len()),
                            );
                            insert_header(
                                &mut resp_headers,
                                "content-length",
                                &slice.len().to_string(),
                            );
                            return (StatusCode::PARTIAL_CONTENT, resp_headers, slice)
                                .into_response();
                        }
                        Err(e) => return s3_err_response(e, &resource),
                    }
                }

                insert_header(&mut resp_headers, "content-length", &bytes.len().to_string());
                (StatusCode::OK, resp_headers, bytes).into_response()
            }
            Err(e) => s3_err_response(e, &resource),
        },

        Method::HEAD => match state.hive.head_object(&bucket, &key, version_id) {
            Ok(meta) => {
                let mut resp_headers = build_object_headers(&meta);
                if let Some(disp) = query.get("response-content-disposition") {
                    insert_header(&mut resp_headers, "content-disposition", disp);
                } else if query.contains_key("download") {
                    let fname = key.rsplit('/').next().unwrap_or(&key);
                    insert_header(
                        &mut resp_headers,
                        "content-disposition",
                        &format!("attachment; filename=\"{fname}\""),
                    );
                }
                insert_header(&mut resp_headers, "content-length", &meta.size.to_string());
                (StatusCode::OK, resp_headers).into_response()
            }
            Err(e) => s3_err_response(e, &resource),
        },

        Method::DELETE => {
            let client = client_key_from_headers(&headers);
            match state.hive.delete_object(&bucket, &key, version_id, &client) {
                Ok((is_dm, vid)) => {
                    let mut resp_headers = HeaderMap::new();
                    if is_dm {
                        insert_header(&mut resp_headers, "x-amz-delete-marker", "true");
                    }
                    if let Some(v) = vid {
                        insert_header(&mut resp_headers, "x-amz-version-id", &v);
                    }
                    (StatusCode::NO_CONTENT, resp_headers).into_response()
                }
                Err(e) => s3_err_response(e, &resource),
            }
        }

        _ => StatusCode::METHOD_NOT_ALLOWED.into_response(),
    }
}

fn extract_user_metadata(headers: &HeaderMap) -> BTreeMap<String, String> {
    let mut map = BTreeMap::new();
    for (k, v) in headers {
        let name = k.as_str().to_ascii_lowercase();
        if let Some(meta_k) = name.strip_prefix("x-amz-meta-") {
            if let Ok(val) = v.to_str() {
                map.insert(meta_k.to_string(), val.to_string());
            }
        }
    }
    map
}

fn build_object_headers(meta: &s3_fly_core::ObjectMetadata) -> HeaderMap {
    let mut h = HeaderMap::new();
    insert_header(&mut h, "content-type", &meta.content_type);
    insert_header(&mut h, "etag", &format!("\"{}\"", meta.etag));
    insert_header(&mut h, "accept-ranges", "bytes");
    insert_header(
        &mut h,
        "last-modified",
        &meta.created_at.format("%a, %d %b %Y %H:%M:%S GMT").to_string(),
    );
    insert_header(&mut h, "x-amz-version-id", &meta.version_id);
    insert_header(&mut h, "x-amz-storage-class", &meta.storage_class);
    insert_header(&mut h, "x-fly-erasure-profile", &meta.erasure_profile.label());
    insert_header(&mut h, "x-fly-blake3-root", &meta.blake3_root);
    if meta.encrypted {
        insert_header(&mut h, "x-amz-server-side-encryption", "AES256");
    }
    for (k, v) in &meta.user_metadata {
        insert_header(&mut h, &format!("x-amz-meta-{k}"), v);
    }
    h
}

fn insert_header(map: &mut HeaderMap, name: &str, value: &str) {
    if let (Ok(hn), Ok(hv)) = (
        HeaderName::from_bytes(name.as_bytes()),
        HeaderValue::from_str(value),
    ) {
        map.insert(hn, hv);
    }
}

fn parse_byte_range(header: &str, total_len: usize) -> s3_fly_core::Result<(usize, usize)> {
    if total_len == 0 {
        return Err(S3FlyError::InvalidRange("empty object".into()));
    }
    let spec = header
        .strip_prefix("bytes=")
        .ok_or_else(|| S3FlyError::InvalidRange(header.into()))?;
    let (start_s, end_s) = spec
        .split_once('-')
        .ok_or_else(|| S3FlyError::InvalidRange(header.into()))?;

    let (start, end) = if start_s.is_empty() {
        let suffix: usize = end_s
            .parse()
            .map_err(|_| S3FlyError::InvalidRange(header.into()))?;
        if suffix == 0 {
            return Err(S3FlyError::InvalidRange(header.into()));
        }
        (total_len.saturating_sub(suffix), total_len - 1)
    } else {
        let start: usize = start_s
            .parse()
            .map_err(|_| S3FlyError::InvalidRange(header.into()))?;
        let end = if end_s.is_empty() {
            total_len - 1
        } else {
            end_s
                .parse::<usize>()
                .map_err(|_| S3FlyError::InvalidRange(header.into()))?
                .min(total_len - 1)
        };
        (start, end)
    };

    if start > end || start >= total_len {
        return Err(S3FlyError::InvalidRange(header.into()));
    }
    Ok((start, end))
}

// =============================================================================
// Organism Control & Telemetry JSON API (/_fly/*)
// =============================================================================

async fn fly_status(State(state): State<AppState>) -> impl IntoResponse {
    Json(state.hive.organism_status())
}

async fn fly_nodes(State(state): State<AppState>) -> impl IntoResponse {
    Json(state.hive.list_nodes())
}

#[derive(Deserialize)]
struct JoinNodeReq {
    id: String,
    addr: Option<String>,
    zone: Option<String>,
    #[serde(default)]
    virtual_host: bool,
}

async fn fly_join_node(
    State(state): State<AppState>,
    Json(req): Json<JoinNodeReq>,
) -> Response {
    let zone = req.zone.unwrap_or_else(|| "az-alpha".to_string());
    if req.virtual_host || req.addr.is_none() {
        match state.hive.add_virtual_host(&req.id, &zone) {
            Ok(info) => (StatusCode::OK, Json(info)).into_response(),
            Err(e) => s3_err_response(e, "/_fly/nodes/join"),
        }
    } else {
        let info = state
            .hive
            .join_remote_peer(&req.id, req.addr.as_deref().unwrap_or(""), &zone);
        (StatusCode::OK, Json(info)).into_response()
    }
}

async fn fly_kill_node(State(state): State<AppState>, Path(id): Path<String>) -> Response {
    match state.hive.kill_node(&id) {
        Ok(info) => (StatusCode::OK, Json(info)).into_response(),
        Err(e) => s3_err_response(e, "/_fly/nodes/kill"),
    }
}

async fn fly_revive_node(State(state): State<AppState>, Path(id): Path<String>) -> Response {
    match state.hive.revive_node(&id) {
        Ok(info) => (StatusCode::OK, Json(info)).into_response(),
        Err(e) => s3_err_response(e, "/_fly/nodes/revive"),
    }
}

async fn fly_corrupt_shard(State(state): State<AppState>) -> Response {
    match state.hive.inject_bit_rot() {
        Ok(res) => (StatusCode::OK, Json(res)).into_response(),
        Err(e) => s3_err_response(e, "/_fly/chaos/corrupt"),
    }
}

async fn fly_heal(State(state): State<AppState>) -> Response {
    match state.hive.heal_swarm().await {
        Ok(rep) => (StatusCode::OK, Json(rep)).into_response(),
        Err(e) => s3_err_response(e, "/_fly/heal"),
    }
}

async fn fly_cortex(State(state): State<AppState>) -> impl IntoResponse {
    Json(state.hive.cortex.status())
}

async fn fly_cortex_evolve(State(state): State<AppState>) -> impl IntoResponse {
    Json(state.hive.evolve_cortex())
}

async fn fly_immune(State(state): State<AppState>) -> impl IntoResponse {
    Json(state.hive.immune.status())
}

async fn fly_events(State(state): State<AppState>) -> impl IntoResponse {
    Json(state.hive.recent_events())
}

#[derive(Deserialize)]
struct PresignQuery {
    bucket: String,
    key: String,
    method: Option<String>,
    expires: Option<u64>,
}

#[derive(Serialize)]
struct PresignResp {
    url: String,
    expires_secs: u64,
}

async fn fly_presign(
    State(state): State<AppState>,
    Query(q): Query<PresignQuery>,
) -> impl IntoResponse {
    let expires = q.expires.unwrap_or(300).clamp(10, 604800);
    let method = q.method.unwrap_or_else(|| "GET".to_string());
    let url = generate_presigned_url(
        &state.endpoint_url,
        &method,
        &q.bucket,
        &q.key,
        &state.hive.creds,
        expires,
        Utc::now(),
    );
    Json(PresignResp {
        url,
        expires_secs: expires,
    })
}

// =============================================================================
// Peer-to-Peer Swarm Mesh RPC (/_peer/*)
// =============================================================================

async fn peer_ping(State(state): State<AppState>) -> impl IntoResponse {
    (StatusCode::OK, state.hive.local_node_id.clone())
}

#[derive(Deserialize)]
struct ShardPutQuery {
    heal: Option<u8>,
}

async fn peer_put_shard(
    State(state): State<AppState>,
    Path(hash): Path<String>,
    Query(q): Query<ShardPutQuery>,
    body: Bytes,
) -> Response {
    let Some(store) = state.hive.local_shard_store() else {
        return StatusCode::INTERNAL_SERVER_ERROR.into_response();
    };
    let res = if q.heal.unwrap_or(0) == 1 {
        store.overwrite_healed_shard(&hash, &body)
    } else {
        store.put_shard(&hash, &body)
    };
    match res {
        Ok(()) => StatusCode::OK.into_response(),
        Err(e) => s3_err_response(e, "/_peer/shard"),
    }
}

async fn peer_get_shard(State(state): State<AppState>, Path(hash): Path<String>) -> Response {
    let Some(store) = state.hive.local_shard_store() else {
        return StatusCode::INTERNAL_SERVER_ERROR.into_response();
    };
    match store.get_shard_raw(&hash) {
        Ok(Some(bytes)) => (StatusCode::OK, Bytes::from(bytes)).into_response(),
        Ok(None) => StatusCode::NOT_FOUND.into_response(),
        Err(e) => s3_err_response(e, "/_peer/shard"),
    }
}

async fn peer_gossip(
    State(state): State<AppState>,
    Json(incoming): Json<GossipMessage>,
) -> impl IntoResponse {
    let _ = state.hive.merge_gossip(incoming);
    Json(state.hive.build_gossip_message())
}

// =============================================================================
// BitTorrent-Style Swarm Group Control & P2P Piece RPC
// =============================================================================

async fn fly_list_groups(State(state): State<AppState>) -> impl IntoResponse {
    Json(state.hive.list_groups())
}

#[derive(Deserialize)]
struct CreateGroupReq {
    name: String,
    bucket: Option<String>,
}

async fn fly_create_group(
    State(state): State<AppState>,
    Json(req): Json<CreateGroupReq>,
) -> Response {
    match state.hive.create_group(&req.name, req.bucket.as_deref()) {
        Ok(overview) => (StatusCode::OK, Json(overview)).into_response(),
        Err(e) => s3_err_response(e, "/_fly/groups"),
    }
}

#[derive(Deserialize)]
struct JoinGroupReq {
    magnet_uri: String,
}

async fn fly_join_group(
    State(state): State<AppState>,
    Json(req): Json<JoinGroupReq>,
) -> Response {
    match state.hive.join_group_by_magnet(&req.magnet_uri).await {
        Ok(overview) => (StatusCode::OK, Json(overview)).into_response(),
        Err(e) => s3_err_response(e, "/_fly/groups/join"),
    }
}

async fn fly_inspect_group_torrent(
    State(state): State<AppState>,
    Path(id): Path<String>,
) -> Response {
    match state.hive.inspect_group_torrent(&id) {
        Ok(insp) => (StatusCode::OK, Json(insp)).into_response(),
        Err(e) => s3_err_response(e, "/_fly/groups/torrent"),
    }
}

async fn fly_sync_group(State(state): State<AppState>, Path(id): Path<String>) -> Response {
    match state.hive.sync_group(&id).await {
        Ok(overview) => (StatusCode::OK, Json(overview)).into_response(),
        Err(e) => s3_err_response(e, "/_fly/groups/sync"),
    }
}

#[derive(Deserialize)]
struct AddDeviceReq {
    device_name: String,
}

async fn fly_add_group_device(
    State(state): State<AppState>,
    Path(id): Path<String>,
    Json(req): Json<AddDeviceReq>,
) -> Response {
    match state
        .hive
        .add_local_device_to_group(&id, &req.device_name)
        .await
    {
        Ok(overview) => (StatusCode::OK, Json(overview)).into_response(),
        Err(e) => s3_err_response(e, "/_fly/groups/devices"),
    }
}

async fn peer_torrent_handshake(
    State(state): State<AppState>,
    Json(req): Json<TorrentHandshakeReq>,
) -> Response {
    match state.hive.handle_torrent_handshake(req) {
        Ok(resp) => (StatusCode::OK, Json(resp)).into_response(),
        Err(e) => s3_err_response(e, "/_peer/torrent/handshake"),
    }
}

async fn peer_torrent_sync(
    State(state): State<AppState>,
    Json(msg): Json<TorrentSyncMsg>,
) -> Response {
    match state.hive.handle_torrent_sync(msg) {
        Ok(reply) => (StatusCode::OK, Json(reply)).into_response(),
        Err(e) => s3_err_response(e, "/_peer/torrent/sync"),
    }
}

async fn peer_torrent_piece(
    State(state): State<AppState>,
    Path(hash): Path<String>,
) -> Response {
    match state.hive.get_piece_raw(&hash) {
        Ok(Some(bytes)) => (StatusCode::OK, Bytes::from(bytes)).into_response(),
        Ok(None) => StatusCode::NOT_FOUND.into_response(),
        Err(e) => s3_err_response(e, "/_peer/torrent/piece"),
    }
}
