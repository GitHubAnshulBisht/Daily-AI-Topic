package com.aidailytopic.app

import android.app.Application
import com.aidailytopic.app.data.db.AppDatabase
import com.aidailytopic.app.data.prefs.AppPreferences
import com.aidailytopic.app.data.repository.LessonRepository
import com.aidailytopic.app.work.DailyAlarmScheduler
import com.aidailytopic.app.work.NotificationHelper
import com.aidailytopic.app.work.SyncWorker

class DailyTopicApp : Application() {
    val database: AppDatabase by lazy { AppDatabase.getInstance(this) }
    val preferences: AppPreferences by lazy { AppPreferences(this) }
    val repository: LessonRepository by lazy { LessonRepository(this, database, preferences) }

    override fun onCreate() {
        super.onCreate()
        NotificationHelper.ensureChannel(this)
        SyncWorker.schedulePeriodic(this)
        DailyAlarmScheduler.scheduleNext(
            this,
            preferences.notificationHour,
            preferences.notificationMinute
        )
    }
}
