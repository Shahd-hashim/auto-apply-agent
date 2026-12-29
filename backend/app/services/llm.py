"""Gemini structured tailoring, CV parsing, and offline demo mode engine."""

from __future__ import annotations

import re
import time
from google import genai
from google.genai import types

from .. import config
from ..schemas import (
    DiscoveredJob,
    JobDeepScoreBatch,
    JobDeepScoreItem,
    MasterProfile,
    ScreeningAnswer,
    SkillCategory,
    TailorResult,
    TailoredResume,
)

PARSE_CV_SYSTEM_PROMPT = """You extract structured resume data into the MasterProfile JSON schema.
Rules:
1. Extract ONLY facts explicitly present in the CV text.
2. Never invent dates, GPAs, companies, degrees, metrics, or links.
3. Group technical skills cleanly into concise categories (e.g., Languages, AI / ML & Data, Backend & Infrastructure).
4. Set target_tracks based on the candidate's background (choose from "AI / ML / Data Science", "Backend SWE", or other relevant tracks).
5. Preserve bullet metrics and technical specifics accurately."""

TAILOR_SYSTEM_PROMPT = """You are an expert technical career coach and ATS resume specialist for Software Engineering (Backend) and AI / Machine Learning / Data Science internships.

CRITICAL ANTI-HALLUCINATION RULES:
1. NEVER invent companies, roles, dates, degrees, GPAs, certifications, projects, metrics, or technologies absent from the candidate's MasterProfile.
2. Every bullet in tailored_resume MUST be strictly grounded in the candidate's real MasterProfile facts. You may tighten phrasing and mirror honest terminology from the job description ONLY when the candidate actually did that work.
3. Select and prioritize the most relevant experiences (up to 3) and projects (3 to 4) for the target role so the resume fits crisply on 1 page.
4. Reorder skill categories and items so the most job-relevant skills appear first, omitting unrelated clutter if needed, without adding skills the candidate does not have.
5. In missing_skills, honestly list key requirements from the job description that are NOT present in the MasterProfile.
6. Set role_track_detected to a clear label such as "AI / ML / Data Science", "Backend SWE", or "AI / ML + Backend".
7. Set headline to a concise 1-line subtitle (e.g., "Computer Science Student • AI/ML & Backend Engineering") or empty string if unnecessary.
8. Write a crisp, genuine 3-5 sentence cover_note tailored to the company and role using only real candidate achievements.
9. Provide exactly 3 screening_answers for:
   - "Why are you interested in this internship?"
   - "Tell us about a technical project or system you built that relates to this role."
   - "Which technical skills and experiences make you a strong fit?"

SCORING RUBRIC FOR match_score (be calibrated and avoid defaulting to round numbers like 85):
- 0-40: Poor fit (wrong degree/PhD-only requirement or largely mismatched tech stack)
- 41-64: Partial fit (some overlapping fundamentals, several required technologies missing)
- 65-80: Solid/strong fit (matches core language/track and several required tools)
- 81-95: Exceptional fit (near-complete stack, track, and real project alignment)
"""


FALLBACK_MODELS = (
    "gemini-3.5-flash",
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash-lite",
    "gemini-3.6-flash",
)


def _get_client() -> genai.Client:
    api_key = config.get_gemini_api_key()
    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is not configured. Add it to your .env file (see .env.example) "
            "or enable Demo Mode to test offline."
        )
    return genai.Client(api_key=api_key)


def _is_retryable_model_error(exc: Exception) -> bool:
    """Return True for transient capacity/rate/model-availability errors."""
    msg = str(exc).upper()
    return any(
        token in msg
        for token in ("503", "429", "404", "UNAVAILABLE", "RESOURCE_EXHAUSTED", "NOT_FOUND")
    )


def _generate_with_fallback(
    client: genai.Client,
    *,
    contents: str,
    gen_config: types.GenerateContentConfig,
):
    """Try configured Gemini model, falling back across flash models on 503/429/404."""
    ordered_models: list[str] = []
    for candidate in (config.get_gemini_model(), *FALLBACK_MODELS):
        if candidate and candidate not in ordered_models:
            ordered_models.append(candidate)

    last_exc: Exception | None = None
    for idx, model_name in enumerate(ordered_models):
        try:
            return client.models.generate_content(
                model=model_name,
                contents=contents,
                config=gen_config,
            )
        except Exception as exc:
            last_exc = exc
            if not _is_retryable_model_error(exc) or idx == len(ordered_models) - 1:
                raise
            time.sleep(0.5)

    assert last_exc is not None
    raise last_exc


