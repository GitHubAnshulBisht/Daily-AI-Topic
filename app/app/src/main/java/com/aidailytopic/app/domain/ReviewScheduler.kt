package com.aidailytopic.app.domain

import java.time.LocalDate

data class ReviewDecision(
    val nextStage: Int,
    val nextReviewOn: String?
)

/**
 * Spaced-repetition scheduler for 1, 7, and 30 day reviews.
 * Stage 0 -> next review in 1 day (stage 1)
 * Stage 1 -> next review in 7 days (stage 2)
 * Stage 2 -> next review in 30 days (stage 3)
 * Stage >= 3 -> completed (no further review scheduled)
 * Any wrong quiz answer resets the lesson to stage 1 (+1 day).
 */
object ReviewScheduler {
    val INTERVAL_DAYS = listOf(1L, 7L, 30L)

    fun onLessonCompleted(currentStage: Int, today: LocalDate): ReviewDecision {
        val safeStage = currentStage.coerceAtLeast(0)
        return if (safeStage >= INTERVAL_DAYS.size) {
            ReviewDecision(nextStage = INTERVAL_DAYS.size, nextReviewOn = null)
        } else {
            val days = INTERVAL_DAYS[safeStage]
            ReviewDecision(
                nextStage = safeStage + 1,
                nextReviewOn = today.plusDays(days).toString()
            )
        }
    }

    fun onQuizWrong(today: LocalDate): ReviewDecision {
        return ReviewDecision(
            nextStage = 1,
            nextReviewOn = today.plusDays(INTERVAL_DAYS[0]).toString()
        )
    }

    fun isDue(nextReviewOn: String?, todayIso: String): Boolean {
        return !nextReviewOn.isNullOrBlank() && nextReviewOn <= todayIso
    }
}
