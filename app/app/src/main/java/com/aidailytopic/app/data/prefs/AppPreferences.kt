package com.aidailytopic.app.data.prefs

import android.content.Context
import android.content.SharedPreferences

class AppPreferences(context: Context) {
    private val prefs: SharedPreferences =
        context.getSharedPreferences("ai_daily_topic_prefs", Context.MODE_PRIVATE)

    var selectedTracks: Set<String>
        get() = prefs.getStringSet(KEY_TRACKS, DEFAULT_TRACKS)?.toSet() ?: DEFAULT_TRACKS
        set(value) {
            val nonEmpty = value.ifEmpty { DEFAULT_TRACKS }
            prefs.edit().putStringSet(KEY_TRACKS, nonEmpty).apply()
        }

    var notificationHour: Int
        get() = prefs.getInt(KEY_NOTIF_HOUR, 8)
        set(value) = prefs.edit().putInt(KEY_NOTIF_HOUR, value.coerceIn(0, 23)).apply()

    var notificationMinute: Int
        get() = prefs.getInt(KEY_NOTIF_MINUTE, 30)
        set(value) = prefs.edit().putInt(KEY_NOTIF_MINUTE, value.coerceIn(0, 59)).apply()

    var todayDate: String?
        get() = prefs.getString(KEY_TODAY_DATE, null)
        set(value) = prefs.edit().putString(KEY_TODAY_DATE, value).apply()

    var todayLessonId: String?
        get() = prefs.getString(KEY_TODAY_LESSON_ID, null)
        set(value) = prefs.edit().putString(KEY_TODAY_LESSON_ID, value).apply()

    var lastTrackIndex: Int
        get() = prefs.getInt(KEY_LAST_TRACK_INDEX, -1)
        set(value) = prefs.edit().putInt(KEY_LAST_TRACK_INDEX, value).apply()

    var todayLessonTitle: String?
        get() = prefs.getString(KEY_TODAY_LESSON_TITLE, null)
        set(value) = prefs.edit().putString(KEY_TODAY_LESSON_TITLE, value).apply()

    var todayLessonTrack: String?
        get() = prefs.getString(KEY_TODAY_LESSON_TRACK, null)
        set(value) = prefs.edit().putString(KEY_TODAY_LESSON_TRACK, value).apply()

    var firstLessonCompleted: Boolean
        get() = prefs.getBoolean(KEY_FIRST_LESSON_COMPLETED, false)
        set(value) = prefs.edit().putBoolean(KEY_FIRST_LESSON_COMPLETED, value).apply()

    var notificationPrompted: Boolean
        get() = prefs.getBoolean(KEY_NOTIFICATION_PROMPTED, false)
        set(value) = prefs.edit().putBoolean(KEY_NOTIFICATION_PROMPTED, value).apply()

    fun getReviewStage(lessonId: String): Int =
        prefs.getInt("$KEY_REVIEW_STAGE_PREFIX$lessonId", 0)

    fun setReviewStage(lessonId: String, stage: Int) {
        prefs.edit().putInt("$KEY_REVIEW_STAGE_PREFIX$lessonId", stage.coerceAtLeast(0)).apply()
    }

    companion object {
        val ALL_TRACKS = listOf("genai", "agentic-ai", "ai-models", "azure-aws-data-ai")
        private val DEFAULT_TRACKS = setOf("agentic-ai")

        private const val KEY_TRACKS = "selected_tracks"
        private const val KEY_NOTIF_HOUR = "notif_hour"
        private const val KEY_NOTIF_MINUTE = "notif_minute"
        private const val KEY_TODAY_DATE = "today_date"
        private const val KEY_TODAY_LESSON_ID = "today_lesson_id"
        private const val KEY_TODAY_LESSON_TITLE = "today_lesson_title"
        private const val KEY_TODAY_LESSON_TRACK = "today_lesson_track"
        private const val KEY_LAST_TRACK_INDEX = "last_track_index"
        private const val KEY_FIRST_LESSON_COMPLETED = "first_lesson_completed"
        private const val KEY_NOTIFICATION_PROMPTED = "notification_prompted"
        private const val KEY_REVIEW_STAGE_PREFIX = "review_stage_"
    }
}