def parse_cv_to_profile(cv_text: str) -> MasterProfile:
    """Use Gemini structured output to parse raw CV text into MasterProfile."""
    client = _get_client()
    response = _generate_with_fallback(
        client,
        contents=f"Parse the following CV text into MasterProfile:\n\n{cv_text[:20000]}",
        gen_config=types.GenerateContentConfig(
            system_instruction=PARSE_CV_SYSTEM_PROMPT,
            response_mime_type="application/json",
            response_schema=MasterProfile,
            temperature=0.1,
        ),
    )
    if response.parsed is not None and isinstance(response.parsed, MasterProfile):
        return response.parsed
    if response.text:
        return MasterProfile.model_validate_json(response.text)
    raise RuntimeError("Gemini returned an empty response while parsing the CV.")


def tailor_application(
    *,
    profile: MasterProfile,
    company: str,
    role_title: str,
    job_description: str,
    track: str = "auto",
) -> TailorResult:
    """Use Gemini structured output to tailor the resume and application materials."""
    client = _get_client()
    prompt = (
        f"Target Company: {company}\n"
        f"Target Role: {role_title}\n"
        f"Requested Track Focus: {track}\n\n"
        f"--- JOB DESCRIPTION ---\n{job_description[:14000]}\n\n"
        f"--- CANDIDATE MASTER PROFILE (JSON) ---\n{profile.model_dump_json(indent=2)}"
    )
    response = _generate_with_fallback(
        client,
        contents=prompt,
        gen_config=types.GenerateContentConfig(
            system_instruction=TAILOR_SYSTEM_PROMPT,
            response_mime_type="application/json",
            response_schema=TailorResult,
            temperature=0.2,
        ),
    )
    if response.parsed is not None and isinstance(response.parsed, TailorResult):
        return response.parsed
    if response.text:
        return TailorResult.model_validate_json(response.text)
    raise RuntimeError("Gemini returned an empty response while tailoring the application.")


# --- Offline Demo Mode (deterministic keyword-overlap tailoring) ---

_KNOWN_KEYWORDS = [
    "Python", "Go", "Java", "C++", "TypeScript", "JavaScript", "SQL", "Rust",
    "PyTorch", "TensorFlow", "scikit-learn", "XGBoost", "Hugging Face", "LangChain",
    "LangGraph", "RAG", "LLM", "NLP", "Computer Vision", "FAISS", "Pandas", "NumPy",
    "FastAPI", "Django", "Flask", "PostgreSQL", "MySQL", "Redis", "MongoDB",
    "Docker", "Kubernetes", "Kafka", "gRPC", "GraphQL", "REST", "AWS", "GCP",
    "Terraform", "Spark", "Airflow", "dbt", "Prometheus", "pytest", "Git",
]


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower()).strip()


def _detect_track(role_title: str, jd_lower: str, requested_track: str) -> str:
    if requested_track and requested_track != "auto":
        return requested_track
    ml_hits = sum(
        1
        for kw in ("machine learning", "ml", "ai", "data science", "pytorch", "llm", "nlp", "model", "rag")
        if re.search(rf"\b{re.escape(kw)}\b", f"{role_title.lower()} {jd_lower}")
    )
    be_hits = sum(
        1
        for kw in ("backend", "api", "distributed", "microservice", "database", "fastapi", "go", "kafka", "grpc")
        if re.search(rf"\b{re.escape(kw)}\b", f"{role_title.lower()} {jd_lower}")
    )
    if ml_hits > be_hits:
        return "AI / ML / Data Science"
    if be_hits > ml_hits:
        return "Backend SWE"
    return "AI / ML & Backend SWE"


def _overlap_score(text: str, jd_tokens: set[str]) -> int:
    tokens = set(re.findall(r"[a-z0-9\+\#\.]{2,}", text.lower()))
    return len(tokens & jd_tokens)


