# InternApply AI — Internship Copilot (`v0.1.0` / Stage 1 MVP)

An AI-powered internship copilot for **AI/ML/Data Science** and **Backend Software Engineering** students. Maintain one truthful **Master Profile** (or auto-import your existing CV), paste any internship job description or URL, and generate:

- **ATS-safe 1-page tailored PDF resume** compiled from clean HTML/CSS via headless Edge/Chrome
- **Match score & skill gap breakdown** (matched vs. missing requirements + tailoring rationale)
- **Tailored cover note & screening Q&A drafts** grounded strictly in your real experience (anti-hallucination prompting)
- **Resilient Gemini integration** defaulting to `gemini-3.5-flash-lite` with automatic model fallback (`gemini-3.5-flash` → `gemini-3.1-flash-lite` → `gemini-3.5-flash-lite` → `gemini-3.6-flash`) on transient `503`/`429`/`404` responses, plus an offline **Demo Mode**
- **SQLite application tracker** linking every application to the exact tailored resume generated

> Built with **FastAPI**, **Google Gemini API (`google-genai`)**, **Jinja2**, **SQLite**, and a zero-build **HTML/CSS/JS** dashboard.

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

> **No API key yet?** Check **"Demo Mode (offline heuristic)"** in the UI to test the full tailoring, PDF rendering, and tracker workflow offline.

### 3. Run the server

```powershell
.\.venv\Scripts\uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000** in your browser.

---

## Using the Copilot

1. **Master Profile tab:**
   - Upload your current CV (`.pdf`, `.txt`, or `.md`) to auto-populate your Master Profile via Gemini, **or** edit the structured form / raw JSON directly.
   - Click **Save Profile** (`data/master_profile.json`, kept local and gitignored).
2. **Tailor & Apply tab:**
   - Enter the company, role title, and optional job URL (click **Fetch JD** to extract text, or paste the job description directly).
   - Select a focus track (`Auto-detect`, `AI / ML / Data Science`, or `Backend SWE`) and click **Tailor Resume & Generate PDF**.
   - Review the ATS match score, matched/missing skills, live 1-page resume preview, download the tailored PDF, copy your screening answers, and click **Mark as Applied**.
3. **Application Tracker tab:**
   - View summary stats, search, filter by status (`draft`, `applied`, `interview`, `offer`, `rejected`), update statuses inline, reopen previews, or re-download the exact PDF sent.

---

## API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/api/health` | Service health, Gemini key status, model, and PDF browser availability |
| `GET` | `/api/profile` | Fetch active Master Profile (`data/master_profile.json` or sample) |
| `PUT` | `/api/profile` | Validate and save updated Master Profile |
| `POST` | `/api/profile/import-cv` | Extract `.pdf`/`.txt`/`.md` text and structure via Gemini |
| `POST` | `/api/fetch-job` | Scrape and clean job description text from a posting URL |
| `POST` | `/api/tailor` | Tailor resume (Gemini or Demo Mode), compile PDF, save tracker entry |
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
│   │   ├── routers/             # profile.py, tailor.py, applications.py
│   │   ├── services/            # llm.py, pdf_renderer.py, storage.py, cv_parser.py, job_fetcher.py
│   │   └── templates/           # resume_ats.html (1-page ATS layout)
│   ├── tests/
│   │   └── test_api.py          # Pytest API, PDF compilation, and fallback tests
│   └── requirements.txt
├── frontend/
│   ├── index.html               # Single-page dashboard markup
│   ├── styles.css               # Dark-slate UI styling
│   └── app.js                   # Tab navigation, profile editor, tailoring, tracker
├── data/
│   └── master_profile.sample.json
├── docs/
│   └── ARCHITECTURE.md          # System architecture, schema, and Stage 2/3 design
├── CHANGELOG.md
└── .env.example
```

---

## Running Tests

```powershell
.\.venv\Scripts\python -m pytest backend\tests\test_api.py -v
```

---

## Roadmap

- **Stage 1 (`v0.1.0` — Complete):** Master Profile + CV import, Gemini anti-hallucination tailoring with model fallback & Demo Mode, ATS-safe HTML-to-PDF compiler, SQLite application tracker.
- **Stage 2 (Planned):** Automated daily internship discovery & relevance ranking from curated internship feeds and company boards (Greenhouse / Lever / Ashby).
- **Stage 3 (Planned):** Human-in-the-loop Playwright autofill assistant that populates application forms with your profile + tailored PDF and pauses before final Submit.
