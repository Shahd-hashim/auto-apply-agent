"""End-to-end API tests for InternApply AI."""

from __future__ import annotations

from pathlib import Path
import sys
from fastapi.testclient import TestClient
import pytest

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app import config  # noqa: E402
from backend.app.main import app  # noqa: E402
from backend.app.schemas import (  # noqa: E402
    MasterProfile,
    ScreeningAnswer,
    TailorResult,
    TailoredResume,
)
from backend.app.services import llm, storage  # noqa: E402


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Redirect data storage to a temporary directory for clean isolated tests."""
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


def test_health_and_dashboard(isolated_env: TestClient) -> None:
    res = isolated_env.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["pdf_browser_found"] is True

    page = isolated_env.get("/")
    assert page.status_code == 200
    assert "InternApply AI" in page.text


def test_profile_get_and_update(isolated_env: TestClient) -> None:
    res = isolated_env.get("/api/profile")
    assert res.status_code == 200
    data = res.json()
    assert data["is_sample"] is True
    profile = data["profile"]

    profile["full_name"] = "Jordan Lee"
    profile["location"] = "New York, NY"

    put_res = isolated_env.put("/api/profile", json=profile)
    assert put_res.status_code == 200
    put_data = put_res.json()
    assert put_data["is_sample"] is False
    assert put_data["profile"]["full_name"] == "Jordan Lee"

    get_again = isolated_env.get("/api/profile")
    assert get_again.json()["profile"]["full_name"] == "Jordan Lee"


def test_demo_tailor_pdf_and_tracker_lifecycle(isolated_env: TestClient) -> None:
    tailor_res = isolated_env.post(
        "/api/tailor",
        json={
            "company": "Databricks",
            "role_title": "ML Systems Intern",
            "job_url": "https://example.com/jobs/ml-intern",
            "job_description": (
                "Seeking an intern experienced with Python, PyTorch, FAISS, FastAPI, "
                "PostgreSQL, Docker, and Kubernetes to build scalable RAG and ML pipelines."
            ),
            "track": "auto",
            "demo_mode": True,
        },
    )
    assert tailor_res.status_code == 200
    record = tailor_res.json()
    app_id = record["id"]

    assert record["company"] == "Databricks"
    assert record["status"] == "draft"
    assert 0 <= record["match_score"] <= 100
    assert "Python" in record["matched_skills"]
    assert record["pdf_available"] is True
    assert len(record["screening_answers"]) == 3

    # Preview HTML
    preview_res = isolated_env.get(f"/api/applications/{app_id}/preview")
    assert preview_res.status_code == 200
    assert "Alex Rivera" in preview_res.text
    assert "Technical Skills" in preview_res.text

    # Download compiled PDF
    pdf_res = isolated_env.get(f"/api/applications/{app_id}/pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content[:4] == b"%PDF"

    # List & filter tracker
    list_res = isolated_env.get("/api/applications")
    assert list_res.status_code == 200
    assert len(list_res.json()) == 1

    # Update status and notes
    patch_res = isolated_env.patch(
        f"/api/applications/{app_id}",
        json={"status": "applied", "notes": "Submitted via Greenhouse"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "applied"
    assert patch_res.json()["notes"] == "Submitted via Greenhouse"

    filtered = isolated_env.get("/api/applications?status=applied&q=Databricks")
    assert len(filtered.json()) == 1

    # Delete application
    del_res = isolated_env.delete(f"/api/applications/{app_id}")
    assert del_res.status_code == 200
    assert isolated_env.get(f"/api/applications/{app_id}").status_code == 404


def test_tailor_with_mocked_gemini(
    isolated_env: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GEMINI_API_KEY", "test-fake-key-123")

    def fake_tailor_application(
        *,
        profile: MasterProfile,
        company: str,
        role_title: str,
        job_description: str,
        track: str = "auto",
    ) -> TailorResult:
        return TailorResult(
            match_score=91,
            role_track_detected="Backend SWE",
            summary_reasoning="Strong overlap in FastAPI, PostgreSQL, Redis, and Kafka.",
            matched_skills=["Python", "FastAPI", "PostgreSQL", "Redis", "Kafka"],
            missing_skills=["Terraform"],
            tailoring_notes=["Highlighted FinPulse Cloud backend internship first."],
            tailored_resume=TailoredResume(
                full_name=profile.full_name,
                email=profile.email,
                phone=profile.phone,
                location=profile.location,
                linkedin=profile.linkedin,
                github=profile.github,
                portfolio=profile.portfolio,
                headline="Backend Software Engineering Intern Candidate",
                education=profile.education,
                skills=profile.skills,
                experience=profile.experience,
                projects=profile.projects[:2],
            ),
            cover_note=f"Excited to apply for {role_title} at {company}.",
            screening_answers=[
                ScreeningAnswer(
                    question="Why are you interested in this internship?",
                    answer="I enjoy building low-latency distributed APIs.",
                )
            ],
        )

    monkeypatch.setattr(llm, "tailor_application", fake_tailor_application)

    res = isolated_env.post(
        "/api/tailor",
        json={
            "company": "Stripe",
            "role_title": "Backend SWE Intern",
            "job_description": "Build distributed FastAPI and Kafka services with Terraform.",
            "track": "Backend SWE",
            "demo_mode": False,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["match_score"] == 91
    assert body["role_track_detected"] == "Backend SWE"
    assert body["pdf_available"] is True


def test_llm_fallback_on_503(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    class FakeModels:
        def generate_content(self, *, model: str, contents: str, config):
            calls.append(model)
            if len(calls) == 1:
                raise RuntimeError("503 UNAVAILABLE. High demand.")
            return {"ok": True, "model": model}

    class FakeClient:
        models = FakeModels()

    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    monkeypatch.setattr(llm.time, "sleep", lambda _: None)

    result = llm._generate_with_fallback(
        FakeClient(),  # type: ignore[arg-type]
        contents="hello",
        gen_config=None,  # type: ignore[arg-type]
    )
    assert result["ok"] is True
    assert len(calls) == 2
    assert calls[0] == "gemini-3.5-flash-lite"
    assert calls[1] == "gemini-3.5-flash"
