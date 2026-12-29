# Changelog

All notable changes to **InternApply AI** will be documented in this file.

## [0.2.0] - 2026-12-19 (Stage 2 — Automated Internship Discovery & Match Feed)

### Added
- **Multi-Source Discovery Engine (`job_discovery.py`):** Concurrent async fetchers for SimplifyJobs Summer 2027, Remotive, Arbeitnow, and customizable ATS boards across Greenhouse, Lever, Ashby, and Workable (pre-seeded with Egypt/MENA companies including Careem, Instabug, Paymob, Bosta, Thndr, and Nawy, plus Remote & AI/ML/Backend leaders).
- **Jobright & Curated GitHub Internship Repos:** Generic Markdown/HTML table parser supporting `jobright-ai` (`SWE` & `Data & AI`), `dinaashraf20003/Software-Internship-Guide` (`Egypt Guide`), `speedyapply` (`2027-AI-College-Jobs` & `2027-SWE-College-Jobs`, International & US), and `vanshb03/Summer2027-Internships`, with `↳` continuation row handling, closed-row filtering, and cross-source deduplication preferring direct ATS URLs.
- **Batched Gemini AI Deep Scoring:** Single-call structured evaluation (`POST /api/discovery/deep-score`) returning realistic `ai_score`, concise `verdict`, and matched/missing skills (plus offline Demo Mode support).
- **Link Verification & Full-JD Enrichment:** Safe SQLite `link_status` / `link_checked_at` migration, batch link checker (`POST /api/discovery/verify-links`), on-demand enrichment (`POST /api/discovery/jobs/{id}/fetch-details`), and default hiding of confirmed closed/expired postings.
- **Job Feed Dashboard Tab & Details Modal:** New **Job Feed** tab with **Sources & Watchlist** manager, Region/Track/Status filters, readable source badges, posted dates, sponsorship tags, description previews, missing skill pills, **Job Details Modal**, and **1-Click Tailor** / **Load in Form** handoff.
- **Discovery API & Test Suite:** Full `/api/discovery/*` router (`config`, `sync`, `jobs`, `deep-score`, `verify-links`, `fetch-details`, `tailor`) and 9 new Stage 2 unit/integration tests in `backend/tests/test_discovery.py` (14/14 total passing).

### Fixed
- Skipped `# Archived` / past-year (`2023`–`2025`) Markdown sections in GitHub repos and auto-pruned stale un-saved rows on sync (removing dead 2024/2025 Egypt guide links).
- Fixed `Alexandria, VA` being misclassified as `egypt`/`mena` and stopped `region_hint` from overriding explicit non-Egypt locations (e.g., `Tokyo, Japan`).
- Calibrated local heuristic scoring (`Est.`) with Bayesian smoothing and a `<= 78%` short-stub cap, aligned Gemini scoring rubrics, and synced `match_score` back onto feed cards whenever a role is tailored (`Tailored`).

## [0.1.0] - 2026-12-16 (Stage 1 MVP)

### Added
- **Master Profile & CV Import:** Structured `MasterProfile` JSON storage with `.pdf`, `.txt`, and `.md` upload extraction (`pypdf`) and Gemini structured parsing (`POST /api/profile/import-cv`).
- **Gemini Resume Tailoring Engine:** Anti-hallucination structured tailoring (`POST /api/tailor`) outputting ATS match score, matched/missing skills, tailoring rationale, tailored cover note, and 3 screening Q&A drafts, plus offline **Demo Mode**.
- **Automatic Model Fallback:** Resilient fallback across Gemini flash models (`gemini-3.5-flash-lite` default, falling back across `gemini-3.5-flash`, `gemini-3.1-flash-lite`, `gemini-3.5-flash-lite`, `gemini-3.6-flash`) when encountering `503`/`429`/`404` responses.
- **URL Job Fetcher:** Job posting text extraction (`POST /api/fetch-job`) using `httpx` and `BeautifulSoup`.
- **ATS-Safe PDF Compiler:** Clean 1-page HTML resume template (`resume_ats.html`) rendered via Jinja2 and compiled to PDF via headless Microsoft Edge/Chrome.
- **SQLite Application Tracker & Dashboard:** Zero-build HTML/CSS/JS 3-tab dashboard (**Tailor & Apply**, **Master Profile**, **Application Tracker**) with inline status tracking, search/filter controls, live iframe preview, and PDF download.
- **Automated Test Suite:** `pytest` coverage (`backend/tests/test_api.py`) for health/UI serving, profile CRUD, Demo Mode tailoring + `%PDF` generation, mocked Gemini tailoring, and `503` model fallback.