def build_demo_tailor_result(
    *,
    profile: MasterProfile,
    company: str,
    role_title: str,
    job_description: str,
    track: str = "auto",
) -> TailorResult:
    """Deterministic offline tailoring engine for testing without a Gemini API key."""
    jd_lower = _normalize(job_description)
    jd_tokens = set(re.findall(r"[a-z0-9\+\#\.]{2,}", jd_lower))
    detected_track = _detect_track(role_title, jd_lower, track)

    profile_skills_flat: list[str] = [
        item for cat in profile.skills for item in cat.items
    ]
    profile_blob = _normalize(
        " ".join(profile_skills_flat)
        + " "
        + " ".join(b for exp in profile.experience for b in exp.bullets)
        + " "
        + " ".join(
            f"{p.name} {' '.join(p.tech_stack)} {' '.join(p.bullets)}"
            for p in profile.projects
        )
    )

    matched_skills: list[str] = []
    seen_matched: set[str] = set()
    for skill in profile_skills_flat:
        s_low = skill.lower()
        if (s_low in jd_lower or any(tok in jd_tokens for tok in s_low.split())) and s_low not in seen_matched:
            matched_skills.append(skill)
            seen_matched.add(s_low)

    missing_skills: list[str] = []
    for kw in _KNOWN_KEYWORDS:
        kw_low = kw.lower()
        if re.search(rf"\b{re.escape(kw_low)}\b", jd_lower) and kw_low not in profile_blob:
            missing_skills.append(kw)

    total_relevant = max(len(matched_skills) + len(missing_skills), 1)
    raw_score = round(48 + 47 * (len(matched_skills) / total_relevant))
    match_score = max(35, min(96, raw_score))

    sorted_projects = sorted(
        profile.projects,
        key=lambda p: _overlap_score(
            f"{p.name} {' '.join(p.tech_stack)} {' '.join(p.bullets)}", jd_tokens
        ),
        reverse=True,
    )[:3]

    sorted_experience = sorted(
        profile.experience,
        key=lambda e: _overlap_score(f"{e.role} {' '.join(e.bullets)}", jd_tokens),
        reverse=True,
    )[:3]

    prioritized_skills: list[SkillCategory] = []
    for cat in profile.skills:
        ordered_items = sorted(
            cat.items,
            key=lambda item: (item.lower() in seen_matched, _overlap_score(item, jd_tokens)),
            reverse=True,
        )
        prioritized_skills.append(SkillCategory(category=cat.category, items=ordered_items))

    top_project = sorted_projects[0].name if sorted_projects else "recent technical systems"
    top_skills_str = ", ".join(matched_skills[:5]) if matched_skills else "Python, software architecture, and system design"

    tailoring_notes = [
        f"Detected focus track: {detected_track} (Demo Mode heuristic).",
        f"Prioritized {len(sorted_projects)} highest-overlap projects led by '{top_project}'.",
        f"Moved {len(matched_skills)} matched JD skills to the front of your Technical Skills lines.",
    ]
    if missing_skills:
        tailoring_notes.append(
            f"Flagged {len(missing_skills)} JD keywords not in your Master Profile so nothing is fabricated."
        )

    tailored_resume = TailoredResume(
        full_name=profile.full_name,
        email=profile.email,
        phone=profile.phone,
        location=profile.location,
        linkedin=profile.linkedin,
        github=profile.github,
        portfolio=profile.portfolio,
        headline=f"{detected_track} Intern Candidate",
        education=profile.education,
        skills=prioritized_skills,
        experience=sorted_experience,
        projects=sorted_projects,
    )

    cover_note = (
        f"Hi {company} Hiring Team,\n\n"
        f"I am excited to apply for the {role_title} internship at {company}. "
        f"Through my work in {detected_track}—including {top_project} and hands-on experience with {top_skills_str}—"
        f"I have built reliable, measurable systems and would love to bring that energy to your team."
    )

    screening_answers = [
        ScreeningAnswer(
            question="Why are you interested in this internship?",
            answer=(
                f"I am targeting {detected_track} roles where I can work on production systems and learn from strong engineers. "
                f"{company}'s {role_title} aligns directly with my coursework and hands-on projects using {top_skills_str}."
            ),
        ),
        ScreeningAnswer(
            question="Tell us about a technical project or system you built that relates to this role.",
            answer=(
                f"Recently I built {top_project}"
                + (
                    f": {sorted_projects[0].bullets[0]}"
                    if sorted_projects and sorted_projects[0].bullets
                    else "."
                )
            ),
        ),
        ScreeningAnswer(
            question="Which technical skills and experiences make you a strong fit?",
            answer=(
                f"My strongest overlap with this role includes {top_skills_str}. "
                + (
                    f"Previously as {sorted_experience[0].role} at {sorted_experience[0].company}, "
                    f"I delivered production results under real latency and quality constraints."
                    if sorted_experience
                    else "I have applied these across multiple end-to-end engineering projects."
                )
            ),
        ),
    ]

    return TailorResult(
        match_score=match_score,
        role_track_detected=detected_track,
        summary_reasoning=(
            f"Demo Mode matched {len(matched_skills)} skills from your Master Profile against "
            f"{company}'s {role_title} description and ranked your experiences/projects by keyword overlap."
        ),
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        tailoring_notes=tailoring_notes,
        tailored_resume=tailored_resume,
        cover_note=cover_note,
        screening_answers=screening_answers,
    )


