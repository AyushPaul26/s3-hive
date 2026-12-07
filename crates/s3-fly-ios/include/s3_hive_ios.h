#ifndef S3_HIVE_IOS_H
#define S3_HIVE_IOS_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

typedef struct S3HiveHandle S3HiveHandle;

/* Lifecycle */
S3HiveHandle *s3hive_boot(
    const char *data_dir,
    const char *node_id,
    const char *cluster_secret,
    uint64_t storage_quota_mb
);
void s3hive_shutdown(S3HiveHandle *handle);
void s3hive_free_string(char *ptr);
void s3hive_free_bytes(uint8_t *ptr, size_t len);

/* Dynamic iOS Mobile Peer Power & Role Management */
char *s3hive_update_mobile_power(
    S3HiveHandle *handle,
    int is_charging,
    int app_active,
    uint8_t battery_percent
);
char *s3hive_set_storage_role(
    S3HiveHandle *handle,
    const char *role_str,
    uint64_t quota_mb
);

/* Status, Buckets & Data Plane */
char *s3hive_get_status_json(S3HiveHandle *handle);
char *s3hive_create_bucket(
    S3HiveHandle *handle,
    const char *name,
    const char *visibility
);
char *s3hive_create_bucket_in_hive(
    S3HiveHandle *handle,
    const char *name,
    const char *visibility,
    const char *group_id
);
char *s3hive_set_group_quota(
    S3HiveHandle *handle,
    const char *group_id,
    uint64_t quota_mb
);
char *s3hive_browse_json(
    S3HiveHandle *handle,
    const char *bucket,
    const char *prefix,
    const char *scope
);
char *s3hive_put_object(
    S3HiveHandle *handle,
    const char *bucket,
    const char *key,
    const uint8_t *data_ptr,
    size_t data_len,
    const char *content_type,
    const char *scope
);
uint8_t *s3hive_get_object(
    S3HiveHandle *handle,
    const char *bucket,
    const char *key,
    size_t *out_len
);
char *s3hive_delete_object(
    S3HiveHandle *handle,
    const char *bucket,
    const char *key
);

/* Swarm Pairing & Family Groups */
char *s3hive_join_peer(
    S3HiveHandle *handle,
    const char *peer_id,
    const char *endpoint_or_iroh,
    const char *zone
);
char *s3hive_join_group_passphrase(
    S3HiveHandle *handle,
    const char *group_name,
    const char *passphrase,
    const char *peer_hint
);
char *s3hive_join_invite_link(
    S3HiveHandle *handle,
    const char *invite_uri
);
char *s3hive_sync_groups(S3HiveHandle *handle);
char *s3hive_get_sync_progress_json(S3HiveHandle *handle);

/* Private Vault, User Identity Linking, Shamir Threshold Shares & WORM Snapshots */
char *s3hive_get_vault_json(S3HiveHandle *handle);
char *s3hive_link_user_identity(
    S3HiveHandle *handle,
    const char *uri_or_phrase
);
char *s3hive_split_shamir_json(
    S3HiveHandle *handle,
    uint8_t threshold,
    uint8_t total_shares
);
char *s3hive_create_snapshot_json(
    S3HiveHandle *handle,
    const char *label,
    uint32_t retention_days
);
char *s3hive_restore_snapshot_json(
    S3HiveHandle *handle,
    const char *snapshot_id
);

/* Interactive Simulator, Overnight BGProcessingTask Maintenance & 224-Node Lab */
char *s3hive_simulate_erasure_json(
    size_t total_peers,
    size_t data_shards_k,
    double peer_availability_pct,
    int use_heterogeneous_home_fleet
);
char *s3hive_run_background_maintenance(S3HiveHandle *handle);
char *s3hive_run_deterministic_lab_json(uint64_t seed);

#ifdef __cplusplus
}
#endif

#endif /* S3_HIVE_IOS_H */
