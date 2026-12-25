package com.aidailytopic.app.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Card
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.aidailytopic.app.data.repository.LessonWithProgress

@Composable
fun HistoryScreen(
    items: List<LessonWithProgress>,
    onMarkRead: (String) -> Unit,
    onToggleSave: (String) -> Unit,
    onQuizCompleted: (String, Boolean) -> Unit
) {
    var query by remember { mutableStateOf("") }
    var actionFilter by remember { mutableStateOf("all") }
    var selectedLesson by remember { mutableStateOf<LessonWithProgress?>(null) }

    if (selectedLesson != null) {
        Column(modifier = Modifier.fillMaxSize()) {
            TextButton(
                onClick = { selectedLesson = null },
                modifier = Modifier.padding(horizontal = 8.dp, vertical = 4.dp)
            ) {
                Text("Back to History")
            }
            LessonDetailView(
                item = selectedLesson!!,
                showTodayActions = false,
                onMarkRead = onMarkRead,
                onAlreadyKnowThis = {},
                onToggleSave = onToggleSave,
                onQuizCompleted = onQuizCompleted
            )
        }
        return
    }

    val filtered = remember(items, query, actionFilter) {
        val q = query.trim().lowercase()
        items.filter { item ->
            val matchesQuery = q.isEmpty() ||
                item.lesson.title.lowercase().contains(q) ||
                item.lesson.track.lowercase().contains(q) ||
                item.lesson.what.lowercase().contains(q) ||
                item.lesson.conceptId.lowercase().contains(q)

            val action = item.progress?.action ?: "unseen"
            val matchesFilter = when (actionFilter) {
                "all" -> true
                else -> action == actionFilter
            }
            matchesQuery && matchesFilter
        }
    }

    Column(
        modifier = Modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp)
    ) {
        OutlinedTextField(
            value = query,
            onValueChange = { query = it },
            label = { Text("Search lessons") },
            singleLine = true,
            modifier = Modifier.fillMaxWidth()
        )

        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            listOf("all", "read", "known", "saved", "wrong").forEach { filter ->
                FilterChip(
                    selected = actionFilter == filter,
                    onClick = { actionFilter = filter },
                    label = { Text(filter.replaceFirstChar { it.uppercase() }) }
                )
            }
        }

        if (filtered.isEmpty()) {
            Text("No matching lessons.", style = MaterialTheme.typography.bodyMedium)
        } else {
            LazyColumn(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                items(filtered, key = { it.lesson.id }) { item ->
                    Card(
                        modifier = Modifier
                            .fillMaxWidth()
                            .clickable { selectedLesson = item }
                    ) {
                        Column(
                            modifier = Modifier.padding(14.dp),
                            verticalArrangement = Arrangement.spacedBy(4.dp)
                        ) {
                            Text(
                                item.lesson.title,
                                style = MaterialTheme.typography.titleMedium,
                                fontWeight = FontWeight.SemiBold
                            )
                            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                AssistChip(onClick = {}, label = { Text(item.lesson.track) })
                                AssistChip(
                                    onClick = {},
                                    label = { Text(item.progress?.action ?: "unseen") }
                                )
                            }
                            Text(
                                item.lesson.what.take(120) + if (item.lesson.what.length > 120) "..." else "",
                                style = MaterialTheme.typography.bodySmall
                            )
                        }
                    }
                }
            }
        }
    }
}
