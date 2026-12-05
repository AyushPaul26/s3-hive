use reqwest::Client;
use s3_fly_core::crypto::SigV4Credentials;
use s3_fly_server::build_router;
use s3_fly_swarm::{HealReport, HiveOrganism, OrganismStatus};
use tokio::net::TcpListener;
use uuid::Uuid;

async fn spawn_test_server(virtual_peers: usize, node_id: &str) -> (String, std::path::PathBuf) {
    let dir = std::env::temp_dir().join(format!("s3-fly-api-{}", Uuid::new_v4()));
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let addr = listener.local_addr().unwrap();
    let endpoint = format!("http://{addr}");

    let hive = HiveOrganism::boot(
        &dir,
        node_id,
        addr.to_string(),
        "az-alpha",
        virtual_peers,
        "integration-secret",
        SigV4Credentials::default(),
    )
    .unwrap();

    let app = build_router(hive, endpoint.clone());
    tokio::spawn(async move {
        axum::serve(listener, app).await.unwrap();
    });

    (endpoint, dir)
}

#[tokio::test]
async fn full_s3_api_multipart_presign_and_chaos_healing_over_http() {
    let (base, dir) = spawn_test_server(9, "bee-api-01").await;
    let client = Client::new();

    // 1. Create Bucket + ListBuckets + HeadBucket
    let r = client.put(format!("{base}/photos")).send().await.unwrap();
    assert_eq!(r.status(), 200);

    let list_xml = client.get(format!("{base}/")).send().await.unwrap().text().await.unwrap();
    assert!(list_xml.contains("<Name>photos</Name>"));

    let head = client.head(format!("{base}/photos")).send().await.unwrap();
    assert_eq!(head.status(), 200);
    assert_eq!(head.headers().get("x-fly-erasure-profile").unwrap(), "RS(6,4)");

    // 2. Enable Versioning, Tagging, Policy, Lifecycle, CORS
    let r = client
        .put(format!("{base}/photos?versioning"))
        .body("<VersioningConfiguration><Status>Enabled</Status></VersioningConfiguration>")
        .send()
        .await
        .unwrap();
    assert_eq!(r.status(), 200);

    let r = client
        .put(format!("{base}/photos?tagging"))
        .body("<Tagging><TagSet><Tag><Key>env</Key><Value>hive</Value></Tag></TagSet></Tagging>")
        .send()
        .await
        .unwrap();
    assert_eq!(r.status(), 204);
    let tags_xml = client.get(format!("{base}/photos?tagging")).send().await.unwrap().text().await.unwrap();
    assert!(tags_xml.contains("<Value>hive</Value>"));

    // 3. PutObject with custom metadata + GetObject + Range 206 + CopyObject + ListObjectsV2
    let r = client
        .put(format!("{base}/photos/trips/alps.txt"))
        .header("content-type", "text/plain")
        .header("x-amz-meta-author", "samarth")
        .body("Hello S3-Fly Eleven Nines World!")
        .send()
        .await
        .unwrap();
    assert_eq!(r.status(), 200);
    assert_eq!(r.headers().get("x-amz-server-side-encryption").unwrap(), "AES256");

    let get = client.get(format!("{base}/photos/trips/alps.txt")).send().await.unwrap();
    assert_eq!(get.status(), 200);
    assert_eq!(get.headers().get("x-amz-meta-author").unwrap(), "samarth");
    assert_eq!(get.text().await.unwrap(), "Hello S3-Fly Eleven Nines World!");

    // Range request -> 206 Partial Content
    let range = client
        .get(format!("{base}/photos/trips/alps.txt"))
        .header("range", "bytes=6-11")
        .send()
        .await
        .unwrap();
    assert_eq!(range.status(), 206);
    assert_eq!(range.text().await.unwrap(), "S3-Fly");

    // CopyObject
    let cp = client
        .put(format!("{base}/photos/trips/alps-copy.txt"))
        .header("x-amz-copy-source", "/photos/trips/alps.txt")
        .send()
        .await
        .unwrap();
    assert_eq!(cp.status(), 200);

    // ListObjectsV2 with delimiter -> CommonPrefixes
    let list_objs = client
        .get(format!("{base}/photos?list-type=2&delimiter=/"))
        .send()
        .await
        .unwrap()
        .text()
        .await
        .unwrap();
    assert!(list_objs.contains("<CommonPrefixes><Prefix>trips/</Prefix></CommonPrefixes>"));

    // 4. Multipart Upload flow
    let init_xml = client
        .post(format!("{base}/photos/video.bin?uploads"))
        .send()
        .await
        .unwrap()
        .text()
        .await
        .unwrap();
    let upload_id = s3_fly_server::xml::extract_tag_values(&init_xml, "UploadId")
        .pop()
        .unwrap();

    let p1 = client
        .put(format!("{base}/photos/video.bin?partNumber=1&uploadId={upload_id}"))
        .body("PART-ONE-")
        .send()
        .await
        .unwrap();
    let e1 = p1.headers().get("etag").unwrap().to_str().unwrap().to_string();

    let p2 = client
        .put(format!("{base}/photos/video.bin?partNumber=2&uploadId={upload_id}"))
        .body("PART-TWO")
        .send()
        .await
        .unwrap();
    let e2 = p2.headers().get("etag").unwrap().to_str().unwrap().to_string();

    let complete_body = format!(
        "<CompleteMultipartUpload><Part><PartNumber>1</PartNumber><ETag>{e1}</ETag></Part><Part><PartNumber>2</PartNumber><ETag>{e2}</ETag></Part></CompleteMultipartUpload>"
    );
    let comp = client
        .post(format!("{base}/photos/video.bin?uploadId={upload_id}"))
        .body(complete_body)
        .send()
        .await
        .unwrap();
    assert_eq!(comp.status(), 200);

    let assembled = client
        .get(format!("{base}/photos/video.bin"))
        .send()
        .await
        .unwrap()
        .text()
        .await
        .unwrap();
    assert_eq!(assembled, "PART-ONE-PART-TWO");

    // 5. Presigned URL generation + verification (valid succeeds, tampered returns 403!)
    let presign: serde_json::Value = client
        .get(format!("{base}/_fly/presign?bucket=photos&key=trips/alps.txt&expires=300"))
        .send()
        .await
        .unwrap()
        .json()
        .await
        .unwrap();
    let signed_url = presign["url"].as_str().unwrap();
    let ok_signed = client.get(signed_url).send().await.unwrap();
    assert_eq!(ok_signed.status(), 200);

    let tampered_url = format!("{signed_url}00");
    let bad_signed = client.get(&tampered_url).send().await.unwrap();
    assert_eq!(bad_signed.status(), 403);

    // 6. Organism status + Chaos kill + Bit-rot + Macrophage Heal + AI Cortex Evolve
    let status: OrganismStatus = client
        .get(format!("{base}/_fly/status"))
        .send()
        .await
        .unwrap()
        .json()
        .await
        .unwrap();
    assert!(status.durability.meets_eleven_nines);
    assert!(status.durability.meets_four_nines_availability);

    client.post(format!("{base}/_fly/nodes/bee-host-02/kill")).send().await.unwrap();
    client.post(format!("{base}/_fly/chaos/corrupt")).send().await.unwrap();
    let heal: HealReport = client
        .post(format!("{base}/_fly/heal"))
        .send()
        .await
        .unwrap()
        .json()
        .await
        .unwrap();
    assert!(heal.shards_healed >= 1);

    let evo: serde_json::Value = client
        .post(format!("{base}/_fly/cortex/evolve"))
        .send()
        .await
        .unwrap()
        .json()
        .await
        .unwrap();
    assert_eq!(evo["generation"], 1);

    // 7. Real multi-host HTTP join & gossip between two separate Axum servers!
    let (base2, dir2) = spawn_test_server(0, "bee-remote-02").await;
    let join_resp = client
        .post(format!("{base}/_fly/nodes/join"))
        .json(&serde_json::json!({
            "id": "bee-remote-02",
            "addr": base2,
            "zone": "az-remote",
            "virtual_host": false
        }))
        .send()
        .await
        .unwrap();
    assert_eq!(join_resp.status(), 200);
    let nodes: Vec<serde_json::Value> = client
        .get(format!("{base}/_fly/nodes"))
        .send()
        .await
        .unwrap()
        .json()
        .await
        .unwrap();
    assert!(nodes.iter().any(|n| n["id"] == "bee-remote-02"));

    let _ = std::fs::remove_dir_all(&dir);
    let _ = std::fs::remove_dir_all(&dir2);
}

