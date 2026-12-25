package com.aidailytopic.app.domain

data class SelectableConcept(
    val id: String,
    val track: String,
    val prerequisites: List<String>,
    val orderIndex: Int
)

data class SelectableLesson(
    val id: String,
    val conceptId: String,
    val track: String,
    val publishedOn: String
)

data class SelectionState(
    val todayDate: String?,
    val todayLessonId: String?,
    val lastTrackIndex: Int
)

data class SelectionResult(
    val lesson: SelectableLesson?,
    val nextTrackIndex: Int
)

object LessonSelector {
    private val COMPLETED_ACTIONS = setOf("read", "known")

    /**
     * Pick today's lesson:
     * 1. If todayDate == currentDate and todayLessonId is still valid (and not marked "known"),
     *    keep showing the same lesson on reopen.
     * 2. Otherwise rotate across selectedTracks in order, picking the first uncompleted lesson
     *    whose concept prerequisites are satisfied (all in completedConceptIds).
     */
    fun selectTodayLesson(
        currentDate: String,
        selectedTracks: List<String>,
        concepts: List<SelectableConcept>,
        lessons: List<SelectableLesson>,
        completedLessonIds: Set<String>,
        completedConceptIds: Set<String>,
        knownLessonIds: Set<String>,
        state: SelectionState,
        dueReviewLessonIds: Set<String> = emptySet()
    ): SelectionResult {
        if (state.todayDate == currentDate && state.todayLessonId != null) {
            val existing = lessons.firstOrNull { it.id == state.todayLessonId }
            if (existing != null && existing.id !in knownLessonIds) {
                return SelectionResult(existing, state.lastTrackIndex)
            }
        }

        if (selectedTracks.isEmpty() || lessons.isEmpty()) {
            return SelectionResult(null, state.lastTrackIndex)
        }

        // Resurface a "wrong" lesson whose next_review_on <= currentDate
        if (dueReviewLessonIds.isNotEmpty()) {
            val reviewCandidate = lessons
                .filter { it.id in dueReviewLessonIds && it.id !in knownLessonIds && it.track in selectedTracks }
                .minByOrNull { it.publishedOn }
            if (reviewCandidate != null) {
                val trackIdx = selectedTracks.indexOf(reviewCandidate.track).takeIf { it >= 0 } ?: state.lastTrackIndex
                return SelectionResult(reviewCandidate, trackIdx)
            }
        }

        val conceptOrder = concepts.associateBy { it.id }
        val remainingLessons = lessons.filter { it.id !in completedLessonIds }
        if (remainingLessons.isEmpty()) {
            return SelectionResult(null, state.lastTrackIndex)
        }

        val trackCount = selectedTracks.size
        val startIdx = ((state.lastTrackIndex + 1) % trackCount + trackCount) % trackCount

        // Try each selected track in rotation order
        for (offset in 0 until trackCount) {
            val idx = (startIdx + offset) % trackCount
            val track = selectedTracks[idx]
            val trackLessons = remainingLessons.filter { it.track == track }
            val picked = pickByPrerequisite(trackLessons, conceptOrder, completedConceptIds)
            if (picked != null) {
                return SelectionResult(picked, idx)
            }
        }

        // Fallback: any eligible lesson across remaining
        val fallback = pickByPrerequisite(remainingLessons, conceptOrder, completedConceptIds)
        return SelectionResult(fallback, startIdx)
    }

    private fun pickByPrerequisite(
        candidates: List<SelectableLesson>,
        conceptMap: Map<String, SelectableConcept>,
        completedConceptIds: Set<String>
    ): SelectableLesson? {
        if (candidates.isEmpty()) return null
        val sorted = candidates.sortedWith(
            compareBy<SelectableLesson>(
                { conceptMap[it.conceptId]?.orderIndex ?: Int.MAX_VALUE },
                { it.publishedOn },
                { it.id }
            )
        )
        return sorted.firstOrNull { lesson ->
            val prereqs = conceptMap[lesson.conceptId]?.prerequisites.orEmpty()
            prereqs.all { it in completedConceptIds }
        } ?: sorted.firstOrNull()
    }
}
