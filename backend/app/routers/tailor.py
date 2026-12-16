"""Job fetching and resume tailoring endpoints."""

from __future__ import annotations

import re
import uuid
from fastapi import APIRouter, HTTPException

from .. import config
from ..schemas import ApplicationRecord, FetchJobRequest, TailorRequest
from ..services import job_fetcher, llm, pdf_renderer, storage

router = APIRouter(prefix="/api", tags=["tailor"])


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "_", value.strip()).strip("_").lower()
    return slug[:40] or "role"


@router.post("/fetch-job")
async def fetch_job(payload: FetchJobRequest) -> dict[str, str]:
    """Fetch and clean job description text from a posting URL."""
    try:
        return await job_fetcher.fetch_job_description(payload.url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/tailor", response_model=ApplicationRecord)
def tailor_resume(payload: TailorRequest) -> ApplicationRecord:
    """Tailor a resume from MasterProfile, compile PDF, and persist in tracker."""
    profile = storage.load_profile()

    if payload.demo_mode:
        result = llm.build_demo_tailor_result(
            profile=profile,
            company=payload.company,
            role_title=payload.role_title,
            job_description=payload.job_description,
            track=payload.track,
        )
    else:
        if not config.get_gemini_api_key():
            raise HTTPException(
                status_code=400,
                detail=(
                    "GEMINI_API_KEY is not configured. Add it to .env, "
                    "or check 'Demo Mode' to test offline."
                ),
            )
        try:
            result = llm.tailor_application(
                profile=profile,
                company=payload.company,
                role_title=payload.role_title,
                job_description=payload.job_description,
                track=payload.track,
            )
        except Exception as exc:
            raise HTTPException(
                status_code=502,
                detail=f"Gemini tailoring failed: {exc}",
            ) from exc

    app_id = uuid.uuid4().hex[:12]
    pdf_filename = f"{app_id}_{_slugify(payload.company)}_{_slugify(payload.role_title)}.pdf"
    pdf_path = config.RESUMES_DIR / pdf_filename
    notes = ""

    try:
        pdf_renderer.render_resume_pdf(result.tailored_resume, pdf_path)
    except Exception as exc:
        pdf_filename = ""
        notes = f"PDF generation warning: {exc}"

    return storage.create_application(
        app_id=app_id,
        company=payload.company,
        role_title=payload.role_title,
        job_url=payload.job_url,
        job_description=payload.job_description,
        track=payload.track,
        result=result,
        pdf_filename=pdf_filename,
        notes=notes,
    )
