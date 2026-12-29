"""Stage 2 automated internship discovery, deep scoring, and 1-click tailor endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from .. import config
from ..schemas import (
    ApplicationRecord,
    DeepScoreRequest,
    DiscoveredJob,
    DiscoveryConfig,
    DiscoverySyncResponse,
    JobStatusUpdate,
    TailorFromJobRequest,
    TailorRequest,
    VerifyLinksRequest,
    VerifyLinksResponse,
)
from ..services import job_discovery, job_fetcher, llm, storage
from .tailor import execute_tailor_and_save

router = APIRouter(prefix="/api/discovery", tags=["discovery"])


@router.get("/config", response_model=DiscoveryConfig)
def get_discovery_config() -> DiscoveryConfig:
    """Return active Stage 2 sources, region preferences, and ATS watchlist."""
    return storage.load_discovery_config()


@router.put("/config", response_model=DiscoveryConfig)
def update_discovery_config(cfg: DiscoveryConfig) -> DiscoveryConfig:
    """Persist updated Stage 2 discovery sources and company watchlist."""
    return storage.save_discovery_config(cfg)


@router.post("/sync", response_model=DiscoverySyncResponse)
async def sync_jobs() -> DiscoverySyncResponse:
    """Fetch, filter, score, and persist internships from all enabled sources."""
    profile = storage.load_profile()
    cfg = storage.load_discovery_config()
    return await job_discovery.sync_discovery_sources(profile, cfg)


@router.get("/jobs")
def list_jobs(
    region: str | None = Query(default=None),
    track: str | None = Query(default=None),
    source: str | None = Query(default=None),
    status: str | None = Query(default="active"),
    min_score: int | None = Query(default=None, ge=0, le=100),
    q: str | None = Query(default=None),
    include_closed: bool = Query(default=False),
    limit: int = Query(default=150, ge=1, le=500),
) -> dict[str, object]:
    """List discovered internships ranked by AI/local score along with counts."""
    jobs = storage.list_discovered_jobs(
        region=region,
        track=track,
        source=source,
        status=status,
        min_score=min_score,
        search=q,
        include_closed=include_closed,
        limit=limit,
    )
    return {
        "jobs": [j.model_dump() for j in jobs],
        "counts": storage.get_discovery_counts(),
    }


@router.post("/verify-links", response_model=VerifyLinksResponse)
async def verify_links(payload: VerifyLinksRequest) -> VerifyLinksResponse:
    """Batch-verify external posting URLs and hide confirmed closed/expired jobs."""
    profile = storage.load_profile()
    return await job_discovery.verify_job_links(
        profile=profile,
        job_ids=payload.job_ids or None,
        limit=payload.limit,
    )


@router.post("/jobs/{job_id}/fetch-details", response_model=DiscoveredJob)
async def fetch_job_details(job_id: str) -> DiscoveredJob:
    """Check one job's link and fetch/cache its full job description on demand."""
    profile = storage.load_profile()
    updated = await job_discovery.fetch_and_enrich_job(job_id, profile)
    if not updated:
        raise HTTPException(status_code=404, detail="Discovered job not found.")
    return updated


@router.post("/deep-score", response_model=list[DiscoveredJob])
def deep_score(payload: DeepScoreRequest) -> list[DiscoveredJob]:
    """Run one batched Gemini deep-score pass on selected or top unscored jobs."""
    profile = storage.load_profile()

    if payload.job_ids:
        target_jobs = [
            job
            for jid in payload.job_ids[:15]
            if (job := storage.get_discovered_job(jid)) is not None
        ]
    else:
        active_jobs = storage.list_discovered_jobs(status="active", limit=100)
        unscored = [j for j in active_jobs if j.ai_score is None]
        target_jobs = (unscored or active_jobs)[: payload.top_n]

    if not target_jobs:
        raise HTTPException(
            status_code=404,
            detail="No discovered internships available to score. Click Refresh Feed first.",
        )

    if payload.demo_mode:
        batch = llm.build_demo_deep_scores(profile=profile, jobs=target_jobs)
    else:
        if not config.get_gemini_api_key():
            raise HTTPException(
                status_code=400,
                detail="GEMINI_API_KEY is not configured. Add it to .env or use Demo Mode.",
            )
        try:
            batch = llm.deep_score_jobs(profile=profile, jobs=target_jobs)
        except Exception as exc:
            raise HTTPException(
                status_code=502,
                detail=f"Gemini deep scoring failed: {exc}",
            ) from exc

    updated_jobs: list[DiscoveredJob] = []
    for item in batch.scores:
        updated = storage.update_discovered_job(
            item.job_id,
            ai_score=item.ai_score,
            ai_verdict=item.verdict,
            matched_skills=item.matched_skills,
            missing_skills=item.missing_skills,
        )
        if updated is not None:
            updated_jobs.append(updated)
    return updated_jobs


@router.patch("/jobs/{job_id}", response_model=DiscoveredJob)
def update_job_status(job_id: str, payload: JobStatusUpdate) -> DiscoveredJob:
    """Save, restore, or dismiss a discovered internship."""
    updated = storage.update_discovered_job(job_id, feed_status=payload.feed_status)
    if not updated:
        raise HTTPException(status_code=404, detail="Discovered job not found.")
    return updated


@router.post("/jobs/{job_id}/tailor", response_model=ApplicationRecord)
async def tailor_from_job(job_id: str, payload: TailorFromJobRequest) -> ApplicationRecord:
    """1-click tailor from a discovered job card and link to the generated application."""
    job = storage.get_discovered_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Discovered job not found.")

    description = (job.description or "").strip()
    if len(description) < 180 and job.job_url:
        try:
            fetched = await job_fetcher.fetch_job_description(job.job_url)
            if fetched.get("job_description"):
                description = fetched["job_description"]
                storage.update_discovered_job(job_id, description=description)
        except Exception:
            pass

    if len(description) < 40:
        skills_hint = ", ".join(job.matched_skills) if job.matched_skills else "Python, software engineering"
        description = (
            f"{job.company} — {job.role_title}\n"
            f"Location: {job.location}\n"
            f"Track: {job.track}\n"
            f"Relevant skills identified: {skills_hint}\n"
            f"Source posting: {job.job_url}"
        )

    tailor_track = payload.track if payload.track and payload.track != "auto" else (
        job.track if job.track in {"AI / ML / Data Science", "Backend SWE"} else "auto"
    )
    record = execute_tailor_and_save(
        TailorRequest(
            company=job.company,
            role_title=job.role_title,
            job_url=job.job_url,
            job_description=description,
            track=tailor_track,
            demo_mode=payload.demo_mode,
        )
    )
    storage.update_discovered_job(
        job_id,
        ai_score=record.match_score,
        ai_verdict=record.summary_reasoning,
        matched_skills=record.matched_skills,
        missing_skills=record.missing_skills,
        feed_status="tailored",
        application_id=record.id,
    )
    return record
