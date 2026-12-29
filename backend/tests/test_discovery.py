"""Unit and integration tests for Stage 2 internship discovery & match feed."""

from __future__ import annotations

from pathlib import Path
import sys
from fastapi.testclient import TestClient
import httpx
import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app import config  # noqa: E402
from backend.app.main import app  # noqa: E402
from backend.app.schemas import (  # noqa: E402
    DiscoveryConfig,
    GitHubRepoFeed,
    JobDeepScoreBatch,
    JobDeepScoreItem,
    MasterProfile,
    WatchlistCompany,
)
from backend.app.services import job_discovery, llm, storage  # noqa: E402


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    data_dir = tmp_path / "data"
    resumes_dir = data_dir / "resumes"
    data_dir.mkdir(parents=True, exist_ok=True)
    resumes_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setattr(config, "DATA_DIR", data_dir)
    monkeypatch.setattr(config, "RESUMES_DIR", resumes_dir)
    monkeypatch.setattr(config, "PROFILE_PATH", data_dir / "master_profile.json")
    monkeypatch.setattr(config, "DISCOVERY_CONFIG_PATH", data_dir / "discovery_config.json")
    monkeypatch.setattr(config, "DB_PATH", data_dir / "applications.db")

    storage.init_db()
    with TestClient(app) as client:
        yield client


