package com.aidailytopic.app.data.model

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class AzureAwsMapping(
    val azure: String,
    val aws: String
)

@Serializable
data class QuizQuestion(
    val question: String,
    val options: List<String>,
    @SerialName("answer_index") val answerIndex: Int,
    val explanation: String
)

@Serializable
data class LessonDto(
    val id: String,
    @SerialName("concept_id") val conceptId: String,
    val track: String,
    val type: String,
    @SerialName("updates_lesson_id") val updatesLessonId: String? = null,
    val title: String,
    val what: String,
    val why: String,
    val example: String,
    @SerialName("when_not_to_use") val whenNotToUse: String,
    @SerialName("azure_aws_mapping") val azureAwsMapping: AzureAwsMapping,
    val deeper: String,
    @SerialName("diagram_path") val diagramPath: String? = null,
    val quiz: List<QuizQuestion>,
    @SerialName("source_urls") val sourceUrls: List<String>,
    @SerialName("published_on") val publishedOn: String,
    val version: String
)

@Serializable
data class ConceptIndexDto(
    val id: String,
    val track: String,
    val name: String,
    val prerequisites: List<String> = emptyList(),
    val order: Int = 0
)

@Serializable
data class LessonIndexEntryDto(
    val id: String,
    @SerialName("concept_id") val conceptId: String,
    val track: String,
    val type: String,
    val title: String,
    @SerialName("published_on") val publishedOn: String,
    val path: String,
    @SerialName("diagram_path") val diagramPath: String? = null
)

@Serializable
data class SiteIndexDto(
    val version: String,
    @SerialName("generated_at") val generatedAt: String = "",
    val tracks: List<String> = emptyList(),
    val concepts: List<ConceptIndexDto> = emptyList(),
    val lessons: List<LessonIndexEntryDto> = emptyList()
)

@Serializable
data class ProgressEntryBackupDto(
    @SerialName("lesson_id") val lessonId: String,
    @SerialName("shown_at") val shownAt: String,
    @SerialName("read_at") val readAt: String? = null,
    val action: String,
    @SerialName("next_review_on") val nextReviewOn: String? = null
)

@Serializable
data class ProgressBackupDto(
    val version: String = "1.0",
    @SerialName("exported_at") val exportedAt: String = "",
    @SerialName("selected_tracks") val selectedTracks: List<String> = emptyList(),
    @SerialName("notification_hour") val notificationHour: Int = 8,
    @SerialName("notification_minute") val notificationMinute: Int = 30,
    val progress: List<ProgressEntryBackupDto> = emptyList()
)
