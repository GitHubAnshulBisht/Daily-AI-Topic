package com.aidailytopic.app.data.db

import androidx.room.ColumnInfo
import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "lessons")
data class LessonEntity(
    @PrimaryKey val id: String,
    @ColumnInfo(name = "concept_id") val conceptId: String,
    val track: String,
    val type: String,
    @ColumnInfo(name = "updates_lesson_id") val updatesLessonId: String?,
    val title: String,
    val what: String,
    val why: String,
    val example: String,
    @ColumnInfo(name = "when_not_to_use") val whenNotToUse: String,
    @ColumnInfo(name = "azure_mapping") val azureMapping: String,
    @ColumnInfo(name = "aws_mapping") val awsMapping: String,
    val deeper: String,
    @ColumnInfo(name = "diagram_path") val diagramPath: String? = null,
    @ColumnInfo(name = "quiz_json") val quizJson: String,
    @ColumnInfo(name = "source_urls_json") val sourceUrlsJson: String,
    @ColumnInfo(name = "published_on") val publishedOn: String,
    val version: String
)

@Entity(tableName = "concepts")
data class ConceptEntity(
    @PrimaryKey val id: String,
    val track: String,
    val name: String,
    @ColumnInfo(name = "prerequisites_json") val prerequisitesJson: String,
    @ColumnInfo(name = "order_index") val orderIndex: Int
)

@Entity(tableName = "progress")
data class ProgressEntity(
    @PrimaryKey @ColumnInfo(name = "lesson_id") val lessonId: String,
    @ColumnInfo(name = "shown_at") val shownAt: String,
    @ColumnInfo(name = "read_at") val readAt: String?,
    val action: String, // read | known | saved | wrong
    @ColumnInfo(name = "next_review_on") val nextReviewOn: String?
)
