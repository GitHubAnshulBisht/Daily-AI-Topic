package com.aidailytopic.app.data.repository

import android.content.Context
import com.aidailytopic.app.BuildConfig
import com.aidailytopic.app.data.db.AppDatabase
import com.aidailytopic.app.data.db.ConceptEntity
import com.aidailytopic.app.data.db.LessonEntity
import com.aidailytopic.app.data.db.ProgressEntity
import com.aidailytopic.app.data.model.AzureAwsMapping
import com.aidailytopic.app.data.model.LessonDto
import com.aidailytopic.app.data.model.ProgressBackupDto
import com.aidailytopic.app.data.model.ProgressEntryBackupDto
import com.aidailytopic.app.data.model.QuizQuestion
import com.aidailytopic.app.data.model.SiteIndexDto
import com.aidailytopic.app.data.prefs.AppPreferences
import com.aidailytopic.app.domain.LessonSelector
import com.aidailytopic.app.domain.ReviewScheduler
import com.aidailytopic.app.domain.SelectableConcept
import com.aidailytopic.app.domain.SelectableLesson
import com.aidailytopic.app.domain.SelectionState
import com.aidailytopic.app.widget.TodayLessonWidgetProvider
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.withContext
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import java.time.Instant
import java.time.LocalDate

data class LessonWithProgress(
    val lesson: LessonEntity,
    val quiz: List<QuizQuestion>,
    val sourceUrls: List<String>,
    val progress: ProgressEntity?
)

