package com.aidailytopic.app

import com.aidailytopic.app.data.model.LessonDto
import com.aidailytopic.app.data.model.ProgressBackupDto
import com.aidailytopic.app.data.model.ProgressEntryBackupDto
import com.aidailytopic.app.data.model.SiteIndexDto
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Test

class LessonSerializationTest {
    private val json = Json { ignoreUnknownKeys = true }

    @Test
    fun parsesLessonAndIndexJson() {
        val rawLesson = """
        {
          "id": "agentic-ai__workflow-vs-agent__2026-12-25",
          "concept_id": "workflow-vs-agent",
          "track": "agentic-ai",
          "type": "concept",
          "title": "Workflows vs. Autonomous Agents",
          "what": "Workflows use fixed paths.",
          "why": "Lower latency and cost.",
          "example": "SELECT 1;",
          "when_not_to_use": "Fixed ETL.",
          "azure_aws_mapping": { "azure": "Azure AI", "aws": "Bedrock" },
          "deeper": "Deep architecture notes.",
          "quiz": [
            { "question": "Q1", "options": ["A", "B", "C"], "answer_index": 0, "explanation": "A" },
            { "question": "Q2", "options": ["A", "B", "C"], "answer_index": 1, "explanation": "B" },
            { "question": "Q3", "options": ["A", "B", "C"], "answer_index": 2, "explanation": "C" }
          ],
          "source_urls": ["https://www.anthropic.com/engineering/building-effective-agents"],
          "published_on": "2026-12-25",
          "version": "1.0"
        }
        """.trimIndent()

        val lesson = json.decodeFromString<LessonDto>(rawLesson)
        assertEquals("workflow-vs-agent", lesson.conceptId)
        assertEquals(3, lesson.quiz.size)
        assertEquals("Deep architecture notes.", lesson.deeper)

        val rawIndex = """
        {
          "version": "1.0",
          "tracks": ["agentic-ai"],
          "concepts": [{ "id": "workflow-vs-agent", "track": "agentic-ai", "name": "Workflows", "prerequisites": [], "order": 0 }],
          "lessons": [{ "id": "agentic-ai__workflow-vs-agent__2026-12-25", "concept_id": "workflow-vs-agent", "track": "agentic-ai", "type": "concept", "title": "Workflows vs. Autonomous Agents", "published_on": "2026-12-25", "path": "lessons/agentic-ai/agentic-ai__workflow-vs-agent__2026-12-25.json" }]
        }
        """.trimIndent()

        val index = json.decodeFromString<SiteIndexDto>(rawIndex)
        assertEquals(1, index.lessons.size)
        assertEquals(1, index.concepts.size)
    }

    @Test
    fun roundTripsProgressBackupJson() {
        val backup = ProgressBackupDto(
            version = "1.0",
            exportedAt = "2026-12-26T00:00:00Z",
            selectedTracks = listOf("agentic-ai", "genai"),
            notificationHour = 7,
            notificationMinute = 45,
            progress = listOf(
                ProgressEntryBackupDto(
                    lessonId = "agentic-ai__workflow-vs-agent__2026-12-25",
                    shownAt = "2026-12-25T08:00:00Z",
                    readAt = "2026-12-25T08:18:00Z",
                    action = "wrong",
                    nextReviewOn = "2026-12-28"
                )
            )
        )
        val encoded = json.encodeToString(backup)
        val decoded = json.decodeFromString<ProgressBackupDto>(encoded)
        assertEquals(backup, decoded)
    }
}
