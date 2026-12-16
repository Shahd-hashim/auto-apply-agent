# Changelog

All notable changes to **InternApply AI** will be documented in this file.

## [0.1.0] - 2026-12-16 (Stage 1 MVP)

### Added
- **Master Profile & CV Import:** Structured `MasterProfile` JSON storage with `.pdf`, `.txt`, and `.md` upload extraction (`pypdf`) and Gemini structured parsing (`POST /api/profile/import-cv`).
- **Gemini Resume Tailoring Engine:** Anti-hallucination structured tailoring (`POST /api/tailor`) outputting ATS match score, matched/missing skills, tailoring rationale, tailored cover note, and 3 screening Q&A drafts, plus offline **Demo Mode**.
- **Automatic Model Fallback:** Resilient fallback across Gemini flash models (`gemini-3.5-flash-lite` default, falling back across `gemini-3.5-flash`, `gemini-3.1-flash-lite`, `gemini-3.5-flash-lite`, `gemini-3.6-flash`) when encountering `503`/`429`/`404` responses.
- **URL Job Fetcher:** Job posting text extraction (`POST /api/fetch-job`) using `httpx` and `BeautifulSoup`.
- **ATS-Safe PDF Compiler:** Clean 1-page HTML resume template (`resume_ats.html`) rendered via Jinja2 and compiled to PDF via headless Microsoft Edge/Chrome.
- **SQLite Application Tracker & Dashboard:** Zero-build HTML/CSS/JS 3-tab dashboard (**Tailor & Apply**, **Master Profile**, **Application Tracker**) with inline status tracking, search/filter controls, live iframe preview, and PDF download.
- **Automated Test Suite:** `pytest` coverage (`backend/tests/test_api.py`) for health/UI serving, profile CRUD, Demo Mode tailoring + `%PDF` generation, mocked Gemini tailoring, and `503` model fallback.
