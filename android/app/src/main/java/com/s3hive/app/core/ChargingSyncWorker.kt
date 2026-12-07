package com.s3hive.app.core

import android.content.Context
import android.os.Build
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import java.io.File
import java.util.concurrent.TimeUnit

/**
 * Android WorkManager overnight charging job: while plugged in and on Wi-Fi/network,
 * promotes the Android node to opportunistic Mobile storage, syncs Hives, runs PoR verification,
 * and cleans causally safe orphan shards without waking the phone on battery.
 */
class ChargingSyncWorker(
    appContext: Context,
    params: WorkerParameters,
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        if (!S3HiveNative.isLoaded) return Result.success()
        val dataDir = File(applicationContext.filesDir, "s3hive_data").absolutePath
        val nodeId = "android-${Build.MODEL.lowercase().replace(Regex("[^a-z0-9]+"), "-").trim('-')}"
        val handle = S3HiveNative.nativeBoot(dataDir, nodeId, "s3-hive-personal-swarm", 16_384L)
        if (handle == 0L) return Result.retry()
        return try {
            S3HiveNative.nativeUpdateMobilePower(handle, isCharging = true, appActive = false, batteryPercent = 95)
            S3HiveNative.nativeSyncAllGroupsJson(handle)
            S3HiveNative.nativeRunMaintenanceJson(handle)
            S3HiveNative.nativeUpdateMobilePower(handle, isCharging = false, appActive = false, batteryPercent = 95)
            Result.success()
        } finally {
            S3HiveNative.nativeShutdown(handle)
        }
    }

    companion object {
        private const val WORK_NAME = "s3hive_overnight_charging_sync"

        fun schedule(context: Context, enabled: Boolean) {
            val wm = WorkManager.getInstance(context)
            if (!enabled) {
                wm.cancelUniqueWork(WORK_NAME)
                return
            }
            val constraints = Constraints.Builder()
                .setRequiresCharging(true)
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
            val req = PeriodicWorkRequestBuilder<ChargingSyncWorker>(6, TimeUnit.HOURS)
                .setConstraints(constraints)
                .build()
            wm.enqueueUniquePeriodicWork(
                WORK_NAME,
                ExistingPeriodicWorkPolicy.UPDATE,
                req,
            )
        }
    }
}
