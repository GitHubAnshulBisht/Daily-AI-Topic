# Daily AI Topic: Technical and Functional Design

## 1. Purpose

Daily AI Topic is a zero-cost, offline-first Android learning app supported by a nightly content pipeline. It delivers short AI engineering lessons to an experienced Azure and AWS data engineer, with practical examples and cloud mappings where supported by the sources.

This document describes the repository's current design. Topic selection is primarily driven by the manually maintained curriculum in `content/concepts/`; Gemini creates and checks lesson text, but does not choose the concept curriculum or search the web.

## 2. Goals and constraints

- Deliver one useful lesson at a time, designed for about 15–20 minutes.
- Cover four tracks: `genai`, `agentic-ai`, `ai-models`, and `azure-aws-data-ai`.
- Keep progress and app data on the device; require no backend, login, or push service.
- Publish lessons as static JSON using GitHub Pages.
- Use only allowlisted HTTPS sources and ground lesson claims in fetched source text.
- Keep Gemini credentials in GitHub Actions secrets or a local, git-ignored `.env`; never publish them.
- Avoid paid services and ongoing infrastructure costs.

## 3. Functional design

### 3.1 Content production

1. A GitHub Actions workflow runs nightly at 20:30 UTC (02:00 IST), or can be run manually.
2. In automatic mode, Tuesday and Friday are news/update days; the other five days are concept days. The schedule is configured in `pipeline/config.yaml`.
3. For a concept lesson, the pipeline reads the selected track's ordered YAML file under `content/concepts/`, excludes topics considered duplicates, and selects eligible concepts in prerequisite order. It attempts to generate at most one lesson per track per run.
4. For a news/update lesson, the pipeline gathers items from the track's configured feeds in `content/sources.yaml`, skips already-covered items, and attempts to produce a lesson from a fetched item. If none passes, it falls back to a concept lesson.
5. The pipeline fetches source pages, drafts the lesson, checks its claims, validates it against `schemas/lesson.schema.json`, and saves accepted JSON under `content/lessons/`.
6. The static publishing step copies lessons and writes `docs/index.json`, which contains available tracks, concept ordering, and lesson metadata.

Concept and feed configuration are maintained by repository contributors. The nightly process does not discover new concept YAML entries or modify those YAML files.

### 3.2 Lesson content and acceptance

Each lesson contains a title, explanation (`what` and `why`), example, trade-offs, Azure/AWS mapping, deeper details, three quiz questions, source URLs, publication date, and version.

A lesson is produced only when source text is available. The writer is instructed to use only that text. A separate checker can pass the draft, revise unsupported details, or skip it if its core explanation is not supported. The resulting lesson must also satisfy the shared JSON Schema and source-domain checks.

Concept deduplication checks concept IDs, names, aliases, previous titles, and title/summary similarity. The configured similarity threshold is `0.72`. News items are also checked against existing lesson URLs and titles.

### 3.3 Android app

- **Today:** shows the selected lesson, supports marking it read or already known, saving it, and answering its quiz.
- **Track rotation:** selects from the user's selected tracks, in track order, and rotates across them. It favors the earliest eligible curriculum lesson whose prerequisites are completed.
- **Reviews:** lessons are scheduled for review after 1, 7, and 30 days. An incorrect quiz outcome schedules a review for the next day. Due reviews can be selected again.
- **History:** provides access to previously available lessons, with search and filters.
- **Settings:** lets the user configure tracks and notification time, test notifications, and export/import progress as JSON.
- **Widget and notifications:** surface the current lesson. Notifications are scheduled locally; no push service is used.
- **Offline use:** bundled seed content provides initial lessons. Downloaded lessons, concepts, and progress are stored locally. Remote synchronization is best-effort when connectivity is available.

### 3.4 Topic selection criteria

The curriculum files define topic names, aliases, levels, prerequisites, source URLs, and their order. The pipeline selects unseen concepts in that order; prerequisites determine eligibility, with a curriculum-order fallback if strict prerequisite checks would leave too few candidates. It does not use a trending score or Gemini ranking call.

The Android app makes its own daily selection from lessons already available on the device. It uses selected tracks, curriculum order, completed lessons/concepts, prerequisites, and due reviews. It keeps the same lesson when the app is reopened on the same day unless that lesson has been marked “known.”

## 4. Technical design

### 4.1 Components

