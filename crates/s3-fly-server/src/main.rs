use anyhow::Result;
use clap::Parser;
use s3_fly_core::crypto::SigV4Credentials;
use s3_fly_server::build_router;
use s3_fly_swarm::HiveOrganism;
use std::path::PathBuf;
use tracing_subscriber::EnvFilter;

#[derive(Parser, Debug)]
#[command(
    name = "s3-fly-node",
    about = "S3-Fly bio-distributed 11-nines object storage node & S3-compatible gateway"
)]
struct Args {
    /// Unique host/bee node ID in the hive
    #[arg(long, default_value = "bee-queen-01")]
    node_id: String,

    /// Bind address for S3 REST API + Swarm RPC + /_fly/* Control API + Aero Hive 3D Web UI (/ui)
    #[arg(long, default_value = "0.0.0.0:9000")]
    bind: String,

    /// Availability zone / failure domain label
    #[arg(long, default_value = "az-alpha")]
    zone: String,

    /// Local directory for crash-safe shards and S3 catalog
    #[arg(long, default_value = "./.s3-fly-data")]
    data_dir: PathBuf,

    /// Number of virtual local hosts to spawn (default 9 -> 10 total hosts for instant RS(6,4) 11-9s!)
    #[arg(long, default_value_t = 9)]
    virtual_peers: usize,

    /// Optional seed peer URL to join an existing hive (e.g. http://10.0.0.1:9000)
    #[arg(long)]
    join: Option<String>,

    /// Optional BitTorrent-style Swarm Group magnet link (`s3fly://join?...`) to join on boot
    #[arg(long)]
    join_group: Option<String>,

    /// Cluster master secret for SSE-S3 AES-256-GCM at-rest encryption
    #[arg(long, default_value = "s3-fly-organism-secret")]
    cluster_secret: String,

    /// AWS SigV4 Access Key ID
    #[arg(long, default_value = "s3flyadmin")]
    access_key: String,

    /// AWS SigV4 Secret Access Key
    #[arg(long, default_value = "s3flysecretkey")]
    secret_key: String,
}

#[tokio::main]
async fn main() -> Result<()> {
    tracing_subscriber::fmt()
        .with_env_filter(
            EnvFilter::try_from_default_env().unwrap_or_else(|_| EnvFilter::new("info")),
        )
        .init();

    let args = Args::parse();
    let endpoint_url = format!("http://{}", args.bind);

    let creds = SigV4Credentials {
        access_key: args.access_key,
        secret_key: args.secret_key,
        region: "us-east-1".to_string(),
    };

    let hive = HiveOrganism::boot(
        &args.data_dir,
        &args.node_id,
        &args.bind,
        &args.zone,
        args.virtual_peers,
        &args.cluster_secret,
        creds,
    )?;

    if let Err(e) = hive.start_iroh_p2p().await {
        tracing::warn!("iroh P2P startup warning (LAN/HTTP remains active): {e}");
    }

    if let Some(seed) = &args.join {
        hive.join_remote_peer("seed-peer", seed, "az-seed");
        hive.gossip_tick().await;
    }

    if let Some(magnet) = &args.join_group {
        match hive.join_group_by_magnet(magnet).await {
            Ok(ov) => tracing::info!(
                "🧲 Joined Swarm Group '{}' (info_hash {}.., {} pieces synced)",
                ov.group.name,
                &ov.group.metadata_torrent.metadata_info_hash[..10],
                ov.total_pieces
            ),
            Err(e) => tracing::error!("Failed to join group magnet: {e}"),
        }
    }

    let _loops = hive.spawn_background_loops();
    let status = hive.organism_status();
    let p2p = hive.p2p_status();

    tracing::info!(
        "🐝 S3-Fly Organism online at {} | Web UI: {} (LAN: {}) | iroh P2P: {} | hosts={} | durability={:.2} nines",
        endpoint_url,
        p2p.web_ui_url,
        p2p.lan_web_ui_url,
        p2p.iroh_node_id.as_deref().unwrap_or("offline"),
        status.alive_nodes,
        status.durability.durability_nines,
    );

    let app = build_router(hive, endpoint_url);
    let listener = tokio::net::TcpListener::bind(&args.bind).await?;
    axum::serve(listener, app).await?;
    Ok(())
}
