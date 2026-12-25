package com.aidailytopic.app

import com.aidailytopic.app.domain.LessonSelector
import com.aidailytopic.app.domain.SelectableConcept
import com.aidailytopic.app.domain.SelectableLesson
import com.aidailytopic.app.domain.SelectionState
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Test

class LessonSelectorTest {

    private val concepts = listOf(
        SelectableConcept("c1", "agentic-ai", emptyList(), 0),
        SelectableConcept("c2", "agentic-ai", listOf("c1"), 1),
        SelectableConcept("g1", "genai", emptyList(), 0)
    )

    private val lessons = listOf(
        SelectableLesson("l2", "c2", "agentic-ai", "2026-12-25"),
        SelectableLesson("l1", "c1", "agentic-ai", "2026-12-25"),
        SelectableLesson("lg1", "g1", "genai", "2026-12-25")
    )

    @Test
    fun selectsInPrerequisiteOrder() {
        val result = LessonSelector.selectTodayLesson(
            currentDate = "2026-12-26",
            selectedTracks = listOf("agentic-ai"),
            concepts = concepts,
            lessons = lessons,
            completedLessonIds = emptySet(),
            completedConceptIds = emptySet(),
            knownLessonIds = emptySet(),
            state = SelectionState(null, null, -1)
        )
        assertEquals("l1", result.lesson?.id)
    }

    @Test
    fun reopeningSameDayShowsSameLesson() {
        val result = LessonSelector.selectTodayLesson(
            currentDate = "2026-12-26",
            selectedTracks = listOf("agentic-ai", "genai"),
            concepts = concepts,
            lessons = lessons,
            completedLessonIds = emptySet(),
            completedConceptIds = emptySet(),
            knownLessonIds = emptySet(),
            state = SelectionState("2026-12-26", "l1", 0)
        )
        assertEquals("l1", result.lesson?.id)
    }

    @Test
    fun alreadyKnowThisAdvancesImmediately() {
        val result = LessonSelector.selectTodayLesson(
            currentDate = "2026-12-26",
            selectedTracks = listOf("agentic-ai"),
            concepts = concepts,
            lessons = lessons,
            completedLessonIds = setOf("l1"),
            completedConceptIds = setOf("c1"),
            knownLessonIds = setOf("l1"),
            state = SelectionState("2026-12-26", null, 0)
        )
        assertEquals("l2", result.lesson?.id)
    }

    @Test
    fun rotatesAcrossSelectedTracks() {
        val day1 = LessonSelector.selectTodayLesson(
            currentDate = "2026-12-26",
            selectedTracks = listOf("genai", "agentic-ai"),
            concepts = concepts,
            lessons = lessons,
            completedLessonIds = emptySet(),
            completedConceptIds = emptySet(),
            knownLessonIds = emptySet(),
            state = SelectionState(null, null, -1)
        )
        assertNotNull(day1.lesson)
        assertEquals("genai", day1.lesson?.track)

        val day2 = LessonSelector.selectTodayLesson(
            currentDate = "2026-12-27",
            selectedTracks = listOf("genai", "agentic-ai"),
            concepts = concepts,
            lessons = lessons,
            completedLessonIds = setOf(day1.lesson!!.id),
            completedConceptIds = setOf(day1.lesson!!.conceptId),
            knownLessonIds = emptySet(),
            state = SelectionState("2026-12-26", day1.lesson!!.id, day1.nextTrackIndex)
        )
        assertEquals("agentic-ai", day2.lesson?.track)
    }

    @Test
    fun resurfacesDueWrongReviewLesson() {
        val result = LessonSelector.selectTodayLesson(
            currentDate = "2026-12-29",
            selectedTracks = listOf("agentic-ai"),
            concepts = concepts,
            lessons = lessons,
            completedLessonIds = setOf("l1"),
            completedConceptIds = setOf("c1"),
            knownLessonIds = emptySet(),
            state = SelectionState("2026-12-28", "l1", 0),
            dueReviewLessonIds = setOf("l1")
        )
        assertEquals("l1", result.lesson?.id)
    }
}
