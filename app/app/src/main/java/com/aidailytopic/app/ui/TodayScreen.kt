package com.aidailytopic.app.ui

import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Canvas
import android.net.Uri
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.aidailytopic.app.data.repository.LessonWithProgress
import com.caverock.androidsvg.SVG
import java.io.File

@Composable
fun TodayScreen(
    lessonWithProgress: LessonWithProgress?,
    isLoading: Boolean,
    onMarkRead: (String) -> Unit,
    onAlreadyKnowThis: (String) -> Unit,
    onToggleSave: (String) -> Unit,
    onQuizCompleted: (String, Boolean) -> Unit
) {
    if (isLoading) {
        Column(
            modifier = Modifier.fillMaxSize().padding(24.dp),
            verticalArrangement = Arrangement.Center,
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Text("Loading today's lesson...", style = MaterialTheme.typography.bodyLarge)
        }
        return
    }

    if (lessonWithProgress == null) {
        Column(
            modifier = Modifier.fillMaxSize().padding(24.dp),
            verticalArrangement = Arrangement.Center,
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            Text("All caught up!", style = MaterialTheme.typography.headlineSmall)
            Spacer(Modifier.height(8.dp))
            Text(
                "No remaining lessons for your selected tracks. Sync in Settings or enable more tracks.",
                style = MaterialTheme.typography.bodyMedium
            )
        }
        return
    }

    LessonDetailView(
        item = lessonWithProgress,
        showTodayActions = true,
        onMarkRead = onMarkRead,
        onAlreadyKnowThis = onAlreadyKnowThis,
        onToggleSave = onToggleSave,
        onQuizCompleted = onQuizCompleted
    )
}

@Composable
fun LessonDetailView(
    item: LessonWithProgress,
    showTodayActions: Boolean,
    onMarkRead: (String) -> Unit,
    onAlreadyKnowThis: (String) -> Unit,
    onToggleSave: (String) -> Unit,
    onQuizCompleted: (String, Boolean) -> Unit
) {
    val context = LocalContext.current
    val lesson = item.lesson
    var showDeeper by remember(lesson.id) { mutableStateOf(false) }
    val selectedAnswers = remember(lesson.id) { mutableStateMapOf<Int, Int>() }
    var quizSubmitted by remember(lesson.id) { mutableStateOf(false) }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            AssistChip(onClick = {}, label = { Text(lesson.track) })
            AssistChip(onClick = {}, label = { Text(lesson.type) })
            item.progress?.action?.takeIf { it != "shown" }?.let { action ->
                AssistChip(onClick = {}, label = { Text(action) })
            }
        }

        Text(
            text = lesson.title,
            style = MaterialTheme.typography.headlineSmall,
            fontWeight = FontWeight.Bold
        )

        if (showTodayActions) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                Button(
                    onClick = { onMarkRead(lesson.id) },
                    modifier = Modifier.weight(1f)
                ) {
                    Text(if (item.progress?.action == "read") "Read" else "Mark as read")
                }
                OutlinedButton(
                    onClick = { onAlreadyKnowThis(lesson.id) },
                    modifier = Modifier.weight(1f)
                ) {
                    Text("Already know this")
                }
            }
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween
            ) {
                TextButton(onClick = { onToggleSave(lesson.id) }) {
                    Text(if (item.progress?.action == "saved") "Saved" else "Save for later")
                }
                Text(
                    text = "Published ${lesson.publishedOn}",
                    style = MaterialTheme.typography.labelMedium,
                    modifier = Modifier.align(Alignment.CenterVertically)
                )
            }
        }

        SectionCard("What it is", lesson.what)

        lesson.diagramPath?.takeIf { it.isNotBlank() }?.let { relPath ->
            DiagramCard(diagramPath = relPath, title = lesson.title)
        }

        SectionCard("Why it matters", lesson.why)

        Card(modifier = Modifier.fillMaxWidth()) {
            Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text("Example", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                Surface(
                    color = MaterialTheme.colorScheme.surfaceVariant,
                    shape = MaterialTheme.shapes.small,
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text(
                        text = lesson.example,
                        style = MaterialTheme.typography.bodySmall.copy(fontFamily = FontFamily.Monospace),
                        modifier = Modifier.padding(10.dp)
                    )
                }
            }
        }

        SectionCard("When not to use", lesson.whenNotToUse)

        Card(modifier = Modifier.fillMaxWidth()) {
            Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text("Azure & AWS Mapping", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                Text("Azure: ${lesson.azureMapping}", style = MaterialTheme.typography.bodyMedium)
                HorizontalDivider(modifier = Modifier.padding(vertical = 4.dp))
                Text("AWS: ${lesson.awsMapping}", style = MaterialTheme.typography.bodyMedium)
            }
        }

        OutlinedButton(
            onClick = { showDeeper = !showDeeper },
            modifier = Modifier.fillMaxWidth()
        ) {
            Text(if (showDeeper) "Hide deeper details" else "Go deeper")
        }

        if (showDeeper) {
            Card(
                colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.secondaryContainer),
                modifier = Modifier.fillMaxWidth()
            ) {
                Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text("Go Deeper", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                    Text(lesson.deeper, style = MaterialTheme.typography.bodyMedium)
                }
            }
        }

        if (item.quiz.isNotEmpty()) {
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("Quick Check (3 Questions)", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                    item.quiz.forEachIndexed { qIdx, q ->
                        Text("${qIdx + 1}. ${q.question}", style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.Medium)
                        q.options.forEachIndexed { optIdx, opt ->
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                modifier = Modifier.fillMaxWidth()
                            ) {
                                RadioButton(
                                    selected = selectedAnswers[qIdx] == optIdx,
                                    onClick = { selectedAnswers[qIdx] = optIdx }
                                )
                                Text(opt, style = MaterialTheme.typography.bodySmall)
                            }
                        }
                        if (quizSubmitted) {
                            val chosen = selectedAnswers[qIdx]
                            val isCorrect = chosen == q.answerIndex
                            Text(
                                text = (if (isCorrect) "Correct: " else "Review: ") + q.explanation,
                                style = MaterialTheme.typography.bodySmall,
                                color = if (isCorrect) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.error
                            )
                        }
                    }
                    Button(
                        onClick = {
                            quizSubmitted = true
                            val allCorrect = item.quiz.indices.all { idx ->
                                selectedAnswers[idx] == item.quiz[idx].answerIndex
                            }
                            onQuizCompleted(lesson.id, allCorrect)
                        },
                        enabled = selectedAnswers.size == item.quiz.size
                    ) {
                        Text("Check Answers")
                    }
                }
            }
        }

        if (item.sourceUrls.isNotEmpty()) {
            Card(modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text("Official Sources", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                    item.sourceUrls.forEach { url ->
                        TextButton(
                            onClick = {
                                if (url.startsWith("https://")) {
                                    runCatching {
                                        val intent = Intent(Intent.ACTION_VIEW, Uri.parse(url))
                                        context.startActivity(intent)
                                    }
                                }
                            }
                        ) {
                            Text(url, style = MaterialTheme.typography.bodySmall)
                        }
                    }
                }
            }
        }

        Spacer(Modifier.height(16.dp))
    }
}