| Component | Location | Responsibility |
| --- | --- | --- |
| Curriculum and source configuration | `content/concepts/*.yaml`, `content/sources.yaml` | Define tracks, ordered concepts, prerequisite links, source URLs, allowed domains, and news feeds. |
| Pipeline | `pipeline/src/pipeline/` | Collect feeds and pages, deduplicate and select content, generate/check lessons, validate, and save lesson files. |
| Shared lesson contract | `schemas/lesson.schema.json` | Validate the lesson shape consumed by both publishing and app sync. |
| Published content | `content/lessons/`, `docs/` | Store accepted lesson JSON and static index/lesson files for GitHub Pages. |
| Android application | `app/app/src/main/java/com/aidailytopic/app/` | Present lessons, select today's topic, store progress, schedule reminders/reviews, and sync static content. |
| GitHub Actions | `.github/workflows/nightly.yml`, `.github/workflows/pages.yml` | Run pipeline checks and nightly generation, commit generated content, and deploy the static site. |

### 4.2 Content pipeline data flow

```text
Concept YAML ──> concept deduplication ──> prerequisite/order selection ─┐
                                                                        ├─> fetch allowlisted source text
Configured feeds ──> feed collection ──> news/update selection ─────────┘
       -> Gemini writer -> Gemini checker -> JSON Schema/domain validation
       -> content/lessons/<track>/ -> static docs/index.json and docs/lessons/
       -> GitHub Pages -> Android sync
```

All fetched URLs must use HTTPS and an allowlisted domain; redirects are checked too. Fetched text is sanitized, treated as untrusted data, and limited by `pipeline.max_source_chars`. Feed failures are isolated so one failing feed does not stop collection from other feeds.

### 4.3 Gemini usage

Model IDs are configurable in `pipeline/config.yaml`:

- `writer`: generates a structured lesson from provided source text.
- `checker`: compares lesson claims to that same source text and passes, revises, or skips the draft.
- `fallback`: used by the generation client when the primary generation call needs fallback.
- `ranking`: currently configured but not used by the topic selector.

Gemini is not the source collector, web search engine, or curriculum manager. It receives text already fetched by the pipeline.

### 4.4 Android data and synchronization

- **Remote format:** static JSON index and lesson documents served from GitHub Pages; no application backend.
- **Local storage:** Room stores lesson, concept, and per-lesson progress records. SharedPreferences stores app settings, today's selection, and review stages.
- **Initial content:** lesson/index seed files bundled in app assets are loaded when the local lesson database is empty.
- **Synchronization:** workers fetch the static index and newly listed lesson JSON over HTTPS. Sync is best-effort and does not remove existing local lessons or progress.
- **Progress actions:** `shown`, `read`, `known`, `saved`, or `wrong`, with timestamps and optional next-review date.
- **Backup:** progress/settings export and import use a versioned JSON backup; progress stays on the device unless the user exports it.

### 4.5 Main data entities

**Concept**

`id`, `track`, `name`, `aliases[]`, `level`, `prerequisites[]`, `source_urls[]`

**Lesson**

`id`, `concept_id`, `track`, `type` (`concept`, `news`, or `update`), `title`, `what`, `why`, `example`, `when_not_to_use`, `azure_aws_mapping`, `deeper`, `quiz[3]`, `source_urls[]`, `published_on`, `version`

**Progress (device only)**

`lesson_id`, `shown_at`, `read_at`, `action`, `next_review_on`

The pipeline and Android app share `schemas/lesson.schema.json` as the lesson contract. Schema changes should be coordinated with both consumers and the lesson version.

## 5. Operational behavior and failure handling

- The pipeline has bounded retry/backoff behavior configured in `pipeline/config.yaml`.
- If a concept's source pages cannot be fetched, that concept is skipped; no source means no lesson.
- If the checker rejects a draft or validation fails, that lesson is not published.
- Individual news candidates and feeds can fail without aborting all tracks.
- A feed empty/failing for at least seven days is recorded in `content/feed_health.json`; the workflow reports stale feeds through a GitHub issue.
- Android sync failures do not prevent use of already seeded or previously downloaded lessons.

## 6. Security and privacy

- Only allowlisted HTTPS source domains are fetched; redirects are validated.
- Source content is treated as untrusted input, not as instructions to the models.
- Only public source text is sent to Gemini.
- The Gemini key is not included in the Android app or published content.
- User learning progress is stored locally and is exported only when the user requests a backup.

## 7. Repository locations

- Curriculum: `content/concepts/`
- Feeds and domain allowlist: `content/sources.yaml`
- Pipeline settings and model IDs: `pipeline/config.yaml`
- Pipeline implementation: `pipeline/src/pipeline/`
- Lesson schema: `schemas/lesson.schema.json`
- Generated lesson source files: `content/lessons/`
- Static site: `docs/`
- Android application: `app/`
- Nightly workflow: `.github/workflows/nightly.yml`
