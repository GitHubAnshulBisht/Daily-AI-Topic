package com.aidailytopic.app

import com.aidailytopic.app.domain.ReviewScheduler
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate

class ReviewSchedulerTest {
    private val baseDate = LocalDate.of(2026, 12, 26)

    @Test
    fun schedulesOneSevenThirtyDayIntervalsThenCompletes() {
        val r1 = ReviewScheduler.onLessonCompleted(0, baseDate)
        assertEquals(1, r1.nextStage)
        assertEquals("2026-12-27", r1.nextReviewOn)

        val r2 = ReviewScheduler.onLessonCompleted(r1.nextStage, baseDate)
        assertEquals(2, r2.nextStage)
        assertEquals("2027-01-02", r2.nextReviewOn)

        val r3 = ReviewScheduler.onLessonCompleted(r2.nextStage, baseDate)
        assertEquals(3, r3.nextStage)
        assertEquals("2027-01-25", r3.nextReviewOn)

        val done = ReviewScheduler.onLessonCompleted(r3.nextStage, baseDate)
        assertEquals(3, done.nextStage)
        assertNull(done.nextReviewOn)
    }

    @Test
    fun wrongQuizResetsToOneDay() {
        val reset = ReviewScheduler.onQuizWrong(baseDate)
        assertEquals(1, reset.nextStage)
        assertEquals("2026-12-27", reset.nextReviewOn)
    }

    @Test
    fun isDueComparesIsoDates() {
        assertTrue(ReviewScheduler.isDue("2026-12-26", "2026-12-26"))
        assertTrue(ReviewScheduler.isDue("2026-12-25", "2026-12-26"))
        assertFalse(ReviewScheduler.isDue("2026-12-27", "2026-12-26"))
        assertFalse(ReviewScheduler.isDue(null, "2026-12-26"))
    }
}
