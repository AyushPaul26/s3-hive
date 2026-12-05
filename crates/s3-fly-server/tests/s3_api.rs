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
