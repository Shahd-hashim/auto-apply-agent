"""Pydantic schemas for profile, Gemini structured output, and tracker API."""

from typing import Literal
from pydantic import BaseModel, Field


class SkillCategory(BaseModel):
    """Grouped skills for compact ATS resume presentation."""

    category: str
    items: list[str] = Field(default_factory=list)


class EducationItem(BaseModel):
    """Academic degree or university entry."""

    institution: str
    degree: str
    location: str = ""
    graduation: str = ""
    gpa: str = ""
    coursework: list[str] = Field(default_factory=list)


class ExperienceItem(BaseModel):
    """Work, internship, or research experience entry."""

    company: str
    role: str
    location: str = ""
    dates: str = ""
    bullets: list[str] = Field(default_factory=list)


class ProjectItem(BaseModel):
    """Technical project entry."""

    name: str
    tech_stack: list[str] = Field(default_factory=list)
    dates: str = ""
    link: str = ""
    bullets: list[str] = Field(default_factory=list)


class MasterProfile(BaseModel):
    """Truthful source-of-truth student profile used to tailor resumes."""

    full_name: str
    email: str = ""
    phone: str = ""
    location: str = ""
    linkedin: str = ""
    github: str = ""
    portfolio: str = ""
    summary: str = ""
    target_tracks: list[str] = Field(default_factory=list)
    education: list[EducationItem] = Field(default_factory=list)
    skills: list[SkillCategory] = Field(default_factory=list)
    experience: list[ExperienceItem] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)


class TailoredResume(BaseModel):
    """Selected and re-ordered resume content tailored for one internship."""

    full_name: str
    email: str = ""
    phone: str = ""
    location: str = ""
    linkedin: str = ""
    github: str = ""
    portfolio: str = ""
    headline: str = ""
    education: list[EducationItem] = Field(default_factory=list)
    skills: list[SkillCategory] = Field(default_factory=list)
    experience: list[ExperienceItem] = Field(default_factory=list)
    projects: list[ProjectItem] = Field(default_factory=list)


class ScreeningAnswer(BaseModel):
    """Short draft answer to a common internship application question."""

    question: str
    answer: str


class TailorResult(BaseModel):
    """Structured output returned by the tailoring engine."""

    match_score: int = Field(ge=0, le=100)
    role_track_detected: str
    summary_reasoning: str
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    tailoring_notes: list[str] = Field(default_factory=list)
    tailored_resume: TailoredResume
    cover_note: str
    screening_answers: list[ScreeningAnswer] = Field(default_factory=list)


class TailorRequest(BaseModel):
    """Payload to tailor a resume and create a tracked application."""

    company: str = Field(min_length=1, max_length=160)
    role_title: str = Field(min_length=1, max_length=160)
    job_url: str = ""
    job_description: str = Field(min_length=20)
    track: str = "auto"
    demo_mode: bool = False


class FetchJobRequest(BaseModel):
    """Payload to fetch job description text from a posting URL."""

    url: str = Field(min_length=8)


ApplicationStatus = Literal["draft", "applied", "interview", "offer", "rejected"]


class ApplicationUpdate(BaseModel):
    """Payload to update an application's status or personal notes."""

    status: ApplicationStatus | None = None
    notes: str | None = None


class ApplicationRecord(BaseModel):
    """Full stored internship application with tailoring artifacts."""

    id: str
    company: str
    role_title: str
    job_url: str = ""
    track: str = "auto"
    status: str = "draft"
    match_score: int
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    tailoring_notes: list[str] = Field(default_factory=list)
    summary_reasoning: str = ""
    cover_note: str = ""
    screening_answers: list[ScreeningAnswer] = Field(default_factory=list)
    tailored_resume: TailoredResume
    role_track_detected: str = ""
    pdf_filename: str = ""
    pdf_available: bool = False
    notes: str = ""
    created_at: str
    updated_at: str


class ProfileResponse(BaseModel):
    """Profile payload including metadata flags for the UI."""

    profile: MasterProfile
    is_sample: bool
    gemini_configured: bool


