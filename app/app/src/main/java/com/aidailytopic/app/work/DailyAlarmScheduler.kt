package com.aidailytopic.app.work

import android.app.AlarmManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import com.aidailytopic.app.data.db.AppDatabase
import com.aidailytopic.app.data.prefs.AppPreferences
import com.aidailytopic.app.data.repository.LessonRepository
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import java.time.LocalDateTime
import java.time.ZoneId

object DailyAlarmScheduler {
    private const val REQUEST_CODE = 2001

    /**
     * Uses AlarmManager.setAndAllowWhileIdle so daily notifications still fire
     * reliably under Doze mode and Battery Saver.
     */
    fun scheduleNext(context: Context, hour: Int, minute: Int) {
        val alarmManager = context.getSystemService(Context.ALARM_SERVICE) as AlarmManager
        val intent = Intent(context, DailyNotificationReceiver::class.java)
        val pendingIntent = PendingIntent.getBroadcast(
            context,
            REQUEST_CODE,
            intent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
        )

        val now = LocalDateTime.now()
        var target = now.withHour(hour.coerceIn(0, 23))
            .withMinute(minute.coerceIn(0, 59))
            .withSecond(0)
            .withNano(0)
        if (!target.isAfter(now)) {
            target = target.plusDays(1)
        }

        val triggerAtMillis = target.atZone(ZoneId.systemDefault()).toInstant().toEpochMilli()
        alarmManager.setAndAllowWhileIdle(
            AlarmManager.RTC_WAKEUP,
            triggerAtMillis,
            pendingIntent
        )
    }
}

class DailyNotificationReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val pendingResult = goAsync()
        CoroutineScope(Dispatchers.IO).launch {
            val prefs = AppPreferences(context)
            try {
                val db = AppDatabase.getInstance(context)
                val repo = LessonRepository(context, db, prefs)

                runCatching { repo.syncFromRemote() }
                val today = runCatching { repo.getOrPickTodayLesson() }.getOrNull()
                if (today != null) {
                    NotificationHelper.showDailyNotification(
                        context,
                        title = "Today's AI Topic: ${today.lesson.title}",
                        body = "${today.lesson.track} • 15-20 min read"
                    )
                }
            } finally {
                runCatching {
                    DailyAlarmScheduler.scheduleNext(
                        context,
                        prefs.notificationHour,
                        prefs.notificationMinute
                    )
                }
                pendingResult.finish()
            }
        }
    }
}

class BootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == Intent.ACTION_BOOT_COMPLETED) {
            val prefs = AppPreferences(context)
            DailyAlarmScheduler.scheduleNext(
                context,
                prefs.notificationHour,
                prefs.notificationMinute
            )
            SyncWorker.schedulePeriodic(context)
        }
    }
}
