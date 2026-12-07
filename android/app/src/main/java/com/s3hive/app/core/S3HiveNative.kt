package com.s3hive.app.core

/**
 * Direct JNI bridge into the embedded pure-Rust S3-Hive engine (`libs3_fly_android.so`).
 * All heavy crypto (AES-256-GCM, Argon2id 16-word Vault), Reed-Solomon/LRC coding,
 * redb catalog, and iroh QUIC P2P run natively in Rust on background IO threads.
 */
object S3HiveNative {
    @Volatile
    var isLoaded: Boolean = false
        private set

    init {
        isLoaded = try {
            System.loadLibrary("s3_fly_android")
            true
        } catch (_: UnsatisfiedLinkError) {
            false
        }
    }

    @JvmStatic
    external fun nativeBoot(
        dataDir: String,
        nodeId: String,
        clusterSecret: String,
        storageQuotaMb: Long,
    ): Long

    @JvmStatic
    external fun nativeShutdown(handle: Long)

    @JvmStatic
    external fun nativeGetStatusJson(handle: Long): String

    @JvmStatic
    external fun nativeUpdateMobilePower(
        handle: Long,
        isCharging: Boolean,
        appActive: Boolean,
        batteryPercent: Int,
    ): String

    @JvmStatic
    external fun nativeSetStorageRole(handle: Long, role: String, quotaMb: Long): String

    @JvmStatic
    external fun nativeBrowseJson(
        handle: Long,
        bucket: String,
        prefix: String,
        scope: String,
    ): String

    @JvmStatic
    external fun nativePutObjectJson(
        handle: Long,
        bucket: String,
        key: String,
        contentType: String,
        scope: String,
        data: ByteArray,
    ): String

    @JvmStatic
    external fun nativeGetObjectBytes(handle: Long, bucket: String, key: String): ByteArray?

    @JvmStatic
    external fun nativeDeleteObjectJson(handle: Long, bucket: String, key: String): String

    @JvmStatic
    external fun nativeCreateBucketJson(
        handle: Long,
        name: String,
        visibility: String,
        groupId: String,
    ): String

    @JvmStatic
    external fun nativeCreateFolderJson(
        handle: Long,
        bucket: String,
        path: String,
        scope: String,
    ): String

    @JvmStatic
    external fun nativeCreateGroupJson(
        handle: Long,
        name: String,
        passphrase: String,
        bucket: String,
    ): String

    @JvmStatic
    external fun nativeJoinGroupJson(
        handle: Long,
        name: String,
        passphrase: String,
        peerHint: String,
    ): String

    @JvmStatic
    external fun nativeJoinGroupMagnetJson(handle: Long, magnetUri: String): String

    @JvmStatic
    external fun nativeSyncAllGroupsJson(handle: Long): String

    @JvmStatic
    external fun nativeSetGroupQuotaJson(handle: Long, groupId: String, quotaMb: Long): String

    @JvmStatic
    external fun nativeGetVaultJson(handle: Long): String

    @JvmStatic
    external fun nativeLinkUserIdentityJson(handle: Long, uriOrPhrase: String): String

    @JvmStatic
    external fun nativeCreateSnapshotJson(
        handle: Long,
        label: String,
        retentionDays: Int,
    ): String

    @JvmStatic
    external fun nativeRestoreSnapshotJson(handle: Long, snapshotId: String): String

    @JvmStatic
    external fun nativeRunMaintenanceJson(handle: Long): String

    @JvmStatic
    external fun nativeSimulateErasureJson(
        totalPeers: Int,
        dataShardsK: Int,
        peerAvailabilityPct: Int,
        heterogeneous: Boolean,
    ): String
}
