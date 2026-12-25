package com.aidailytopic.app

import android.Manifest
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.History
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.Today
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.core.content.ContextCompat
import androidx.lifecycle.lifecycleScope
import com.aidailytopic.app.data.repository.LessonWithProgress
import com.aidailytopic.app.ui.HistoryScreen
import com.aidailytopic.app.ui.SettingsScreen
import com.aidailytopic.app.ui.TodayScreen
import com.aidailytopic.app.work.DailyAlarmScheduler
import com.aidailytopic.app.work.NotificationHelper
import kotlinx.coroutines.launch

class MainActivity : ComponentActivity() {
    private val requestNotificationPermission =
        registerForActivityResult(ActivityResultContracts.RequestPermission()) { _ -> }

    private var onBackupStatus: ((String) -> Unit)? = null
    private var onImportCompleted: (() -> Unit)? = null

    private val exportLauncher =
        registerForActivityResult(ActivityResultContracts.CreateDocument("application/json")) { uri: Uri? ->
            if (uri == null) return@registerForActivityResult
            val app = application as DailyTopicApp
            lifecycleScope.launch {
                runCatching {
                    val jsonText = app.repository.exportProgressJson()
                    contentResolver.openOutputStream(uri)?.use { out ->
                        out.write(jsonText.toByteArray(Charsets.UTF_8))
                    } ?: error("Could not open output stream")
                }.onSuccess {
                    onBackupStatus?.invoke("Progress exported successfully.")
                }.onFailure { err ->
                    onBackupStatus?.invoke("Export failed: ${err.message}")
                }
            }
        }

