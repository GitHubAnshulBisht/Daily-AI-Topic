# Daily AI Topic (Personal App)

A zero-cost, offline-first Android app and nightly Python pipeline that teaches one new AI engineering topic per day (15–20 minutes), tailored for an experienced Azure and AWS data engineer.

## Architecture
- **`/pipeline`**: Python 3.12 pipeline run nightly by GitHub Actions at **20:30 UTC (02:00 IST)**. Collects from allowlisted official sources, deduplicates, writes lessons with `gemini-3.8-flash`, fact-checks against source text with `gemini-3.5-flash-lite`, validates against the shared JSON Schema, and builds static JSON in `/docs` for GitHub Pages.
- **`/app`**: Kotlin + Jetpack Compose + Room + WorkManager + `AlarmManager` Android app. Fully usable offline, with **Today**, **History** (search + filters), **Settings**, a **home screen widget**, **1 / 7 / 30-day review scheduling**, **3-question quizzes**, and **JSON progress export/import**.
- **`/content`**: Concept lists (`agentic-ai`, `genai`, `ai-models`, `azure-aws-data-ai`), `sources.yaml` allowlist + feeds, published lesson JSONs, and `feed_health.json`.
- **`/schemas/lesson.schema.json`**: Single shared JSON Schema contract between pipeline and app.

---

## Fresh Clone Setup

### 1. Python Pipeline
```bash
cd pipeline
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -e ".[dev]"
pytest -v
```

Copy `.env.example` to `.env` at the repo root and add your free-tier Gemini API key:
```bash
cp .env.example .env
# Edit .env and set GEMINI_API_KEY=...
```
Never commit `.env`.

Generate lessons and export a readable Markdown file:
```bash
python -m pipeline.cli --track agentic-ai --count 14
python -m pipeline.publish   # rebuilds /docs/index.json + /docs/lessons/*
```

### 2. GitHub Actions & GitHub Pages
1. Push the repository to GitHub.
2. In **Settings → Secrets and variables → Actions**, add `GEMINI_API_KEY`.
3. In **Settings → Pages**, set **Source** to **GitHub Actions**.
4. Trigger **Actions → Nightly AI Topic Pipeline & Pages Deploy → Run workflow** to publish immediately.

### 3. Android App (`/app`)
1. Point `LESSONS_BASE_URL` in `app/app/build.gradle.kts` to your GitHub Pages URL (currently `https://githubanshulbisht.github.io/Daily-AI-Topic/`).
2. Run tests and build the debug APK:
```powershell
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
cd app
.\gradlew.bat testDebugUnitTest assembleDebug --no-daemon
```
3. Install on a connected phone with USB debugging enabled:
```powershell
& "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" install -r app\build\outputs\apk\debug\app-debug.apk
```
4. Android 13+ notification permission is asked automatically after you finish your **first lesson**. Use **Settings → Test Notification** to verify delivery with Battery Saver enabled.

---

## How to Add a Source or Feed
1. Open `/content/sources.yaml`.
2. Add the domain to `allowed_domains` (HTTPS only; redirects must also be allowlisted).
3. Add an entry under `feeds` with `id`, `name`, `category`, `format` (`rss`, `atom`, or `json`), `url`, and `tracks`.
4. Verify the feed returns HTTP 200 and run `pytest -v`.

---

## How to Add a New Track
1. Create `/content/concepts/<track-name>.yaml` ordered by prerequisite (each concept needs `id`, `track`, `name`, `aliases`, `level`, `prerequisites`, and `source_urls`).
2. Add `<track-name>` to:
   - `pipeline/config.yaml` (`pipeline.tracks`)
   - `schemas/lesson.schema.json` (`properties.track.enum`)
   - `app/app/src/main/java/com/aidailytopic/app/data/prefs/AppPreferences.kt` (`ALL_TRACKS`)
3. Run `python -m pipeline.publish` and rebuild the app.

---

## Compare a New Model Before Switching
Run 20 sample concepts against both the baseline and candidate model without modifying `config.yaml`:
```bash
cd pipeline
python -m pipeline.compare_models \
  --baseline-model gemini-3.8-flash \
  --candidate-model <new-model-id> \
  --track agentic-ai \
  --samples 20 \
  --output ../content/exports/model-comparison.md
```
Review the generated Markdown table (schema pass rate, checker pass/revise/skip counts, latency, word count, fallbacks) before updating `pipeline/config.yaml`.

---

## Recovering from a Failed Run or Stale Feed
- **Failed nightly workflow:** Open the linked GitHub Issue / Actions log.
  - `429` / `503` rate limits: transient; the pipeline retries with exponential backoff and falls back to `gemini-3.5-flash-lite`. Re-run **workflow_dispatch** later.
  - Redirect blocked: add the official redirected hostname to `allowed_domains` in `/content/sources.yaml`.
  - Invalid API key: update `GEMINI_API_KEY` in GitHub Actions Secrets.
- **Feed alert (empty for 7+ days):** Inspect `/content/feed_health.json` for the flagged `feed_id`, test the URL in a browser, update or remove the dead feed in `/content/sources.yaml`, and re-run **workflow_dispatch**.
- **Duplicate safety:** Re-running the pipeline is idempotent—existing lesson JSONs and already-covered concepts/aliases are never duplicated.