class _MockResponse:
    def __init__(self, payload, status_code: int = 200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise httpx.HTTPStatusError(
                f"HTTP {self.status_code}",
                request=httpx.Request("GET", "https://example.test"),
                response=httpx.Response(self.status_code),
            )

    def json(self):
        return self._payload


class _MockAsyncClient:
    """Fake httpx.AsyncClient routing mocked responses for all 7 Stage 2 sources."""

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def get(self, url: str, **kwargs):
        if "SimplifyJobs" in url:
            return _MockResponse(
                [
                    {
                        "id": "simp-1",
                        "company_name": "VectorLabs",
                        "title": "AI / ML Engineering Intern",
                        "locations": ["Remote"],
                        "category": "AI/ML/Data",
                        "url": "https://example.com/simp-1",
                        "terms": ["Summer 2027"],
                        "date_posted": 1797552000,
                        "active": True,
                        "is_visible": True,
                        "sponsorship": "Offers Sponsorship",
                    },
                    {
                        "id": "simp-sales",
                        "company_name": "NoiseCorp",
                        "title": "Enterprise Sales Intern",
                        "locations": ["Remote"],
                        "category": "Business",
                        "url": "https://example.com/simp-sales",
                        "active": True,
                        "is_visible": True,
                    },
                ]
            )
        if "remotive.com" in url:
            return _MockResponse(
                {
                    "jobs": [
                        {
                            "id": 901,
                            "company_name": "RemoteML",
                            "title": "Python Backend Intern",
                            "candidate_required_location": "Worldwide",
                            "url": "https://example.com/rem-901",
                            "description": "<p>Build FastAPI and PostgreSQL microservices with Docker.</p>",
                            "tags": ["python", "backend"],
                            "job_type": "internship",
                            "publication_date": "2026-12-15T10:00:00",
                        }
                    ]
                }
            )
        if "arbeitnow.com" in url:
            return _MockResponse(
                {
                    "data": [
                        {
                            "slug": "arb-ml-student",
                            "company_name": "EuroAI",
                            "title": "Working Student Machine Learning Engineer",
                            "location": "Berlin, Germany",
                            "remote": True,
                            "url": "https://example.com/arb-1",
                            "description": "<p>PyTorch LLM evaluation pipelines.</p>",
                            "tags": ["ai", "ml"],
                            "job_types": ["working student"],
                            "created_at": 1797552000,
                        }
                    ]
                }
            )
        if "boards-api.greenhouse.io/v1/boards/careem" in url:
            return _MockResponse(
                {
                    "jobs": [
                        {
                            "id": 55,
                            "title": "Software Engineering Intern - Backend",
                            "location": {"name": "Cairo, Egypt"},
                            "absolute_url": "https://example.com/gh-careem-55",
                            "content": "<p>Python, Go, Kafka, Redis distributed backend APIs.</p>",
                            "updated_at": "2026-12-16T08:00:00Z",
                        },
                        {
                            "id": 56,
                            "title": "Senior Backend Engineering Manager",
                            "location": {"name": "Cairo, Egypt"},
                            "absolute_url": "https://example.com/gh-careem-56",
                            "content": "<p>Lead 20 engineers.</p>",
                        },
                    ]
                }
            )
        if "api.lever.co/v0/postings/palantir" in url:
            return _MockResponse(
                [
                    {
                        "id": "lev-1",
                        "text": "Software Engineer Intern",
                        "categories": {"location": "Remote", "team": "Backend", "commitment": "Internship"},
                        "hostedUrl": "https://example.com/lev-1",
                        "descriptionPlain": "Distributed systems in Python, Go, and Kubernetes.",
                        "lists": [],
                        "workplaceType": "remote",
                        "createdAt": 1797552000000,
                    }
                ]
            )
        if "api.ashbyhq.com/posting-api/job-board/cohere" in url:
            return _MockResponse(
                {
                    "jobs": [
                        {
                            "id": "ash-1",
                            "title": "Machine Learning Research Intern",
                            "department": "AI",
                            "team": "NLP",
                            "employmentType": "Intern",
                            "location": "Remote",
                            "secondaryLocations": [],
                            "isRemote": True,
                            "jobUrl": "https://example.com/ash-1",
                            "descriptionPlain": "PyTorch, Hugging Face, RAG, FAISS retrieval systems.",
                            "publishedAt": "2026-12-14T12:00:00Z",
                        }
                    ]
                }
            )
        if "apply.workable.com/api/v1/widget/accounts/instabug" in url:
            return _MockResponse(
                {
                    "jobs": [
                        {
                            "shortcode": "WK-EG-1",
                            "title": "AI Data Science Intern",
                            "department": "Data & AI",
                            "employment_type": "Internship",
                            "city": "Cairo",
                            "state": "",
                            "country": "Egypt",
                            "telecommuting": False,
                            "url": "https://example.com/wk-1",
                            "published_on": "2026-12-16",
                        }
                    ]
                }
            )
        return _MockResponse({}, status_code=404)


def _sample_test_config() -> DiscoveryConfig:
    return DiscoveryConfig(
        enable_simplify=True,
        enable_remotive=True,
        enable_arbeitnow=True,
        enable_watchlist=True,
        preferred_regions=["remote", "egypt"],
        include_all_regions=False,
        internship_only=True,
        watchlist=[
            WatchlistCompany(provider="greenhouse", slug="careem", name="Careem", region_hint="Egypt"),
            WatchlistCompany(provider="lever", slug="palantir", name="Palantir"),
            WatchlistCompany(provider="ashby", slug="cohere", name="Cohere"),
            WatchlistCompany(provider="workable", slug="instabug", name="Instabug", region_hint="Egypt"),
        ],
    )


def test_discovery_config_get_and_put(isolated_env: TestClient) -> None:
    res = isolated_env.get("/api/discovery/config")
    assert res.status_code == 200
    cfg = res.json()
    assert "egypt" in cfg["preferred_regions"]
    assert "remote" in cfg["preferred_regions"]
    assert any(c["slug"] == "careem" for c in cfg["watchlist"])
    assert any(c["slug"] == "canonical" for c in cfg["watchlist"])

    cfg["watchlist"].append(
        {"provider": "greenhouse", "slug": "acme", "name": "Acme AI", "region_hint": "Egypt", "enabled": True}
    )
    put_res = isolated_env.put("/api/discovery/config", json=cfg)
    assert put_res.status_code == 200
    assert any(c["slug"] == "acme" for c in isolated_env.get("/api/discovery/config").json()["watchlist"])


def test_parsers_and_region_scoring(
    isolated_env: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(job_discovery.httpx, "AsyncClient", lambda **kw: _MockAsyncClient())
    storage.save_discovery_config(_sample_test_config())

    sync_res = isolated_env.post("/api/discovery/sync")
    assert sync_res.status_code == 200
    summary = sync_res.json()
    assert summary["total_kept"] == 7
    assert summary["new_jobs"] == 7

    jobs_res = isolated_env.get("/api/discovery/jobs?status=active")
    assert jobs_res.status_code == 200
    payload = jobs_res.json()
    titles = {j["role_title"] for j in payload["jobs"]}
    assert "Enterprise Sales Intern" not in titles
    assert "Senior Backend Engineering Manager" not in titles
    assert "Software Engineering Intern - Backend" in titles
    assert "AI Data Science Intern" in titles
    assert payload["counts"]["egypt"] >= 2
    assert payload["counts"]["remote"] >= 4

    egypt_only = isolated_env.get("/api/discovery/jobs?region=egypt").json()["jobs"]
    assert {j["company"] for j in egypt_only} == {"Careem", "Instabug"}

    _, va_tags = job_discovery.extract_region_tags("Alexandria, VA")
    assert "egypt" not in va_tags
    assert "mena" not in va_tags
    assert "us" in va_tags
    _, eg_alex_tags = job_discovery.extract_region_tags("Alexandria, Egypt")
    assert "egypt" in eg_alex_tags


def test_sync_dedup_preserves_user_state(
    isolated_env: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(job_discovery.httpx, "AsyncClient", lambda **kw: _MockAsyncClient())
    storage.save_discovery_config(_sample_test_config())

    first = isolated_env.post("/api/discovery/sync").json()
    assert first["new_jobs"] == 7

    jobs = isolated_env.get("/api/discovery/jobs").json()["jobs"]
    target_id = jobs[0]["id"]
    patch_res = isolated_env.patch(f"/api/discovery/jobs/{target_id}", json={"feed_status": "saved"})
    assert patch_res.status_code == 200
    assert patch_res.json()["feed_status"] == "saved"

    second = isolated_env.post("/api/discovery/sync").json()
    assert second["new_jobs"] == 0
    assert second["updated_jobs"] == 7

    saved = isolated_env.get("/api/discovery/jobs?status=saved").json()["jobs"]
    assert len(saved) == 1
    assert saved[0]["id"] == target_id


def test_deep_score_batch_with_mocked_gemini(
    isolated_env: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(job_discovery.httpx, "AsyncClient", lambda **kw: _MockAsyncClient())
    monkeypatch.setenv("GEMINI_API_KEY", "test-fake-key-123")
    storage.save_discovery_config(_sample_test_config())
    isolated_env.post("/api/discovery/sync")

    jobs = isolated_env.get("/api/discovery/jobs").json()["jobs"]
    chosen = jobs[-1]

    def fake_deep_score(*, profile: MasterProfile, jobs):
        return JobDeepScoreBatch(
            scores=[
                JobDeepScoreItem(
                    job_id=chosen["id"],
                    ai_score=99,
                    verdict="Exceptional AI/ML & Backend match with your FAISS + FastAPI projects.",
                    matched_skills=["Python", "PyTorch", "FastAPI"],
                    missing_skills=["Spark"],
                )
            ]
        )

    monkeypatch.setattr(llm, "deep_score_jobs", fake_deep_score)

    ds_res = isolated_env.post(
        "/api/discovery/deep-score",
        json={"job_ids": [chosen["id"]], "demo_mode": False},
    )
    assert ds_res.status_code == 200
    assert ds_res.json()[0]["ai_score"] == 99

    ranked = isolated_env.get("/api/discovery/jobs").json()["jobs"]
    assert ranked[0]["id"] == chosen["id"]
    assert ranked[0]["ai_score"] == 99
    assert "Exceptional" in ranked[0]["ai_verdict"]


def test_one_click_tailor_from_discovered_job(
    isolated_env: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(job_discovery.httpx, "AsyncClient", lambda **kw: _MockAsyncClient())
    storage.save_discovery_config(_sample_test_config())
    isolated_env.post("/api/discovery/sync")

    careem_jobs = isolated_env.get("/api/discovery/jobs?region=egypt").json()["jobs"]
    careem = next(j for j in careem_jobs if j["company"] == "Careem")

    tailor_res = isolated_env.post(
        f"/api/discovery/jobs/{careem['id']}/tailor",
        json={"track": "auto", "demo_mode": True},
    )
    assert tailor_res.status_code == 200
    app_record = tailor_res.json()
    assert app_record["company"] == "Careem"
    assert app_record["pdf_available"] is True

    pdf_res = isolated_env.get(f"/api/applications/{app_record['id']}/pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.content[:4] == b"%PDF"

    tailored_feed = isolated_env.get("/api/discovery/jobs?status=tailored").json()["jobs"]
    assert any(j["id"] == careem["id"] and j["application_id"] == app_record["id"] for j in tailored_feed)


def test_github_markdown_parsers_and_cross_source_dedup() -> None:
    profile = storage.load_profile()
    cfg = DiscoveryConfig(preferred_regions=["remote", "egypt"], include_all_regions=False)

    # 1. Jobright format (title links + ↳ continuation row + Work Model + short date)
    jobright_md = """
| Company | Job Title | Location | Work Model | Date Posted |
| ----- | --------- | --------- | ---- | ------- |
| **[AcmeAI](https://acme.ai)** | **[Software Engineer Intern (Summer 2027)](https://jobright.ai/jobs/info/abc123)** | Remote, US | Remote | Dec 18 |
| ↳ | **[Machine Learning Intern (Summer 2027)](https://jobright.ai/jobs/info/def456)** | Anywhere | Remote | Dec 17 |
| **[SalesCo](https://sales.co)** | **[Account Executive Intern](https://jobright.ai/jobs/info/zzz999)** | Remote | Remote | Dec 18 |
"""
    jr_repo = GitHubRepoFeed(
        id="jobright_swe",
        name="Jobright — SWE Internships",
        raw_url="https://raw.githubusercontent.com/jobright-ai/2026-Software-Engineer-Internship/master/README.md",
    )
    fetched_jr, kept_jr = job_discovery.parse_markdown_internship_table(jobright_md, jr_repo, profile, cfg)
    assert fetched_jr == 3
    assert len(kept_jr) == 2
    assert kept_jr[0].company == "AcmeAI"
    assert kept_jr[1].company == "AcmeAI"
    assert all(j.is_remote and "remote" in j.region_tags for j in kept_jr)
    assert all(j.posted_at for j in kept_jr)

    # 2. SpeedyApply HTML format (<a><strong>Company</strong></a> + salary + relative age)
    speedy_md = """
| Company | Position | Location | Salary | Posting | Age |
|---|---|---|---|---|---|
| <a href="https://www.nvidia.com"><strong>NVIDIA</strong></a> | AI Backend Intern - Summer 2027 | Remote | $62/hr | <a href="https://nvidia.wd5.myworkdayjobs.com/123">Apply</a> | 2d |
"""
    sp_repo = GitHubRepoFeed(
        id="speedyapply_swe_us",
        name="SpeedyApply SWE",
        raw_url="https://raw.githubusercontent.com/speedyapply/2027-SWE-College-Jobs/main/README.md",
    )
    _, kept_sp = job_discovery.parse_markdown_internship_table(speedy_md, sp_repo, profile, cfg)
    assert len(kept_sp) == 1
    assert kept_sp[0].company == "NVIDIA"
    assert "$62/hr" in kept_sp[0].description
    assert kept_sp[0].job_url == "https://nvidia.wd5.myworkdayjobs.com/123"

    # 3. Vansh format with closed row skipped
    vansh_md = """
| Company | Role | Location | Application/Link | Date Posted |
| ------- | ---- | -------- | ---------------- | ----------- |
| ClosedCorp | SWE Intern | Remote | 🔒 | Dec 16 |
| OpenCorp | Python Backend Intern | Remote | <a href="https://go.vansh.nyc/999">Apply</a> | Dec 16 |
"""
    v_repo = GitHubRepoFeed(
        id="vanshb03_2027",
        name="Vansh 2027",
        raw_url="https://raw.githubusercontent.com/vanshb03/Summer2027-Internships/dev/README.md",
    )
    _, kept_v = job_discovery.parse_markdown_internship_table(vansh_md, v_repo, profile, cfg)
    assert [j.company for j in kept_v] == ["OpenCorp"]

    # 4. Egypt Software Internship Guide format
    egypt_md = """
| Company | Internship Title | Link | Location |
| --- | --- | --- | --- |
| Siemens | SSP - R&D AI/ML Development Intern | [Link](https://jobs.siemens.com/504471) | Cairo, Egypt |
| Flash | Software Engineer Intern | [Link](https://flash.applytojob.com/apply/123) | Cairo, Egypt |
"""
    eg_repo = GitHubRepoFeed(
        id="egypt_guide",
        name="Egypt Software Internship Guide",
        raw_url="https://raw.githubusercontent.com/dinaashraf20003/Software-Internship-Guide/main/README.md",
        region_hint="Egypt",
    )
    _, kept_eg = job_discovery.parse_markdown_internship_table(egypt_md, eg_repo, profile, cfg)
    assert len(kept_eg) == 2
    assert all("egypt" in j.region_tags and "mena" in j.region_tags for j in kept_eg)

    # 5. Cross-source deduplication prefers direct non-redirect ATS URL & richer description
    jr_dup = kept_jr[0].model_copy(
        update={
            "id": "dup-1",
            "company": "AcmeAI",
            "role_title": "Software Engineer Intern (Summer 2027)",
            "job_url": "https://jobright.ai/jobs/info/abc123",
            "description": "Short summary.",
        }
    )
    direct_dup = kept_jr[0].model_copy(
        update={
            "id": "dup-2",
            "company": "AcmeAI",
            "role_title": "Software Engineer Intern (Summer 2027)",
            "job_url": "https://boards.greenhouse.io/acmeai/jobs/123",
            "description": "Full detailed description with Python, FastAPI, PostgreSQL, and PyTorch requirements.",
        }
    )
    deduped = job_discovery._dedupe_cross_source([jr_dup, direct_dup])
    assert len(deduped) == 1
    assert deduped[0].job_url == "https://boards.greenhouse.io/acmeai/jobs/123"


def test_archived_sections_and_region_hint_fix() -> None:
    profile = storage.load_profile()
    cfg = DiscoveryConfig(preferred_regions=["remote", "egypt"], include_all_regions=True)
    md = """
## Internships 2026
| Company | Internship Title | Link | Location |
| --- | --- | --- | --- |
| Siemens | R&D AI/ML Intern | [Link](https://jobs.siemens.com/2026) | Cairo, Egypt |
| Woven by Toyota | Research Scientist CV Intern | [Link](https://woven.toyota/jp) | Tokyo, Japan |

# Archived Internships
## Internships 2024
| Company | Internship Title | Link | Location |
| --- | --- | --- | --- |
| IBM | Application Developer - Java & Web Technologies-Internship | [Link](https://www.linkedin.com/jobs/view/3879220445) | Cairo, Egypt |
"""
    eg_repo = GitHubRepoFeed(
        id="egypt_guide",
        name="Egypt Software Internship Guide",
        raw_url="https://example.com/egypt.md",
        region_hint="Egypt",
    )
    _, kept = job_discovery.parse_markdown_internship_table(md, eg_repo, profile, cfg)
    by_company = {j.company: j for j in kept}
    assert "IBM" not in by_company
    assert "Siemens" in by_company
    assert "egypt" in by_company["Siemens"].region_tags
    assert "Woven by Toyota" in by_company
    assert "egypt" not in by_company["Woven by Toyota"].region_tags
    assert "mena" not in by_company["Woven by Toyota"].region_tags


def test_calibrated_scoring_and_tailor_score_sync(
    isolated_env: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(job_discovery.httpx, "AsyncClient", lambda **kw: _MockAsyncClient())
    storage.save_discovery_config(_sample_test_config())
    isolated_env.post("/api/discovery/sync")

    # 1-skill short stub must be capped <= 78 (no 94% inflation!)
    profile = storage.load_profile()
    score, matched, _ = job_discovery.score_job_locally(
        profile=profile,
        role_title="Application Developer - Java & Web Technologies-Internship",
        track="Software Engineering",
        description="IBM — Application Developer - Java & Web Technologies-Internship. Cairo, Egypt.",
        region_tags=["egypt", "mena"],
        preferred_regions=["remote", "egypt"],
    )
    assert score <= 78

    # Tailoring via /api/tailor syncs match_score back to discovered_jobs card
    careem = isolated_env.get("/api/discovery/jobs?region=egypt").json()["jobs"][0]
    tailor_res = isolated_env.post(
        "/api/tailor",
        json={
            "company": careem["company"],
            "role_title": careem["role_title"],
            "job_url": careem["job_url"],
            "job_description": careem["description"] + " Build backend microservices with Python and SQL.",
            "track": "auto",
            "demo_mode": True,
        },
    )
    assert tailor_res.status_code == 200
    app_rec = tailor_res.json()

    updated_card = isolated_env.get("/api/discovery/jobs?status=tailored").json()["jobs"][0]
    assert updated_card["id"] == careem["id"]
    assert updated_card["ai_score"] == app_rec["match_score"]
    assert updated_card["application_id"] == app_rec["id"]


def test_verify_links_and_fetch_details(
    isolated_env: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(job_discovery.httpx, "AsyncClient", lambda **kw: _MockAsyncClient())
    storage.save_discovery_config(_sample_test_config())
    isolated_env.post("/api/discovery/sync")
    jobs = isolated_env.get("/api/discovery/jobs").json()["jobs"]
    closed_job = jobs[0]
    live_job = jobs[1]

    class _FakeVerifyResp:
        def __init__(self, status_code: int, text: str = ""):
            self.status_code = status_code
            self.text = text

    class _FakeVerifyClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url: str, **kwargs):
            if url == closed_job["job_url"]:
                return _FakeVerifyResp(200, "<html><title>Job Closed</title><body>No longer accepting applications.</body></html>")
            if url == live_job["job_url"]:
                long_jd = "We are hiring a Python, FastAPI, PostgreSQL, Docker, and PyTorch intern. " * 8
                return _FakeVerifyResp(200, f"<html><title>Role</title><body><main>{long_jd}</main></body></html>")
            return _FakeVerifyResp(404)

    monkeypatch.setattr(job_discovery.httpx, "AsyncClient", lambda **kw: _FakeVerifyClient())

    ver_res = isolated_env.post(
        "/api/discovery/verify-links",
        json={"job_ids": [closed_job["id"], live_job["id"]]},
    )
    assert ver_res.status_code == 200
    assert ver_res.json()["closed"] == 1
    assert ver_res.json()["live"] == 1

    active_ids = {j["id"] for j in isolated_env.get("/api/discovery/jobs?status=active").json()["jobs"]}
    assert closed_job["id"] not in active_ids
    assert live_job["id"] in active_ids

    detail_res = isolated_env.post(f"/api/discovery/jobs/{live_job['id']}/fetch-details")
    assert detail_res.status_code == 200
    assert detail_res.json()["link_status"] == "live"
    assert len(detail_res.json()["description"]) >= 250