#[tokio::test]
async fn bittorrent_style_group_magnet_join_metadata_torrent_and_cross_device_sync() {
    // Device A (MacBook) creates a private group and uploads an encrypted RS(6,4) file
    let (dev_a, dir_a) = spawn_test_server(9, "device-macbook-a").await;
    // Device B (completely independent server with its own disk & node secret!)
    let (dev_b, dir_b) = spawn_test_server(0, "device-linux-b").await;
    let client = Client::new();

    // 1. Device A creates Swarm Group "Studio Assets" -> receives s3fly://join?... magnet URI
    let created: serde_json::Value = client
        .post(format!("{dev_a}/_fly/groups"))
        .json(&serde_json::json!({ "name": "Studio Assets" }))
        .send()
        .await
        .unwrap()
        .json()
        .await
        .unwrap();

    let group_id = created["group"]["id"].as_str().unwrap().to_string();
    let magnet_uri = created["magnet_uri"].as_str().unwrap().to_string();
    assert!(magnet_uri.starts_with("s3fly://join?xt=urn:s3fly:"));

    // 2. Device A uploads a secret file into the group's S3 bucket ("studio-assets")
    let secret_payload = "BitTorrent-style S3-Fly Group Payload — encrypted with group AES-256-GCM key & RS(6,4)!";
    let put = client
        .put(format!("{dev_a}/studio-assets/master-track.txt"))
        .body(secret_payload)
        .send()
        .await
        .unwrap();
    assert_eq!(put.status(), 200);

    // 3. Device B joins the group using ONLY the s3fly:// magnet link!
    let joined_resp = client
        .post(format!("{dev_b}/_fly/groups/join"))
        .json(&serde_json::json!({ "magnet_uri": magnet_uri }))
        .send()
        .await
        .unwrap();
    assert_eq!(joined_resp.status(), 200);
    let joined: serde_json::Value = joined_resp.json().await.unwrap();
    assert_eq!(joined["group"]["name"], "Studio Assets");
    assert!(joined["local_seed_percent"].as_f64().unwrap() >= 99.0);

    // 4. Device B can now serve the EXACT decrypted file directly via standard S3 GET!
    let fetched = client
        .get(format!("{dev_b}/studio-assets/master-track.txt"))
        .send()
        .await
        .unwrap();
    assert_eq!(fetched.status(), 200);
    assert_eq!(fetched.text().await.unwrap(), secret_payload);

    // 5. Inspect BitTorrent MetadataTorrent & peer bitfields on Device A
    let insp: serde_json::Value = client
        .get(format!("{dev_a}/_fly/groups/{group_id}/torrent"))
        .send()
        .await
        .unwrap()
        .json()
        .await
        .unwrap();
    let devices = insp["device_bitfields"].as_array().unwrap();
    assert!(devices.len() >= 2);
    assert!(devices.iter().any(|d| d["device_id"] == "device-linux-b"));

    // 6. Unauthorized device with tampered secret in magnet link MUST be rejected (403)!
    let bad_magnet = magnet_uri.replace("sk=", "sk=AAAA");
    let bad_resp = client
        .post(format!("{dev_b}/_fly/groups/join"))
        .json(&serde_json::json!({ "magnet_uri": bad_magnet }))
        .send()
        .await
        .unwrap();
    assert!(!bad_resp.status().is_success());

    let _ = std::fs::remove_dir_all(&dir_a);
    let _ = std::fs::remove_dir_all(&dir_b);
}

