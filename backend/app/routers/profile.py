"""Master profile endpoints and CV import."""

from fastapi import APIRouter, File, HTTPException, UploadFile

from .. import config
from ..schemas import MasterProfile, ProfileResponse
from ..services import cv_parser, job_discovery, llm, storage

router = APIRouter(prefix="/api/profile", tags=["profile"])


@router.get("", response_model=ProfileResponse)
def get_profile() -> ProfileResponse:
    """Return the active MasterProfile along with sample/API key status flags."""
    profile = storage.load_profile()
    return ProfileResponse(
        profile=profile,
        is_sample=storage.is_using_sample_profile(),
        gemini_configured=bool(config.get_gemini_api_key()),
    )


@router.put("", response_model=ProfileResponse)
def update_profile(profile: MasterProfile) -> ProfileResponse:
    """Validate and save the user's MasterProfile."""
    saved = storage.save_profile(profile)
    job_discovery.rescore_stored_jobs(saved)
    return ProfileResponse(
        profile=saved,
        is_sample=False,
        gemini_configured=bool(config.get_gemini_api_key()),
    )


@router.post("/import-cv", response_model=ProfileResponse)
async def import_cv(file: UploadFile = File(...)) -> ProfileResponse:
    """Extract text from an uploaded CV (.pdf/.txt/.md) and parse it via Gemini."""
    content = await file.read()
    try:
        cv_text = cv_parser.extract_text_from_upload(file.filename or "cv.pdf", content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if not config.get_gemini_api_key():
        raise HTTPException(
            status_code=400,
            detail=(
                "GEMINI_API_KEY is required to auto-parse an uploaded CV. "
                "Add GEMINI_API_KEY to your .env file and restart the server, "
                "or edit your Master Profile manually."
            ),
        )

    try:
        parsed_profile = llm.parse_cv_to_profile(cv_text)
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Failed to parse CV with Gemini: {exc}",
        ) from exc

    saved = storage.save_profile(parsed_profile)
    job_discovery.rescore_stored_jobs(saved)
    return ProfileResponse(
        profile=saved,
        is_sample=False,
        gemini_configured=True,
    )
