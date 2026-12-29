# Architecture — InternApply AI (Stages 1 & 2 / `v0.2.0`)

## System Overview

InternApply AI separates **truthful candidate state** (your Master Profile), **automated job discovery** (Stage 2 multi-source feed with link verification), and **job-specific presentation** (tailored resumes, match scores, and screening answers), ensuring every generated application stays accurate while maximizing ATS relevance.

```mermaid
flowchart LR
    Sources["SimplifyJobs / Jobright / Egypt Guide / SpeedyApply / Vansh / Remotive / Arbeitnow / ATS Watchlist"] --> Discovery["job_discovery.py (Async Fetchers, Dedup & Link Verifier)"]
    Discovery --> DB["storage.py (SQLite discovered_jobs + applications)"]
    CV["Uploaded CV (.pdf/.txt/.md)"] --> Parser["cv_parser.py (pypdf)"]
    Parser --> Profile["Master Profile JSON"]
    Profile --> Discovery
    Profile --> API["FastAPI (backend/app/main.py)"]
    UI["Web Dashboard (frontend/)"] <--> API
    JD["Job URL or Pasted JD"] --> Fetcher["job_fetcher.py (httpx + BS4)"]
    Fetcher --> API
    API --> DB
    API --> LLM["llm.py (Gemini Structured Output + Fallback / Demo Mode)"]
    LLM --> PDF["pdf_renderer.py (Jinja2 -> Headless Edge/Chrome PDF)"]
    PDF --> DB
```

---

## Stage 2: Discovery, Deduplication & Link Verification

1. **Concurrent Fetchers (`job_discovery.py`):** Uses `httpx.AsyncClient` and `asyncio.Semaphore(8)` to query SimplifyJobs (`listings.json`), Remotive, Arbeitnow, 4 ATS board APIs (**Greenhouse**, **Lever**, **Ashby**, **Workable**), and curated GitHub Markdown tracker repos concurrently. Each failed source records its own error without breaking the sync.
2. **Generic GitHub Markdown Table Parser:** Dynamically maps table headers across Jobright, SpeedyApply, Vansh, and Egypt Guide, handles `↳` continuation rows, skips closed rows (`🔒`) and `# Archived` / past-year (`2023`–`2025`) sections, and auto-prunes stale un-saved `new` rows on subsequent syncs.
3. **Region Tagging & False-Positive Guards:** Prioritizes **Remote / Worldwide** and **Egypt / MENA** postings while guarding against false positives (e.g., `Alexandria, VA` is tagged `us` rather than `egypt`, and explicit non-Egypt locations like `Tokyo, Japan` are never overridden by a repo's `region_hint`).
4. **Cross-Source Deduplication:** Deduplicates first by deterministic SHA-1 ID, then by normalized `(company, role_title)`, preferring the richer description and direct non-redirect ATS URL.
5. **Link Verification & On-Demand JD Enrichment:** Concurrently checks posting URLs for HTTP `404`/`410` and closed-page markers (`no longer accepting applications`, `job has expired`, etc.). Confirmed `closed` jobs are hidden from the active feed by default, while live pages enrich cached descriptions and recalculate local scores.

---

## Anti-Hallucination & Calibrated Scoring

1. **Single Source of Truth:** All tailoring and deep scoring read from `MasterProfile` (`data/master_profile.json`, falling back to `data/master_profile.sample.json`).
2. **Bayesian Local Scoring (`Est.`):** Uses Laplace smoothing (`matched / (matched + missing + prior)`), gentle region bonuses (`+5` Egypt, `+4` Remote, `+3` MENA), and a `<= 78%` cap on short stubs (`< 250` chars) to avoid `1/1 = 100%` inflation.
3. **Shared Gemini Scoring Rubric (`AI Fit` / `Tailored`):** Both `TAILOR_SYSTEM_PROMPT` and `DEEP_SCORE_SYSTEM_PROMPT` enforce structured Pydantic v2 JSON output, strict truthfulness constraints, and calibrated ranges (`0–40` poor, `41–64` partial, `65–80` solid, `81–95` exceptional).
4. **End-to-End Score Sync:** Tailoring a discovered role via either `POST /api/discovery/jobs/{id}/tailor` or `POST /api/tailor` writes the exact `match_score`, reasoning, and skills back onto the matching `discovered_jobs` card (`feed_status='tailored'`).
5. **Resilient Model Fallback & Demo Mode:** `_generate_with_fallback` tries `GEMINI_MODEL` (default `gemini-3.5-flash-lite`) and falls back across `gemini-3.5-flash`, `gemini-3.1-flash-lite`, `gemini-3.5-flash-lite`, and `gemini-3.6-flash` on transient `503`/`429`/`404` responses. Offline Demo Mode provides deterministic heuristics for zero-key testing.

---

## PDF Compilation Pipeline

- **Template:** `backend/app/templates/resume_ats.html` uses a single-column, US Letter (`0.42in 0.48in` margin), ATS-safe layout without complex tables or images.
- **Compiler:** `pdf_renderer.py` locates Microsoft Edge or Google Chrome (`CHROME_PATH` or standard OS install paths), writes rendered HTML to an isolated temporary directory with a dedicated `--user-data-dir`, and prints via `--headless=new --no-pdf-header-footer --print-to-pdf`.
- **Verification:** Confirms the output file exists and begins with `%PDF`.

---

## Persistence & Privacy Boundaries

### SQLite Schema (`data/applications.db`)

- **Table `applications`:** `id` (`TEXT PRIMARY KEY`), `company`, `role_title`, `job_url`, `job_description`, `track`, `status`, `match_score`, `result_json`, `pdf_filename`, `notes`, `created_at`, `updated_at`.
- **Table `discovered_jobs`:** `id` (`TEXT PRIMARY KEY`), `source`, `company`, `role_title`, `location`, `is_remote`, `region_tags_json`, `track`, `job_url`, `description`, `posted_at`, `sponsorship`, `local_score`, `ai_score`, `ai_verdict`, `matched_skills_json`, `missing_skills_json`, `feed_status` (`new` | `saved` | `tailored` | `dismissed`), `application_id`, `link_status` (`unchecked` | `live` | `closed` | `unknown`), `link_checked_at`, `discovered_at`, `updated_at`. *(Safe `ALTER TABLE` migration runs automatically in `init_db()`.)*

### Gitignored Local Files

Personal and runtime artifacts are excluded from version control via `.gitignore`:
- `.env` (Gemini API key)
- `.vscode/` (local editor settings)
- `data/master_profile.json` (your personal CV/profile)
- `data/discovery_config.json` (your custom watchlist & repo preferences)
- `data/applications.db` (your discovered feed & application history)
- `data/resumes/*.pdf` (generated tailored PDFs)

---

## Stage 3 Extension Point

- **Human-in-the-Loop Autofill (Playwright):** Add a Playwright browser worker reading `MasterProfile`, `ApplicationRecord.screening_answers`, and `data/resumes/{pdf_filename}` to populate portal fields (Greenhouse / Lever / Ashby) and pause before final submission.