# --- Stage 2: Automated Internship Discovery & Match Feed ---

ATSProvider = Literal["greenhouse", "lever", "ashby", "workable"]
FeedJobStatus = Literal["new", "saved", "tailored", "dismissed"]
LinkStatus = Literal["unchecked", "live", "closed", "unknown"]


class WatchlistCompany(BaseModel):
    """Company ATS job board monitored during Stage 2 discovery sync."""

    provider: ATSProvider
    slug: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=120)
    region_hint: str = ""
    enabled: bool = True


class GitHubRepoFeed(BaseModel):
    """Curated GitHub Markdown internship tracker monitored during sync."""

    id: str = Field(min_length=1, max_length=60)
    name: str = Field(min_length=1, max_length=120)
    raw_url: str = Field(min_length=12)
    region_hint: str = ""
    default_track: str = ""
    enabled: bool = True


class DiscoveryConfig(BaseModel):
    """User-configurable discovery sources, region filters, and ATS watchlist."""

    enable_simplify: bool = True
    enable_remotive: bool = True
    enable_arbeitnow: bool = True
    enable_watchlist: bool = True
    enable_github_repos: bool = True
    preferred_regions: list[str] = Field(default_factory=lambda: ["remote", "egypt"])
    include_all_regions: bool = False
    internship_only: bool = True
    watchlist: list[WatchlistCompany] = Field(default_factory=list)
    github_repos: list[GitHubRepoFeed] = Field(default_factory=list)


class DiscoveredJob(BaseModel):
    """Normalized internship posting discovered from an external source."""

    id: str
    source: str
    company: str
    role_title: str
    location: str = ""
    is_remote: bool = False
    region_tags: list[str] = Field(default_factory=list)
    track: str = "Software Engineering"
    job_url: str = ""
    description: str = ""
    posted_at: str = ""
    sponsorship: str = ""
    local_score: int = Field(default=0, ge=0, le=100)
    ai_score: int | None = Field(default=None, ge=0, le=100)
    ai_verdict: str = ""
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    feed_status: FeedJobStatus = "new"
    application_id: str = ""
    link_status: LinkStatus = "unchecked"
    link_checked_at: str = ""
    discovered_at: str = ""


class SyncSourceStat(BaseModel):
    """Per-source fetch summary reported after a discovery sync."""

    source: str
    fetched: int = 0
    kept: int = 0
    error: str = ""


class DiscoverySyncResponse(BaseModel):
    """Summary returned after syncing all enabled discovery sources."""

    total_fetched: int
    total_kept: int
    new_jobs: int
    updated_jobs: int
    synced_at: str
    sources: list[SyncSourceStat] = Field(default_factory=list)


class JobDeepScoreItem(BaseModel):
    """Gemini deep-score verdict for one discovered internship."""

    job_id: str
    ai_score: int = Field(ge=0, le=100)
    verdict: str
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)


class JobDeepScoreBatch(BaseModel):
    """Structured batch output returned by Gemini during deep scoring."""

    scores: list[JobDeepScoreItem] = Field(default_factory=list)


class DeepScoreRequest(BaseModel):
    """Request to run batched AI deep scoring on top or selected jobs."""

    job_ids: list[str] = Field(default_factory=list)
    top_n: int = Field(default=8, ge=1, le=15)
    demo_mode: bool = False


class JobStatusUpdate(BaseModel):
    """Payload to update a discovered job's feed status."""

    feed_status: FeedJobStatus


class TailorFromJobRequest(BaseModel):
    """Payload for 1-click tailoring directly from a discovered job card."""

    track: str = "auto"
    demo_mode: bool = False


class VerifyLinksRequest(BaseModel):
    """Payload to batch-verify external job links and enrich live descriptions."""

    job_ids: list[str] = Field(default_factory=list)
    limit: int = Field(default=25, ge=1, le=60)


class VerifyLinksResponse(BaseModel):
    """Summary returned after checking posting link availability."""

    checked: int
    live: int
    closed: int
    unknown: int