@Composable
private fun DiagramCard(diagramPath: String, title: String) {
    val context = LocalContext.current
    val result = remember(diagramPath) {
        runCatching {
            val cachedFile = File(context.filesDir, diagramPath)
            val svgText = if (cachedFile.exists() && cachedFile.length() > 0L) {
                cachedFile.readText(Charsets.UTF_8)
            } else {
                context.assets.open("seed/${diagramPath.trimStart('/')}")
                    .bufferedReader(Charsets.UTF_8)
                    .use { it.readText() }
            }
            val svg = SVG.getFromString(svgText)
            val vb = svg.documentViewBox
            val docW = (vb?.width() ?: svg.documentWidth).takeIf { it > 0f } ?: 760f
            val docH = (vb?.height() ?: svg.documentHeight).takeIf { it > 0f } ?: 480f
            val scale = 2f
            val bmpW = (docW * scale).toInt().coerceIn(320, 1800)
            val bmpH = (docH * scale).toInt().coerceIn(200, 2400)
            svg.documentWidth = bmpW.toFloat()
            svg.documentHeight = bmpH.toFloat()
            val bitmap = Bitmap.createBitmap(bmpW, bmpH, Bitmap.Config.ARGB_8888)
            val canvas = Canvas(bitmap)
            canvas.drawColor(android.graphics.Color.WHITE)
            svg.renderToCanvas(canvas)
            bitmap.asImageBitmap() to (docW / docH)
        }
    }

    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("Visual Overview", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
            Surface(
                color = Color.White,
                shape = MaterialTheme.shapes.medium,
                modifier = Modifier.fillMaxWidth()
            ) {
                val rendered = result.getOrNull()
                if (rendered != null) {
                    val (imageBitmap, aspectRatio) = rendered
                    Image(
                        bitmap = imageBitmap,
                        contentDescription = "Diagram for $title",
                        contentScale = ContentScale.Fit,
                        modifier = Modifier
                            .fillMaxWidth()
                            .aspectRatio(aspectRatio)
                            .padding(4.dp)
                    )
                } else {
                    val err = result.exceptionOrNull()
                    Text(
                        text = "Diagram error: ${err?.javaClass?.simpleName}: ${err?.message ?: "unknown"}",
                        style = MaterialTheme.typography.bodySmall,
                        modifier = Modifier.padding(12.dp)
                    )
                }
            }
        }
    }
}

@Composable
private fun SectionCard(title: String, body: String) {
    Card(modifier = Modifier.fillMaxWidth()) {
        Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
            Text(body, style = MaterialTheme.typography.bodyMedium)
        }
    }
}
