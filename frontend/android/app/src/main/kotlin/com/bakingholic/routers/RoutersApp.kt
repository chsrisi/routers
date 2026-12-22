package com.bakingholic.routers

import android.app.Application
import android.app.NotificationChannel
import android.app.NotificationManager
import com.bakingholic.routers.shift.Alarms
import com.bakingholic.routers.updater.UpdateWorker
import com.bakingholic.routers.updater.Updates

class RoutersApp : Application() {
    override fun onCreate() {
        super.onCreate()
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(NotificationChannel(CHANNEL_TRACKING, "Shift tracking", NotificationManager.IMPORTANCE_LOW))
        nm.createNotificationChannel(NotificationChannel(CHANNEL_ASK, "Questions about stops", NotificationManager.IMPORTANCE_HIGH))
        Alarms.schedule(this)
        Updates.get(this).clearDownloads() // left over by an install that replaced the app
        UpdateWorker.schedule(this)
    }

    companion object {
        const val CHANNEL_TRACKING = "tracking"
        const val CHANNEL_ASK = "ask"
    }
}
