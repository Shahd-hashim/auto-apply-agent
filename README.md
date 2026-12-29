# InternApply AI — Internship Copilot (`v0.2.0` / Stages 1 & 2 Complete)

An AI-powered internship copilot for **AI/ML/Data Science** and **Backend Software Engineering** students. Discover fresh **Remote / Worldwide** and **Egypt / MENA** internships automatically, maintain one truthful **Master Profile** (or auto-import your existing CV), and generate:

- **Automated Multi-Source Job Feed (`v0.2.0`)** pulling from:
  - **SimplifyJobs Summer 2027** (`listings.json`)
  - **Jobright** (`2026-Software-Engineer-Internship` & `2026-Data-Analysis-Internship`)
  - **Egypt Software Internship Guide** (`dinaashraf20003/Software-Internship-Guide`)
  - **SpeedyApply 2027** (AI/ML & SWE — International & US/Remote) & **Vansh Summer 2027**
  - **Remotive** (Remote Worldwide) & **Arbeitnow** (Remote / EU)
  - **Customizable ATS Watchlist** (Greenhouse, Lever, Ashby, Workable — pre-seeded with Careem, Instabug, Paymob, Bosta, Thndr, Nawy, Canonical, GitLab, Hugging Face, Stripe, Databricks, Anthropic, Cloudflare, MongoDB, Scale AI, OpenAI, Cohere, Linear, Ramp, Palantir)
- **Calibrated Match Scoring & Batched Gemini AI Deep Scoring:** Instant local heuristic estimates (`Est.`) with Bayesian smoothing and short-stub capping, optional 1-call batched Gemini evaluation (`AI Fit`), and automatic score syncing back to feed cards once tailored (`Tailored`)
- **Link Verification & Rich Job Details Modal:** Auto-skips archived 2024/2025 sections in GitHub repos, verifies external links (`Live ✓` / `Expired ✕` / `Unverified`), hides confirmed closed postings by default, and fetches full job descriptions on demand
- **ATS-safe 1-page tailored PDF resume** compiled from clean HTML/CSS via headless Edge/Chrome
- **Resilient Gemini integration** defaulting to `gemini-3.5-flash-lite` with automatic model fallback (`gemini-3.5-flash` → `gemini-3.1-flash-lite` → `gemini-3.5-flash-lite` → `gemini-3.6-flash`) on transient `503`/`429`/`404` responses, plus an offline **Demo Mode**
- **SQLite application tracker** linking every application to the exact tailored resume generated

> Built with **FastAPI**, **Google Gemini API (`google-genai`)**, **httpx + BeautifulSoup**, **Jinja2**, **SQLite**, and a zero-build **HTML/CSS/JS** dashboard.

---

## Quick Start (Windows PowerShell)

### 1. Create a virtual environment & install dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
```

### 2. Configure your Gemini API key (free tier available)

1. Get a free API key from [Google AI Studio](https://aistudio.google.com/apikey).
2. Copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

3. Edit `.env` and set `GEMINI_API_KEY=your_actual_key` (default `GEMINI_MODEL=gemini-3.5-flash-lite`).

> **No API key yet?** Check **"Demo Mode (offline heuristic)"** in the UI to test tailoring, deep scoring, PDF rendering, and the tracker offline.

### 3. Run the server

```powershell
.\.venv\Scripts\uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000** in your browser.

---

## Using the Copilot

1. **Master Profile tab:**
   - Upload your current CV (`.pdf`, `.txt`, or `.md`) to auto-populate your Master Profile via Gemini, **or** edit the structured form / raw JSON directly.
   - Saving automatically rescores all stored internships in your **Job Feed**.
2. **Job Feed tab (Stage 2):**
   - Click **Refresh Feed** to concurrently fetch, filter, deduplicate, and score postings from all enabled sources.
   - Click **Sources & Watchlist** to toggle sources, include/exclude global regions, or add custom ATS boards and GitHub Markdown internship repos.
   - Click **Verify Links** to detect dead/expired URLs and enrich live job descriptions.
   - Click **AI Deep Score Top 8** for a single batched Gemini fit analysis with tailored verdicts.
   - Click **Details** to inspect the full posting, **Fetch Full JD & Check Link**, or hit **1-Click Tailor** / **Load in Form** to jump right into tailoring.
3. **Tailor & Apply tab:**
   - Paste a JD, fetch from a URL, or arrive from the Job Feed.
   - Review the ATS match score, matched/missing skills, live 1-page resume preview, download the tailored PDF, copy screening answers, and click **Mark as Applied**.
