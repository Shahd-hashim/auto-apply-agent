# Architecture — InternApply AI (Stage 1 / `v0.1.0`)

## System Overview

InternApply AI separates **truthful candidate state** (your Master Profile) from **job-specific presentation** (tailored resumes, match scores, and screening answers), ensuring every generated application stays accurate while maximizing ATS relevance.

```mermaid
flowchart LR
    CV["Uploaded CV (.pdf/.txt/.md)"] --> Parser["cv_parser.py (pypdf)"]
    Parser --> Profile["Master Profile JSON"]
    UI["Web Dashboard (frontend/)"] <--> API["FastAPI (backend/app/main.py)"]
    JD["Job URL or Pasted JD"] --> Fetcher["job_fetcher.py (httpx + BS4)"]
    Fetcher --> API
    Profile --> API
    API --> LLM["llm.py (Gemini Structured Output + Fallback / Demo Mode)"]
    LLM --> PDF["pdf_renderer.py (Jinja2 -> Headless Edge/Chrome PDF)"]
    LLM --> DB["storage.py (SQLite applications.db)"]
    PDF --> DB
```

---

## Anti-Hallucination & Tailoring Guardrails

1. **Single Source of Truth:** All tailoring reads from `MasterProfile` (`data/master_profile.json`, falling back to `data/master_profile.sample.json`).
2. **Structured Output Contract:** `google-genai` enforces `response_mime_type="application/json"` with strict Pydantic v2 schemas (`MasterProfile`, `TailorResult`, `TailoredResume`).
3. **Truthfulness Constraints:** System prompts forbid inventing companies, roles, dates, GPAs, metrics, or skills absent from `MasterProfile`. Unmatched JD requirements are explicitly surfaced in `missing_skills`.
4. **Resilient Model Fallback:** `_generate_with_fallback` attempts `GEMINI_MODEL` (default `gemini-3.5-flash-lite`) and automatically falls back across `gemini-3.5-flash`, `gemini-3.1-flash-lite`, `gemini-3.5-flash-lite`, and `gemini-3.6-flash` on transient `503`/`429`/`404` responses, while failing fast on auth/client errors.
5. **Offline Demo Mode:** Deterministic keyword-overlap scoring and prioritization allow full end-to-end testing without an API key.

---

## PDF Compilation Pipeline

- **Template:** `backend/app/templates/resume_ats.html` uses a single-column, US Letter (`0.42in 0.48in` margin), ATS-safe layout without complex tables or images.
- **Compiler:** `pdf_renderer.py` locates Microsoft Edge or Google Chrome (`CHROME_PATH` or standard OS install paths), writes rendered HTML to an isolated temporary directory with a dedicated `--user-data-dir`, and prints via `--headless=new --no-pdf-header-footer --print-to-pdf`.
- **Verification:** Confirms the output file exists and begins with `%PDF`.

---

## Persistence & Privacy Boundaries

### SQLite Schema (`data/applications.db`)

Table `applications`:
- `id` (`TEXT PRIMARY KEY`) — 12-char hex UUID
- `company`, `role_title`, `job_url`, `job_description`, `track`
- `status` (`draft` | `applied` | `interview` | `offer` | `rejected`)
- `match_score` (`INTEGER`)
- `result_json` (`TEXT`) — serialized `TailorResult` (tailored resume snapshot, matched/missing skills, notes, cover note, screening Q&A)
- `pdf_filename` (`TEXT`) — filename inside `data/resumes/`
- `notes` (`TEXT`), `created_at` (`TEXT`), `updated_at` (`TEXT`)

### Gitignored Local Files

Personal and runtime artifacts are excluded from version control via `.gitignore`:
- `.env` (Gemini API key)
- `data/master_profile.json` (your personal CV/profile)
- `data/applications.db` (your application history)
- `data/resumes/*.pdf` (generated tailored PDFs)

---

## Stage 2 & Stage 3 Extension Points

- **Stage 2 (Job Discovery Feed):** Add a `job_sources` service + scheduler that ingests Greenhouse/Lever/curated internship feeds, scores postings against `MasterProfile`, and triggers `/api/tailor` on demand.
- **Stage 3 (Human-in-the-Loop Autofill):** Add a Playwright browser worker reading `MasterProfile`, `ApplicationRecord.screening_answers`, and `data/resumes/{pdf_filename}` to populate portal fields and pause before final submission.
