package com.aidailytopic.app.work

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import com.aidailytopic.app.data.db.AppDatabase
import com.aidailytopic.app.data.prefs.AppPreferences
import com.aidailytopic.app.data.repository.LessonRepository
import java.time.Duration
import java.time.LocalDateTime
import java.util.concurrent.TimeUnit

class DailyNotificationWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val db = AppDatabase.getInstance(applicationContext)
        val prefs = AppPreferences(applicationContext)
        val repo = LessonRepository(applicationContext, db, prefs)

        // Best-effort sync before picking today's lesson
        repo.syncFromRemote()
        val today = repo.getOrPickTodayLesson()
        if (today != null) {
            NotificationHelper.showDailyNotification(
                applicationContext,
                title = "Today's AI Topic: ${today.lesson.title}",
                body = "${today.lesson.track} • 15-20 min read"
            )
        }
        scheduleNext(applicationContext, prefs.notificationHour, prefs.notificationMinute)
        return Result.success()
    }

    companion object {
        private const val UNIQUE_NAME = "daily_ai_topic_notification"

        fun scheduleNext(context: Context, hour: Int, minute: Int) {
            val now = LocalDateTime.now()
            var target = now.withHour(hour).withMinute(minute).withSecond(0).withNano(0)
            if (!target.isAfter(now)) {
                target = target.plusDays(1)
            }
            val delayMillis = Duration.between(now, target).toMillis().coerceAtLeast(1_000L)
            val request = OneTimeWorkRequestBuilder<DailyNotificationWorker>()
                .setInitialDelay(delayMillis, TimeUnit.MILLISECONDS)
                .build()
            WorkManager.getInstance(context).enqueueUniqueWork(
                UNIQUE_NAME,
                ExistingWorkPolicy.REPLACE,
                request
            )
        }
    }
}

class SyncWorker(
    appContext: Context,
    params: WorkerParameters
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        val db = AppDatabase.getInstance(applicationContext)
        val prefs = AppPreferences(applicationContext)
        val repo = LessonRepository(applicationContext, db, prefs)
        repo.ensureSeeded()
        repo.syncFromRemote()
        repo.getOrPickTodayLesson()
        return Result.success()
    }

    companion object {
        private const val UNIQUE_NAME = "daily_ai_topic_sync"

        fun schedulePeriodic(context: Context) {
            val request = PeriodicWorkRequestBuilder<SyncWorker>(12, TimeUnit.HOURS).build()
            WorkManager.getInstance(context).enqueueUniquePeriodicWork(
                UNIQUE_NAME,
                ExistingPeriodicWorkPolicy.KEEP,
                request
            )
        }
    }
}