class LessonRepository(
    private val context: Context,
    private val db: AppDatabase,
    private val prefs: AppPreferences
) {
    private val json = Json { ignoreUnknownKeys = true }

    fun observeHistory(): Flow<List<LessonWithProgress>> {
        return combine(
            db.lessonDao().observeAll(),
            db.progressDao().observeAll()
        ) { lessons, progressList ->
            val progressMap = progressList.associateBy { it.lessonId }
            lessons.map { entity -> toLessonWithProgress(entity, progressMap[entity.id]) }
        }
    }

    suspend fun ensureSeeded() = withContext(Dispatchers.IO) {
        if (db.lessonDao().getAllIds().isNotEmpty()) return@withContext
        runCatching {
            val indexText = context.assets.open("seed/index.json").bufferedReader().use { it.readText() }
            val index = json.decodeFromString<SiteIndexDto>(indexText)
            upsertConcepts(index)

            val entities = index.lessons.mapNotNull { entry ->
                runCatching {
                    val lessonText = context.assets.open("seed/${entry.path}")
                        .bufferedReader().use { it.readText() }
                    json.decodeFromString<LessonDto>(lessonText).toEntity()
                }.getOrNull()
            }
            if (entities.isNotEmpty()) {
                db.lessonDao().upsertAll(entities)
            }
        }
    }

    suspend fun syncFromRemote(): Result<Int> = withContext(Dispatchers.IO) {
        runCatching {
            val baseUrl = BuildConfig.LESSONS_BASE_URL.trimEnd('/') + "/"
            val indexText = fetchHttpsText("${baseUrl}index.json")
            val index = json.decodeFromString<SiteIndexDto>(indexText)
            upsertConcepts(index)

            val existingById = db.lessonDao().getAll().associateBy { it.id }
            var refreshedCount = 0
            val updatedLessons = index.lessons
                .mapNotNull { entry ->
                    val existing = existingById[entry.id]
                    val needsLessonFetch = existing == null || (existing.diagramPath == null && entry.diagramPath != null)
                    if (needsLessonFetch) {
                        runCatching {
                            val raw = fetchHttpsText("$baseUrl${entry.path.trimStart('/')}")
                            val dto = json.decodeFromString<LessonDto>(raw)
                            dto.diagramPath?.let { relPath ->
                                downloadDiagramIfMissing(baseUrl, relPath)
                            }
                            dto.toEntity()
                        }.getOrNull()
                    } else {
                        entry.diagramPath?.let { relPath ->
                            if (downloadDiagramIfMissing(baseUrl, relPath)) {
                                refreshedCount++
                            }
                        }
                        null
                    }
                }

            if (updatedLessons.isNotEmpty()) {
                db.lessonDao().upsertAll(updatedLessons)
            }
            updatedLessons.size + refreshedCount
        }
    }

    suspend fun getOrPickTodayLesson(currentDate: String = LocalDate.now().toString()): LessonWithProgress? =
        withContext(Dispatchers.IO) {
            ensureSeeded()
            val concepts = db.conceptDao().getAllOrdered().map {
                SelectableConcept(
                    id = it.id,
                    track = it.track,
                    prerequisites = decodeStringList(it.prerequisitesJson),
                    orderIndex = it.orderIndex
                )
            }
            val lessons = db.lessonDao().getAll()
            val selectableLessons = lessons.map {
                SelectableLesson(
                    id = it.id,
                    conceptId = it.conceptId,
                    track = it.track,
                    publishedOn = it.publishedOn
                )
            }
            val progressList = db.progressDao().getAll()
            val progressMap = progressList.associateBy { it.lessonId }
            val lessonById = lessons.associateBy { it.id }

            val completedLessonIds = progressList
                .filter { it.action == "read" || it.action == "known" }
                .map { it.lessonId }
                .toSet()
            val knownLessonIds = progressList
                .filter { it.action == "known" }
                .map { it.lessonId }
                .toSet()
            val dueReviewLessonIds = progressList
                .filter {
                    it.action != "known" && ReviewScheduler.isDue(it.nextReviewOn, currentDate)
                }
                .map { it.lessonId }
                .toSet()
            val completedConceptIds = completedLessonIds
                .mapNotNull { lessonById[it]?.conceptId }
                .toSet()

            val orderedSelectedTracks = AppPreferences.ALL_TRACKS.filter { it in prefs.selectedTracks }
            val result = LessonSelector.selectTodayLesson(
                currentDate = currentDate,
                selectedTracks = orderedSelectedTracks,
                concepts = concepts,
                lessons = selectableLessons,
                completedLessonIds = completedLessonIds,
                completedConceptIds = completedConceptIds,
                knownLessonIds = knownLessonIds,
                state = SelectionState(
                    todayDate = prefs.todayDate,
                    todayLessonId = prefs.todayLessonId,
                    lastTrackIndex = prefs.lastTrackIndex
                ),
                dueReviewLessonIds = dueReviewLessonIds
            )

            val picked = result.lesson ?: return@withContext null
            val entity = lessonById[picked.id] ?: return@withContext null
            prefs.todayDate = currentDate
            prefs.todayLessonId = picked.id
            prefs.todayLessonTitle = entity.title
            prefs.todayLessonTrack = entity.track
            prefs.lastTrackIndex = result.nextTrackIndex
            TodayLessonWidgetProvider.updateAll(context)

            val existingProgress = progressMap[picked.id]
            if (existingProgress == null) {
                val shown = ProgressEntity(
                    lessonId = picked.id,
                    shownAt = Instant.now().toString(),
                    readAt = null,
                    action = "shown",
                    nextReviewOn = null
                )
                db.progressDao().upsert(shown)
            }

            toLessonWithProgress(entity, db.progressDao().getByLessonId(picked.id))
        }

    suspend fun markRead(lessonId: String) = withContext(Dispatchers.IO) {
        val prev = db.progressDao().getByLessonId(lessonId)
        val now = Instant.now().toString()
        val stage = prefs.getReviewStage(lessonId)
        val decision = ReviewScheduler.onLessonCompleted(stage, LocalDate.now())
        prefs.setReviewStage(lessonId, decision.nextStage)
        db.progressDao().upsert(
            ProgressEntity(
                lessonId = lessonId,
                shownAt = prev?.shownAt ?: now,
                readAt = now,
                action = "read",
                nextReviewOn = decision.nextReviewOn
            )
        )
    }

    suspend fun markAlreadyKnowThis(
        lessonId: String,
        currentDate: String = LocalDate.now().toString()
    ): LessonWithProgress? = withContext(Dispatchers.IO) {
        val prev = db.progressDao().getByLessonId(lessonId)
        val now = Instant.now().toString()
        db.progressDao().upsert(
            ProgressEntity(
                lessonId = lessonId,
                shownAt = prev?.shownAt ?: now,
                readAt = now,
                action = "known",
                nextReviewOn = null
            )
        )
        // Force selecting the next eligible lesson immediately
        prefs.todayLessonId = null
        getOrPickTodayLesson(currentDate)
    }

    suspend fun toggleSaved(lessonId: String) = withContext(Dispatchers.IO) {
        val prev = db.progressDao().getByLessonId(lessonId)
        val now = Instant.now().toString()
        val nextAction = if (prev?.action == "saved") "read" else "saved"
        db.progressDao().upsert(
            ProgressEntity(
                lessonId = lessonId,
                shownAt = prev?.shownAt ?: now,
                readAt = prev?.readAt ?: now,
                action = nextAction,
                nextReviewOn = prev?.nextReviewOn
            )
        )
    }

    suspend fun recordQuizOutcome(lessonId: String, allCorrect: Boolean) = withContext(Dispatchers.IO) {
        val prev = db.progressDao().getByLessonId(lessonId)
        val now = Instant.now().toString()
        val today = LocalDate.now()
        val decision = if (!allCorrect) {
            ReviewScheduler.onQuizWrong(today)
        } else {
            ReviewScheduler.onLessonCompleted(prefs.getReviewStage(lessonId), today)
        }
        prefs.setReviewStage(lessonId, decision.nextStage)
        val nextAction = if (!allCorrect) "wrong" else (prev?.action?.takeIf { it != "shown" } ?: "read")
        db.progressDao().upsert(
            ProgressEntity(
                lessonId = lessonId,
                shownAt = prev?.shownAt ?: now,
                readAt = prev?.readAt ?: now,
                action = nextAction,
                nextReviewOn = decision.nextReviewOn
            )
        )
    }

    suspend fun exportProgressJson(): String = withContext(Dispatchers.IO) {
        val entries = db.progressDao().getAll().map {
            ProgressEntryBackupDto(
                lessonId = it.lessonId,
                shownAt = it.shownAt,
                readAt = it.readAt,
                action = it.action,
                nextReviewOn = it.nextReviewOn
            )
        }
        val backup = ProgressBackupDto(
            version = "1.0",
            exportedAt = Instant.now().toString(),
            selectedTracks = prefs.selectedTracks.sorted(),
            notificationHour = prefs.notificationHour,
            notificationMinute = prefs.notificationMinute,
            progress = entries
        )
        json.encodeToString(backup)
    }

    suspend fun importProgressJson(raw: String): Result<Int> = withContext(Dispatchers.IO) {
        runCatching {
            val backup = json.decodeFromString<ProgressBackupDto>(raw)
            if (backup.selectedTracks.isNotEmpty()) {
                val validTracks = backup.selectedTracks.filter { it in AppPreferences.ALL_TRACKS }.toSet()
                if (validTracks.isNotEmpty()) {
                    prefs.selectedTracks = validTracks
                }
            }
            prefs.notificationHour = backup.notificationHour
            prefs.notificationMinute = backup.notificationMinute
            backup.progress.forEach { entry ->
                db.progressDao().upsert(
                    ProgressEntity(
                        lessonId = entry.lessonId,
                        shownAt = entry.shownAt,
                        readAt = entry.readAt,
                        action = entry.action,
                        nextReviewOn = entry.nextReviewOn
                    )
                )
            }
            backup.progress.size
        }
    }

    private suspend fun upsertConcepts(index: SiteIndexDto) {
        val entities = index.concepts.map { c ->
            ConceptEntity(
                id = c.id,
                track = c.track,
                name = c.name,
                prerequisitesJson = json.encodeToString(c.prerequisites),
                orderIndex = c.order
            )
        }
        if (entities.isNotEmpty()) {
            db.conceptDao().upsertAll(entities)
        }
    }

    private fun toLessonWithProgress(entity: LessonEntity, progress: ProgressEntity?): LessonWithProgress {
        val quiz = runCatching { json.decodeFromString<List<QuizQuestion>>(entity.quizJson) }.getOrDefault(emptyList())
        val urls = decodeStringList(entity.sourceUrlsJson)
        return LessonWithProgress(entity, quiz, urls, progress)
    }

    private fun decodeStringList(raw: String): List<String> =
        runCatching { json.decodeFromString<List<String>>(raw) }.getOrDefault(emptyList())

    private fun LessonDto.toEntity(): LessonEntity = LessonEntity(
        id = id,
        conceptId = conceptId,
        track = track,
        type = type,
        updatesLessonId = updatesLessonId,
        title = title,
        what = what,
        why = why,
        example = example,
        whenNotToUse = whenNotToUse,
        azureMapping = azureAwsMapping.azure,
        awsMapping = azureAwsMapping.aws,
        deeper = deeper,
        diagramPath = diagramPath,
        quizJson = json.encodeToString(quiz),
        sourceUrlsJson = json.encodeToString(sourceUrls),
        publishedOn = publishedOn,
        version = version
    )

    private fun downloadDiagramIfMissing(baseUrl: String, relPath: String): Boolean {
        if (!relPath.startsWith("diagrams/") || !relPath.endsWith(".svg") || relPath.contains("..")) return false
        val target = File(context.filesDir, relPath)
        if (target.exists() && target.length() > 0L) return false
        return runCatching {
            val svgText = fetchHttpsText("$baseUrl${relPath.trimStart('/')}", accept = "image/svg+xml")
            target.parentFile?.mkdirs()
            val tmp = File(target.parentFile, "${target.name}.tmp")
            tmp.writeText(svgText, Charsets.UTF_8)
            tmp.renameTo(target)
        }.getOrDefault(false)
    }

    private fun fetchHttpsText(urlString: String, accept: String = "application/json"): String {
        val conn = (URL(urlString).openConnection() as HttpURLConnection).apply {
            connectTimeout = 10_000
            readTimeout = 15_000
            requestMethod = "GET"
            setRequestProperty("Accept", accept)
        }
        return conn.useInputStreamText()
    }

    private fun HttpURLConnection.useInputStreamText(): String {
        try {
            if (responseCode !in 200..299) {
                throw IllegalStateException("HTTP $responseCode from $url")
            }
            return inputStream.bufferedReader().use { it.readText() }
        } finally {
            disconnect()
        }
    }
}