4. **Application Tracker tab:**
   - View summary stats, search, filter by status (`draft`, `applied`, `interview`, `offer`, `rejected`), update statuses inline, reopen previews, or re-download the exact PDF sent.

---

## API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Service health, Gemini key status, model, and PDF browser availability |
| `GET` | `/api/profile` | Fetch active Master Profile (`data/master_profile.json` or sample) |
| `PUT` | `/api/profile` | Validate, save Master Profile, and rescore stored feed jobs |
| `POST` | `/api/profile/import-cv` | Extract `.pdf`/`.txt`/`.md` text, parse via Gemini, and rescore feed jobs |
| `POST` | `/api/fetch-job` | Scrape and clean job description text from a posting URL |
| `POST` | `/api/tailor` | Tailor resume (Gemini or Demo Mode), compile PDF, sync feed score |
| `GET` | `/api/discovery/config` | Get Stage 2 sources, region filters, ATS watchlist & GitHub repos |
| `PUT` | `/api/discovery/config` | Save customized Stage 2 discovery configuration |
| `POST` | `/api/discovery/sync` | Concurrently sync, deduplicate, prune stale rows, and score internships |
| `GET` | `/api/discovery/jobs` | Query ranked discovered jobs (`region`, `track`, `source`, `status`, `q`, `include_closed`) |
| `POST` | `/api/discovery/deep-score` | Batch AI deep-score up to 15 discovered internships via Gemini |
| `POST` | `/api/discovery/verify-links` | Check external links concurrently, hide expired rows, enrich live JDs |
| `POST` | `/api/discovery/jobs/{id}/fetch-details` | On-demand link check and full description enrichment for one job |
| `PATCH` | `/api/discovery/jobs/{id}` | Save, restore, or dismiss a discovered internship |
| `POST` | `/api/discovery/jobs/{id}/tailor` | 1-click tailor from a feed card and sync match score back |
| `GET` | `/api/applications` | List tracked applications with optional `status` and `q` filters |
| `GET` | `/api/applications/{id}` | Retrieve full details for one application |
| `PATCH` | `/api/applications/{id}` | Update application `status` or `notes` |
| `DELETE` | `/api/applications/{id}` | Delete application record and its PDF file |
| `GET` | `/api/applications/{id}/preview` | Render ATS-safe HTML preview of the tailored resume |
| `GET` | `/api/applications/{id}/pdf` | Download tailored PDF (recompiles on demand if missing) |

---

## Project Structure

```text
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, lifespan, static SPA mount
│   │   ├── config.py            # Paths & .env settings (GEMINI_MODEL, API key)
│   │   ├── schemas.py           # Pydantic v2 models & Gemini response schemas
│   │   ├── routers/             # profile.py, discovery.py, tailor.py, applications.py
│   │   ├── services/            # job_discovery.py, llm.py, pdf_renderer.py, storage.py, cv_parser.py, job_fetcher.py
│   │   └── templates/           # resume_ats.html (1-page ATS layout)
│   ├── tests/
│   │   ├── test_api.py          # Stage 1 API, PDF compilation & fallback tests
│   │   └── test_discovery.py    # Stage 2 discovery, Markdown parser, scoring & link verifier tests
│   └── requirements.txt
├── frontend/
│   ├── index.html               # Single-page 4-tab dashboard + Job Details modal
│   ├── styles.css               # Dark-slate UI styling
│   └── app.js                   # Job Feed, Tailor, Master Profile, and Tracker UI logic
├── data/
│   └── master_profile.sample.json
├── docs/
│   └── ARCHITECTURE.md          # System architecture, schema, and Stage 3 design
├── CHANGELOG.md
└── .env.example
```

---

## Running Tests

```powershell
.\.venv\Scripts\python -m pytest backend\tests\ -v
```

---

## Roadmap

- **Stage 1 (`v0.1.0` — Complete):** Master Profile + CV import, Gemini anti-hallucination tailoring with model fallback & Demo Mode, ATS-safe HTML-to-PDF compiler, SQLite application tracker.
- **Stage 2 (`v0.2.0` — Complete):** Multi-source internship discovery (SimplifyJobs, Jobright, Egypt Guide, SpeedyApply, Vansh, Remotive, Arbeitnow, customizable ATS watchlist & GitHub repos), calibrated local scoring + batched Gemini deep scoring, link verification, Job Details modal, and 1-click tailor with score syncing.
- **Stage 3 (Planned):** Human-in-the-loop Playwright autofill assistant that populates application forms with your profile + tailored PDF and pauses before final Submit.