# --- Stage 2: Batched AI Deep Scoring ---

DEEP_SCORE_SYSTEM_PROMPT = """You are a technical internship recruiter evaluating how strongly a student's MasterProfile matches each internship posting.

Rules:
1. Return one JobDeepScoreItem for EVERY job_id provided, preserving the exact job_id.
2. Score strictly based on factual overlap with the candidate's real MasterProfile (0-100). Be realistic and differentiated across jobs.
3. Keep `verdict` concise (1-2 sentences explaining why this role is or is not a strong fit, referencing real candidate skills/projects).
4. List only honest `matched_skills` present in MasterProfile and real gaps in `missing_skills`.

SCORING RUBRIC FOR ai_score (be calibrated and avoid defaulting to round numbers like 85):
- 0-40: Poor fit (wrong degree/PhD-only requirement or largely mismatched tech stack)
- 41-64: Partial fit (some overlapping fundamentals, several required technologies missing)
- 65-80: Solid/strong fit (matches core language/track and several required tools)
- 81-95: Exceptional fit (near-complete stack, track, and real project alignment)
"""


def deep_score_jobs(
    *,
    profile: MasterProfile,
    jobs: list[DiscoveredJob],
) -> JobDeepScoreBatch:
    """Batch-score up to 15 discovered internships in a single Gemini call."""
    if not jobs:
        return JobDeepScoreBatch(scores=[])
    client = _get_client()

    compact_profile = {
        "target_tracks": profile.target_tracks,
        "summary": profile.summary,
        "skills": [f"{c.category}: {', '.join(c.items)}" for c in profile.skills],
        "education": [f"{e.degree} at {e.institution} ({e.graduation})" for e in profile.education],
        "experience": [f"{e.role} at {e.company}: {' '.join(e.bullets[:2])}" for e in profile.experience[:3]],
        "projects": [f"{p.name} ({', '.join(p.tech_stack)}): {' '.join(p.bullets[:1])}" for p in profile.projects[:4]],
    }
    compact_jobs = [
        (
            f"- job_id: {j.id}\n"
            f"  company: {j.company}\n"
            f"  role_title: {j.role_title}\n"
            f"  location: {j.location} (remote={j.is_remote})\n"
            f"  track: {j.track}\n"
            f"  snippet: {(j.description or '')[:700]}"
        )
        for j in jobs[:15]
    ]

    prompt = (
        f"--- CANDIDATE PROFILE SUMMARY ---\n{compact_profile}\n\n"
        f"--- INTERNSHIP POSTINGS ({len(compact_jobs)}) ---\n" + "\n\n".join(compact_jobs)
    )
    response = _generate_with_fallback(
        client,
        contents=prompt,
        gen_config=types.GenerateContentConfig(
            system_instruction=DEEP_SCORE_SYSTEM_PROMPT,
            response_mime_type="application/json",
            response_schema=JobDeepScoreBatch,
            temperature=0.15,
        ),
    )
    if response.parsed is not None and isinstance(response.parsed, JobDeepScoreBatch):
        return response.parsed
    if response.text:
        return JobDeepScoreBatch.model_validate_json(response.text)
    raise RuntimeError("Gemini returned an empty response during deep scoring.")


def build_demo_deep_scores(
    *,
    profile: MasterProfile,
    jobs: list[DiscoveredJob],
) -> JobDeepScoreBatch:
    """Offline heuristic deep-score verdicts for Demo Mode testing."""
    items: list[JobDeepScoreItem] = []
    for job in jobs[:15]:
        boosted = min(97, max(35, job.local_score + (3 if job.is_remote or "egypt" in job.region_tags else 0)))
        skills_note = (
            f"Matches {', '.join(job.matched_skills[:4])}"
            if job.matched_skills
            else f"Aligns with your {job.track} track"
        )
        items.append(
            JobDeepScoreItem(
                job_id=job.id,
                ai_score=boosted,
                verdict=f"Demo AI verdict: {skills_note} for {job.company}'s {job.role_title}.",
                matched_skills=job.matched_skills,
                missing_skills=job.missing_skills,
            )
        )
    return JobDeepScoreBatch(scores=items)
