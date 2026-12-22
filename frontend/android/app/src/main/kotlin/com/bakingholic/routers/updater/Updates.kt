package com.bakingholic.routers.updater

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.bakingholic.routers.BuildConfig
import com.bakingholic.routers.net.Api
import com.bakingholic.routers.settings.Prefs
import java.io.File
import java.util.concurrent.TimeUnit

/** The app's one [UpdateManager] (plan T4.2). */
object Updates {
    @Volatile private var manager: UpdateManager? = null

    fun get(context: Context): UpdateManager = manager ?: synchronized(this) {
        manager ?: create(context.applicationContext).also { manager = it }
    }

    private fun create(ctx: Context): UpdateManager {
        val prefs = Prefs(ctx)
        return UpdateManager(
            installedVersionCode = BuildConfig.VERSION_CODE,
            source = UpdateChecker(Api.client, { prefs.updateAddress }, { prefs.deviceKey }, BuildConfig.VERSION_NAME),
            verifier = ApkVerifier(AndroidPackageInspector(ctx)),
            installer = PackageInstallerApkInstaller(ctx),
            downloadDir = File(ctx.cacheDir, "updates"),
            shiftOpen = { prefs.shiftOpen },
        )
    }
}

/** The hourly check (OTA_UPDATES_SPEC O6). Never fails the work; off the LAN it just misses. */
class UpdateWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        if (Prefs(applicationContext).configured) Updates.get(applicationContext).check(minIntervalMillis = 60_000)
        return Result.success()
    }

    companion object {
        fun schedule(context: Context) {
            WorkManager.getInstance(context).enqueueUniquePeriodicWork(
                "update-check",
                ExistingPeriodicWorkPolicy.KEEP,
                PeriodicWorkRequestBuilder<UpdateWorker>(1, TimeUnit.HOURS).build(),
            )
        }
    }
}