    private val importLauncher =
        registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri: Uri? ->
            if (uri == null) return@registerForActivityResult
            val app = application as DailyTopicApp
            lifecycleScope.launch {
                val raw = runCatching {
                    contentResolver.openInputStream(uri)?.bufferedReader()?.use { it.readText() }
                        ?: error("Could not read selected file")
                }.getOrElse { err ->
                    onBackupStatus?.invoke("Import failed: ${err.message}")
                    return@launch
                }

                app.repository.importProgressJson(raw)
                    .onSuccess { count ->
                        DailyAlarmScheduler.scheduleNext(
                            this@MainActivity,
                            app.preferences.notificationHour,
                            app.preferences.notificationMinute
                        )
                        onBackupStatus?.invoke("Imported $count progress entries.")
                        onImportCompleted?.invoke()
                    }
                    .onFailure { err ->
                        onBackupStatus?.invoke("Import failed: ${err.message}")
                    }
            }
        }

    fun maybePromptNotificationPermissionAfterFirstLesson() {
        val app = application as DailyTopicApp
        if (app.preferences.notificationPrompted) return
        app.preferences.firstLessonCompleted = true
        app.preferences.notificationPrompted = true

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            val granted = ContextCompat.checkSelfPermission(
                this,
                Manifest.permission.POST_NOTIFICATIONS
            ) == PackageManager.PERMISSION_GRANTED
            if (!granted) {
                requestNotificationPermission.launch(Manifest.permission.POST_NOTIFICATIONS)
            }
        }
    }

    fun sendTestNotification() {
        val app = application as DailyTopicApp
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            val granted = ContextCompat.checkSelfPermission(
                this,
                Manifest.permission.POST_NOTIFICATIONS
            ) == PackageManager.PERMISSION_GRANTED
            if (!granted) {
                requestNotificationPermission.launch(Manifest.permission.POST_NOTIFICATIONS)
                return
            }
        }
        val title = app.preferences.todayLessonTitle ?: "AI Daily Topic"
        NotificationHelper.showDailyNotification(
            this,
            title = "Test: $title",
            body = "Notifications are working (battery-saver safe)."
        )
    }

    fun launchExport() {
        exportLauncher.launch("ai-daily-topic-progress.json")
    }

    fun launchImport() {
        importLauncher.launch(arrayOf("application/json", "text/plain"))
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val app = application as DailyTopicApp
        setContent {
            MaterialTheme {
                DailyTopicRoot(
                    app = app,
                    activity = this,
                    registerCallbacks = { statusCb, importCb ->
                        onBackupStatus = statusCb
                        onImportCompleted = importCb
                    }
                )
            }
        }
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun DailyTopicRoot(
    app: DailyTopicApp,
    activity: MainActivity,
    registerCallbacks: ((String) -> Unit, () -> Unit) -> Unit
) {
    val scope = rememberCoroutineScope()
    var selectedTab by remember { mutableIntStateOf(0) }
    var todayLesson by remember { mutableStateOf<LessonWithProgress?>(null) }
    var isLoadingToday by remember { mutableStateOf(true) }
    var selectedTracks by remember { mutableStateOf(app.preferences.selectedTracks) }
    var notifHour by remember { mutableIntStateOf(app.preferences.notificationHour) }
    var notifMinute by remember { mutableIntStateOf(app.preferences.notificationMinute) }
    var syncStatus by remember { mutableStateOf<String?>(null) }
    var backupStatus by remember { mutableStateOf<String?>(null) }

    val history by app.repository.observeHistory().collectAsState(initial = emptyList())

    LaunchedEffect(Unit) {
        registerCallbacks(
            { msg -> backupStatus = msg },
            {
                scope.launch {
                    selectedTracks = app.preferences.selectedTracks
                    notifHour = app.preferences.notificationHour
                    notifMinute = app.preferences.notificationMinute
                    todayLesson = app.repository.getOrPickTodayLesson()
                }
            }
        )
        isLoadingToday = true
        todayLesson = app.repository.getOrPickTodayLesson()
        isLoadingToday = false
        // Best-effort background sync; if offline, Room seed remains active.
        app.repository.syncFromRemote().onSuccess { count ->
            if (count > 0) {
                todayLesson = app.repository.getOrPickTodayLesson()
            }
        }
    }

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Text(
                        when (selectedTab) {
                            0 -> "Today's Topic"
                            1 -> "History"
                            else -> "Settings"
                        }
                    )
                }
            )
        },
        bottomBar = {
            NavigationBar {
                NavigationBarItem(
                    selected = selectedTab == 0,
                    onClick = { selectedTab = 0 },
                    icon = { Icon(Icons.Default.Today, contentDescription = "Today") },
                    label = { Text("Today") }
                )
                NavigationBarItem(
                    selected = selectedTab == 1,
                    onClick = { selectedTab = 1 },
                    icon = { Icon(Icons.Default.History, contentDescription = "History") },
                    label = { Text("History") }
                )
                NavigationBarItem(
                    selected = selectedTab == 2,
                    onClick = { selectedTab = 2 },
                    icon = { Icon(Icons.Default.Settings, contentDescription = "Settings") },
                    label = { Text("Settings") }
                )
            }
        }
    ) { padding ->
        Box(modifier = Modifier.padding(padding)) {
            when (selectedTab) {
                0 -> TodayScreen(
                    lessonWithProgress = todayLesson,
                    isLoading = isLoadingToday,
                    onMarkRead = { id ->
                        scope.launch {
                            app.repository.markRead(id)
                            todayLesson = app.repository.getOrPickTodayLesson()
                            // Ask Android 13+ notification permission after the first lesson
                            activity.maybePromptNotificationPermissionAfterFirstLesson()
                        }
                    },
                    onAlreadyKnowThis = { id ->
                        scope.launch {
                            todayLesson = app.repository.markAlreadyKnowThis(id)
                            activity.maybePromptNotificationPermissionAfterFirstLesson()
                        }
                    },
                    onToggleSave = { id ->
                        scope.launch {
                            app.repository.toggleSaved(id)
                            todayLesson = app.repository.getOrPickTodayLesson()
                        }
                    },
                    onQuizCompleted = { id, allCorrect ->
                        scope.launch {
                            app.repository.recordQuizOutcome(id, allCorrect)
                            todayLesson = app.repository.getOrPickTodayLesson()
                            activity.maybePromptNotificationPermissionAfterFirstLesson()
                        }
                    }
                )

                1 -> HistoryScreen(
                    items = history,
                    onMarkRead = { id -> scope.launch { app.repository.markRead(id) } },
                    onToggleSave = { id -> scope.launch { app.repository.toggleSaved(id) } },
                    onQuizCompleted = { id, allCorrect ->
                        scope.launch { app.repository.recordQuizOutcome(id, allCorrect) }
                    }
                )

                2 -> SettingsScreen(
                    selectedTracks = selectedTracks,
                    notificationHour = notifHour,
                    notificationMinute = notifMinute,
                    syncStatus = syncStatus,
                    backupStatus = backupStatus,
                    onToggleTrack = { track ->
                        val next = if (track in selectedTracks) {
                            (selectedTracks - track).ifEmpty { selectedTracks }
                        } else {
                            selectedTracks + track
                        }
                        selectedTracks = next
                        app.preferences.selectedTracks = next
                    },
                    onUpdateNotificationTime = { hour, minute ->
                        notifHour = hour
                        notifMinute = minute
                        app.preferences.notificationHour = hour
                        app.preferences.notificationMinute = minute
                        DailyAlarmScheduler.scheduleNext(app, hour, minute)
                    },
                    onSendTestNotification = {
                        activity.sendTestNotification()
                    },
                    onSyncNow = {
                        scope.launch {
                            syncStatus = "Syncing..."
                            app.repository.syncFromRemote()
                                .onSuccess { added ->
                                    syncStatus = "Synced ($added new lessons)"
                                    todayLesson = app.repository.getOrPickTodayLesson()
                                }
                                .onFailure { err ->
                                    syncStatus = "Offline or unreachable (${err.message ?: "error"})"
                                }
                        }
                    },
                    onExportProgress = { activity.launchExport() },
                    onImportProgress = { activity.launchImport() }
                )
            }
        }
    }
}
