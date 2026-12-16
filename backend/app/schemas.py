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