#[tokio::test]
async fn web_ui_search_folder_browser_passcode_and_zero_knowledge_private_vault_sync() {
    let (mac_a, dir_a) = spawn_test_server(9, "macbook-alice").await;
    let (mac_b, dir_b) = spawn_test_server(0, "macbook-bob").await;
    let client = Client::new();

    // 1. Aero Hive 3D Web UI served cleanly at /ui
    let ui_resp = client.get(format!("{mac_a}/ui")).send().await.unwrap();
    assert_eq!(ui_resp.status(), 200);
    let html = ui_resp.text().await.unwrap();
    assert!(html.contains("S3-Fly — Aero Hive 3D"));
    assert!(html.contains("openSearch()"));

    // 2. Mac A creates a Passphrase Swarm Group + Common bucket + Zero-Knowledge Private Vault + Local Only
    let grp: serde_json::Value = client
        .post(format!("{mac_a}/_fly/groups"))
        .json(&serde_json::json!({
            "name": "Family Hive",
            "passphrase": "golden-honey-2026",
            "bucket": "family-common"
        }))
        .send()
        .await
        .unwrap()
        .json()
        .await
        .unwrap();
    let gid = grp["group"]["id"].as_str().unwrap().to_string();

    // Create a folder & upload into Common space
    assert_eq!(
        client
            .post(format!("{mac_a}/_fly/folders/family-common"))
            .json(&serde_json::json!({ "path": "photos/2026" }))
            .send()
            .await
            .unwrap()
            .status(),
        200
    );
    assert_eq!(
        client
            .put(format!("{mac_a}/family-common/photos/2026/maui.txt"))
            .body("Aloha shared family photo notes!")
            .send()
            .await
            .unwrap()
            .status(),
        200
    );

    // Create Alice's Zero-Knowledge Private Vault backed by the group for durability
    assert_eq!(
        client
            .post(format!("{mac_a}/_fly/buckets"))
            .json(&serde_json::json!({
                "name": "alice-vault",
                "visibility": "private_vault",
                "group_id": gid
            }))
            .send()
            .await
            .unwrap()
            .status(),
        200
    );
    assert_eq!(
        client
            .put(format!("{mac_a}/alice-vault/taxes/2026-return.txt"))
            .body("ALICE TOP SECRET TAX RETURN")
            .send()
            .await
            .unwrap()
            .status(),
        200
    );

    // Create Local-Only space (must NEVER replicate to Mac B!)
    assert_eq!(
        client
            .post(format!("{mac_a}/_fly/buckets"))
            .json(&serde_json::json!({
                "name": "alice-local-only",
                "visibility": "local_only"
            }))
            .send()
            .await
            .unwrap()
            .status(),
        200
    );
    assert_eq!(
        client
            .put(format!("{mac_a}/alice-local-only/scratch.txt"))
            .body("local only")
            .send()
            .await
            .unwrap()
            .status(),
        200
    );

    // 3. Mac B joins using ONLY Group Name + Passphrase + Mac A's address!
    let join_resp = client
        .post(format!("{mac_b}/_fly/groups/join-passphrase"))
        .json(&serde_json::json!({
            "name": "Family Hive",
            "passphrase": "golden-honey-2026",
            "peer_hint": mac_a
        }))
        .send()
        .await
        .unwrap();
    assert_eq!(join_resp.status(), 200);

    // 4. Mac B can browse, search, preview, and download Common space files!
    let browse_common: serde_json::Value = client
        .get(format!("{mac_b}/_fly/browse/family-common?prefix=photos/2026"))
        .send()
        .await
        .unwrap()
        .json()
        .await
        .unwrap();
    assert_eq!(browse_common["files"][0]["name"], "maui.txt");

    let preview: serde_json::Value = client
        .get(format!("{mac_b}/_fly/preview/family-common/photos/2026/maui.txt"))
        .send()
        .await
        .unwrap()
        .json()
        .await
        .unwrap();
    assert_eq!(preview["kind"], "text");
    assert_eq!(preview["text_preview"], "Aloha shared family photo notes!");

    let search_common: serde_json::Value = client
        .get(format!("{mac_b}/_fly/search?q=maui"))
        .send()
        .await
        .unwrap()
        .json()
        .await
        .unwrap();
    assert_eq!(search_common["files"].as_array().unwrap().len(), 1);

    // 5. Zero-Knowledge Check on Mac B:
    //    - Mac B hosts Alice's encrypted RS shards for durability (`peer_vault_shards_hosted >= 10`)
    //    - YET `vault_locked == true`, `files == []`, and searching "taxes" returns 0 hits!
    let browse_vault_locked: serde_json::Value = client
        .get(format!("{mac_b}/_fly/browse/alice-vault"))
        .send()
        .await
        .unwrap()
        .json()
        .await
        .unwrap();
    assert_eq!(browse_vault_locked["vault_locked"], true);
    assert!(browse_vault_locked["peer_vault_shards_hosted"].as_u64().unwrap() >= 10);
    assert_eq!(browse_vault_locked["files"].as_array().unwrap().len(), 0);

    let search_secret: serde_json::Value = client
        .get(format!("{mac_b}/_fly/search?q=taxes"))
        .send()
        .await
        .unwrap()
        .json()
        .await
        .unwrap();
    assert_eq!(search_secret["files"].as_array().unwrap().len(), 0);

    // Local-Only bucket never synced to Mac B!
    assert_eq!(
        client
            .get(format!("{mac_b}/_fly/browse/alice-local-only"))
            .send()
            .await
            .unwrap()
            .status(),
        404
    );

    // 6. Now restore Alice's 8-word Personal Vault Recovery Phrase onto Mac B ->
    //    Mac B IMMEDIATELY unlocks Alice's Private Vault & decrypts the filename + file from local replicated shards!
    let alice_vault: serde_json::Value = client
        .get(format!("{mac_a}/_fly/vault"))
        .send()
        .await
        .unwrap()
        .json()
        .await
        .unwrap();
    let phrase = alice_vault["recovery_phrase"].as_str().unwrap();

    assert_eq!(
        client
            .post(format!("{mac_b}/_fly/vault/recover"))
            .json(&serde_json::json!({ "phrase": phrase }))
            .send()
            .await
            .unwrap()
            .status(),
        200
    );

    let browse_vault_unlocked: serde_json::Value = client
        .get(format!("{mac_b}/_fly/browse/alice-vault?prefix=taxes"))
        .send()
        .await
        .unwrap()
        .json()
        .await
        .unwrap();
    assert_eq!(browse_vault_unlocked["vault_locked"], false);
    assert_eq!(browse_vault_unlocked["files"][0]["name"], "2026-return.txt");
    let opaque_key = browse_vault_unlocked["files"][0]["key"].as_str().unwrap();

    let unlocked_prev: serde_json::Value = client
        .get(format!("{mac_b}/_fly/preview/alice-vault/{opaque_key}"))
        .send()
        .await
        .unwrap()
        .json()
        .await
        .unwrap();
    assert_eq!(unlocked_prev["text_preview"], "ALICE TOP SECRET TAX RETURN");

    // 7. Optional LAN Web UI Passcode lock test
    assert_eq!(
        client
            .post(format!("{mac_a}/_fly/ui/auth/passcode"))
            .json(&serde_json::json!({ "passcode": "hive-pin-77" }))
            .send()
            .await
            .unwrap()
            .status(),
        200
    );
    // Non-localhost LAN Host header without token gets 401
    let lan_unauth = client
        .get(format!("{mac_a}/_fly/search?q=maui"))
        .header("host", "192.168.1.42:9000")
        .send()
        .await
        .unwrap();
    assert_eq!(lan_unauth.status(), 401);

    // Logging in with passcode returns a valid session token -> 200 OK on LAN!
    let login: serde_json::Value = client
        .post(format!("{mac_a}/_fly/ui/auth/login"))
        .json(&serde_json::json!({ "passcode": "hive-pin-77" }))
        .send()
        .await
        .unwrap()
        .json()
        .await
        .unwrap();
    let tok = login["token"].as_str().unwrap();
    let lan_auth = client
        .get(format!("{mac_a}/_fly/search?q=maui"))
        .header("host", "192.168.1.42:9000")
        .header("x-s3fly-token", tok)
        .send()
        .await
        .unwrap();
    assert_eq!(lan_auth.status(), 200);

    let _ = std::fs::remove_dir_all(&dir_a);
    let _ = std::fs::remove_dir_all(&dir_b);
}
