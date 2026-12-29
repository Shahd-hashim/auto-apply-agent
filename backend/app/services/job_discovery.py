"""Multi-source internship discovery, filtering, region tagging, and local scoring."""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta, timezone
import hashlib
import re
from bs4 import BeautifulSoup
import httpx

from ..schemas import (
    DiscoveredJob,
    DiscoveryConfig,
    DiscoverySyncResponse,
    GitHubRepoFeed,
    MasterProfile,
    SyncSourceStat,
    VerifyLinksResponse,
    WatchlistCompany,
)
from . import storage

SIMPLIFY_URL = (
    "https://raw.githubusercontent.com/SimplifyJobs/"
    "Summer2027-Internships/dev/.github/scripts/listings.json"
)
REMOTIVE_URL = "https://remotive.com/api/remote-jobs?search=intern"
ARBEITNOW_URL = "https://www.arbeitnow.com/api/job-board-api"

USER_AGENT = "InternApplyAI/0.2 (+https://github.com/Shahd-hashim/auto-apply-agent)"

_KNOWN_SKILLS = (
    "Python", "Go", "Java", "C++", "TypeScript", "JavaScript", "SQL", "Rust",
    "PyTorch", "TensorFlow", "scikit-learn", "XGBoost", "Hugging Face", "LangChain",
    "LangGraph", "RAG", "LLM", "NLP", "Computer Vision", "FAISS", "Pandas", "NumPy",
    "FastAPI", "Django", "Flask", "Node.js", "PostgreSQL", "MySQL", "Redis", "MongoDB",
    "Docker", "Kubernetes", "Kafka", "gRPC", "GraphQL", "REST", "AWS", "GCP", "Azure",
    "Terraform", "Spark", "Airflow", "dbt", "Prometheus", "pytest", "Git", "Linux",
)

_INTERN_POSITIVE = re.compile(
    r"\b(intern|internship|co-?op|working student|summer 202[67]|fall 202[67]|"
    r"winter 202[67]|spring 202[67]|student developer|student engineer|trainee|"
    r"graduate intern|research intern)\b",
    re.IGNORECASE,
)

_INTERN_NEGATIVE = re.compile(
    r"\b(senior|sr\.|staff|principal|lead|director|vp|vice president|head of|"
    r"manager|architect|account executive)\b",
    re.IGNORECASE,
)

_TECH_POSITIVE = re.compile(
    r"\b(software|swe|backend|back-end|full[- ]?stack|machine learning|ml|ai|"
    r"artificial intelligence|data scien|data engineer|deep learning|nlp|llm|"
    r"computer vision|research|python|golang|platform|infrastructure|cloud|"
    r"devops|sre|distributed|systems|api|developer|engineer|genai|generative)\b",
    re.IGNORECASE,
)

_NON_TECH_NEGATIVE = re.compile(
    r"\b(sales|marketing|recruiter|recruiting|talent|human resources|hr\b|"
    r"legal|counsel|accounting|finance|fp&a|audit|graphic design|copywriter|"
    r"customer success|business development|account manager|supply chain|"
    r"mechanical|electrical|civil|chemical|pcb|rtl|asic|fpga|hardware)\b",
    re.IGNORECASE,
)

_ML_TERMS = (
    "machine learning", "ml", "ai", "artificial intelligence", "data science",
    "data scientist", "pytorch", "tensorflow", "llm", "nlp", "rag", "deep learning",
    "computer vision", "generative", "genai", "research scientist", "model",
)

_BE_TERMS = (
    "backend", "back-end", "api", "distributed", "microservice", "database",
    "fastapi", "django", "flask", "kafka", "grpc", "redis", "postgresql",
    "platform", "infrastructure", "systems", "cloud", "sre",
)

_EGYPT_PAT = re.compile(
    r"\b(egypt|cairo|giza|smart village|maadi|new cairo|nasr city)\b|"
    r"\balexandria\b(?!,\s*(?:va|virginia|la|louisiana|mn|minnesota|ky|kentucky|in|indiana|us|usa)\b)",
    re.I,
)
_MENA_PAT = re.compile(
    r"\b(mena|middle east|dubai|uae|abu dhabi|riyadh|saudi|ksa|jordan|amman|"
    r"morocco|casablanca|tunisia|qatar|doha|kuwait|bahrain|oman|lebanon|beirut|emea)\b",
    re.I,
)
_REMOTE_PAT = re.compile(r"\b(remote|worldwide|anywhere|work from home|wfh|distributed|global)\b", re.I)
_EUROPE_PAT = re.compile(
    r"\b(europe|eu\b|uk\b|united kingdom|london|germany|berlin|munich|france|paris|"
    r"netherlands|amsterdam|ireland|dublin|spain|madrid|barcelona|sweden|stockholm|"
    r"switzerland|zurich|poland|warsaw|austria|vienna|italy|milan|belgium|denmark|finland|norway)\b",
    re.I,
)
_US_PAT = re.compile(
    r"\b(united states|usa|u\.s\.|california|san francisco|new york|nyc|seattle|"
    r"austin|boston|chicago|atlanta|los angeles|san jose|mountain view|palo alto|"
    r"redmond|menlo park|sunnyvale|bellevue|toronto|vancouver|canada|waterloo|"
    r",\s*(ca|ny|wa|tx|ma|il|ga|va|co|nc|pa|nj|md|mi|oh|fl|or|az|ut|mn|on|bc|qc))\b",
    re.I,
)


def make_job_id(source: str, key: str) -> str:
    """Create a deterministic 16-char ID for deduplication across syncs."""
    return hashlib.sha1(f"{source}:{key}".encode("utf-8")).hexdigest()[:16]


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _epoch_to_iso(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, (int, float)):
        ts = float(value)
        if ts > 1e12:  # epoch milliseconds (e.g., Lever)
            ts /= 1000.0
        try:
            return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat()
        except (OSError, OverflowError, ValueError):
            return ""
    return ""


def _html_to_text(raw: str, max_chars: int = 8000) -> str:
    if not raw:
        return ""
    if "<" in raw and ">" in raw:
        soup = BeautifulSoup(raw, "html.parser")
        for tag in soup(["script", "style"]):
            tag.decompose()
        lines = [ln.strip() for ln in soup.get_text("\n").splitlines() if ln.strip()]
        text = "\n".join(lines)
    else:
        text = raw.strip()
    if len(text) > max_chars:
        text = text[:max_chars].rstrip() + "\n...[truncated]"
    return text


def is_internship_role(title: str, extra: str = "", source: str = "") -> bool:
    """Return True if posting looks like a student/internship role."""
    if source == "simplify2027":
        return not _INTERN_NEGATIVE.search(title) or bool(_INTERN_POSITIVE.search(title))
    combined = f"{title} {extra}"
    if not _INTERN_POSITIVE.search(combined):
        return False
    if _INTERN_NEGATIVE.search(title) and not re.search(r"\bintern\b", title, re.I):
        return False
    return True


def is_relevant_tech_role(title: str, category: str = "", description: str = "") -> bool:
    """Filter to software, backend, data, and AI/ML engineering roles."""
    title_cat = f"{title} {category}"
    if _NON_TECH_NEGATIVE.search(title) and not re.search(
        r"\b(software|ml|ai|machine learning|backend|data)\b", title, re.I
    ):
        return False
    if _TECH_POSITIVE.search(title_cat):
        return True
    if category.lower() in {"software", "ai/ml/data", "data science, ai & machine learning", "data"}:
        return True
    return bool(description and _TECH_POSITIVE.search(description[:400]))


def classify_track(title: str, category: str = "", description: str = "") -> str:
    """Classify a posting into AI/ML, Backend SWE, Hybrid, or general SWE."""
    primary = f"{title} {category}".lower()
    desc_head = description[:1200].lower()
    ml_hits = sum(2 for kw in _ML_TERMS if re.search(rf"\b{re.escape(kw)}\b", primary))
    ml_hits += sum(1 for kw in _ML_TERMS if re.search(rf"\b{re.escape(kw)}\b", desc_head))
    be_hits = sum(2 for kw in _BE_TERMS if re.search(rf"\b{re.escape(kw)}\b", primary))
    be_hits += sum(1 for kw in _BE_TERMS if re.search(rf"\b{re.escape(kw)}\b", desc_head))

    if ml_hits >= 2 and be_hits >= 2 and abs(ml_hits - be_hits) <= 2:
        return "AI / ML + Backend"
    if ml_hits > be_hits and ml_hits >= 2:
        return "AI / ML / Data Science"
    if be_hits > ml_hits and be_hits >= 2:
        return "Backend SWE"
    return "Software Engineering"


def extract_region_tags(location: str, is_remote_flag: bool = False) -> tuple[bool, list[str]]:
    """Detect normalized region tags and remote flag from location metadata."""
    loc = location or ""
    tags: list[str] = []

    is_remote = bool(is_remote_flag or _REMOTE_PAT.search(loc))
    has_egypt = bool(_EGYPT_PAT.search(loc))
    if has_egypt and ("egypt" in loc.lower() or "cairo" in loc.lower() or "giza" in loc.lower() or not _US_PAT.search(loc)):
        tags.append("egypt")
        tags.append("mena")
    elif _MENA_PAT.search(loc):
        tags.append("mena")

    if is_remote:
        tags.append("remote")
    if _EUROPE_PAT.search(loc):
        tags.append("europe")
    if _US_PAT.search(loc):
        tags.append("us")
    if not tags:
        tags.append("global")
    return is_remote, tags


def _matches_preferred_regions(job: DiscoveredJob, preferred_regions: list[str]) -> bool:
    if not preferred_regions:
        return True
    prefs = {r.lower().strip() for r in preferred_regions if r.strip()}
    if "egypt" in prefs:
        prefs.add("mena")
    return any(tag in prefs for tag in job.region_tags)


def score_job_locally(
    *,
    profile: MasterProfile,
    role_title: str,
    track: str,
    description: str,
    region_tags: list[str],
    preferred_regions: list[str] | None = None,
) -> tuple[int, list[str], list[str]]:
    """Calibrated local heuristic scoring (0-100) with Bayesian smoothing and stub cap."""
    prefs = {r.lower() for r in (preferred_regions or ["remote", "egypt"])}
    blob = f"{role_title} {track} {description}".lower()
    has_full_desc = len(description.strip()) >= 250

    profile_skills = [item for cat in profile.skills for item in cat.items]
    profile_blob = (
        " ".join(profile_skills)
        + " "
        + " ".join(b for e in profile.experience for b in e.bullets)
        + " "
        + " ".join(f"{p.name} {' '.join(p.tech_stack)} {' '.join(p.bullets)}" for p in profile.projects)
    ).lower()

    matched: list[str] = []
    seen_matched: set[str] = set()
    for skill in profile_skills:
        s_low = skill.lower().strip()
        if not s_low or s_low in seen_matched:
            continue
        pattern = rf"(?<![a-z0-9]){re.escape(s_low)}(?![a-z0-9])"
        if re.search(pattern, blob):
            matched.append(skill)
            seen_matched.add(s_low)

    missing: list[str] = []
    if len(description) >= 80:
        for kw in _KNOWN_SKILLS:
            kw_low = kw.lower()
            pattern = rf"(?<![a-z0-9]){re.escape(kw_low)}(?![a-z0-9])"
            if re.search(pattern, blob) and not re.search(pattern, profile_blob):
                missing.append(kw)

    # Bayesian-smoothed skill overlap avoids 1/1 = 100% inflation on short stubs
    prior = 3 if has_full_desc else 5
    skill_ratio = len(matched) / (len(matched) + len(missing) + prior)
    skill_pts = round(38 * skill_ratio) + min(14, len(matched) * 2)

    # Track alignment with MasterProfile target tracks
    target_blob = " ".join(profile.target_tracks).lower()
    track_pts = 4
    if track == "AI / ML + Backend":
        track_pts = 14
    elif track == "AI / ML / Data Science" and any(k in target_blob for k in ("ai", "ml", "data", "machine learning")):
        track_pts = 14
    elif track == "Backend SWE" and any(k in target_blob for k in ("backend", "swe", "software")):
        track_pts = 14
    elif track == "Software Engineering":
        track_pts = 8

    # Gentle region preference boost (keeps technical fit dominant)
    region_pts = 0
    if "egypt" in region_tags and "egypt" in prefs:
        region_pts = 5
    elif "remote" in region_tags and "remote" in prefs:
        region_pts = 4
    elif "mena" in region_tags and "egypt" in prefs:
        region_pts = 3

    intern_pts = 4 if _INTERN_POSITIVE.search(role_title) else 1
    raw_score = 26 + skill_pts + track_pts + region_pts + intern_pts

    if not has_full_desc:
        score = max(30, min(78, raw_score))
    else:
        score = max(25, min(92, raw_score))
    return score, matched[:10], missing[:6]


def _build_job(
    *,
    source: str,
    raw_id: str,
    company: str,
    role_title: str,
    location: str,
    job_url: str,
    description: str,
    posted_at: str,
    sponsorship: str = "",
    category: str = "",
    is_remote_flag: bool = False,
    region_hint: str = "",
    profile: MasterProfile,
    preferred_regions: list[str],
) -> DiscoveredJob:
    clean_loc = location.strip()
    is_blank_loc = not clean_loc or clean_loc.lower() in {"unspecified", "-", "n/a"}
    display_loc = region_hint.strip() if (is_blank_loc and region_hint) else (clean_loc or "Unspecified")

    is_remote, region_tags = extract_region_tags(display_loc, is_remote_flag=is_remote_flag)
    if region_hint and is_blank_loc:
        hint_remote, hint_tags = extract_region_tags(region_hint, is_remote_flag=is_remote_flag)
        is_remote = is_remote or hint_remote
        region_tags = hint_tags
    track = classify_track(role_title, category, description)
    local_score, matched, missing = score_job_locally(
        profile=profile,
        role_title=role_title,
        track=track,
        description=description,
        region_tags=region_tags,
        preferred_regions=preferred_regions,
    )
    return DiscoveredJob(
        id=make_job_id(source, raw_id),
        source=source,
        company=company.strip() or "Unknown",
        role_title=role_title.strip(),
        location=clean_loc,
        is_remote=is_remote,
        region_tags=region_tags,
        track=track,
        job_url=job_url.strip(),
        description=description.strip(),
        posted_at=posted_at,
        sponsorship=sponsorship.strip(),
        local_score=local_score,
        matched_skills=matched,
        missing_skills=missing,
        feed_status="new",
        discovered_at=_utc_now_iso(),
    )


# --- Source Fetchers ---


async def fetch_simplify_jobs(
    client: httpx.AsyncClient,
    profile: MasterProfile,
    cfg: DiscoveryConfig,
) -> tuple[list[DiscoveredJob], SyncSourceStat]:
    source = "simplify2027"
    try:
        resp = await client.get(SIMPLIFY_URL, timeout=20.0)
        resp.raise_for_status()
        items = resp.json()
    except Exception as exc:
        return [], SyncSourceStat(source=source, error=str(exc)[:180])

    fetched = 0
    candidates: list[DiscoveredJob] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        if not item.get("active") or not item.get("is_visible", True):
            continue
        fetched += 1
        title = str(item.get("title") or "").strip()
        category = str(item.get("category") or "").strip()
        if not title or not is_relevant_tech_role(title, category):
            continue
        if cfg.internship_only and not is_internship_role(title, category, source=source):
            continue

        locs = item.get("locations") or []
        loc_str = ", ".join(str(x) for x in locs if x) if isinstance(locs, list) else str(locs)
        url = str(item.get("url") or "").strip()
        raw_id = str(item.get("id") or f"{item.get('company_name')}:{title}:{url}")
        desc = (
            f"{item.get('company_name', '')} — {title}. Category: {category}. "
            f"Locations: {loc_str}. Terms: {', '.join(item.get('terms') or [])}."
        )
        candidates.append(
            _build_job(
                source=source,
                raw_id=raw_id,
                company=str(item.get("company_name") or ""),
                role_title=title,
                location=loc_str,
                job_url=url,
                description=desc,
                posted_at=_epoch_to_iso(item.get("date_posted") or item.get("date_updated")),
                sponsorship=str(item.get("sponsorship") or ""),
                category=category,
                profile=profile,
                preferred_regions=cfg.preferred_regions,
            )
        )

    candidates.sort(key=lambda j: (j.local_score, j.posted_at), reverse=True)
    if not cfg.include_all_regions:
        preferred = [j for j in candidates if _matches_preferred_regions(j, cfg.preferred_regions)]
        kept = preferred[:200]
    else:
        kept = candidates[:200]

    return kept, SyncSourceStat(source=source, fetched=fetched, kept=len(kept))


async def fetch_remotive_jobs(
    client: httpx.AsyncClient,
    profile: MasterProfile,
    cfg: DiscoveryConfig,
) -> tuple[list[DiscoveredJob], SyncSourceStat]:
    source = "remotive"
    try:
        resp = await client.get(REMOTIVE_URL)
        resp.raise_for_status()
        items = resp.json().get("jobs") or []
    except Exception as exc:
        return [], SyncSourceStat(source=source, error=str(exc)[:180])

    kept: list[DiscoveredJob] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        category = str(item.get("category") or "").strip()
        desc = _html_to_text(str(item.get("description") or ""))
        tags_str = " ".join(str(t) for t in (item.get("tags") or []))
        if not title or not is_relevant_tech_role(title, category, f"{tags_str} {desc}"):
            continue
        if cfg.internship_only and not is_internship_role(title, str(item.get("job_type") or "")):
            continue

        loc = str(item.get("candidate_required_location") or "Worldwide Remote").strip()
        if "remote" not in loc.lower():
            loc = f"Remote — {loc}"
        kept.append(
            _build_job(
                source=source,
                raw_id=str(item.get("id") or item.get("url")),
                company=str(item.get("company_name") or ""),
                role_title=title,
                location=loc,
                job_url=str(item.get("url") or ""),
                description=desc,
                posted_at=str(item.get("publication_date") or ""),
                category=category,
                is_remote_flag=True,
                profile=profile,
                preferred_regions=cfg.preferred_regions,
            )
        )
    return kept, SyncSourceStat(source=source, fetched=len(items), kept=len(kept))


async def fetch_arbeitnow_jobs(
    client: httpx.AsyncClient,
    profile: MasterProfile,
    cfg: DiscoveryConfig,
) -> tuple[list[DiscoveredJob], SyncSourceStat]:
    source = "arbeitnow"
    try:
        resp = await client.get(ARBEITNOW_URL)
        resp.raise_for_status()
        items = resp.json().get("data") or []
    except Exception as exc:
        return [], SyncSourceStat(source=source, error=str(exc)[:180])

    kept: list[DiscoveredJob] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        tags = item.get("tags") or []
        job_types = item.get("job_types") or []
        category = " ".join(str(t) for t in tags)
        extra = " ".join(str(t) for t in job_types)
        desc = _html_to_text(str(item.get("description") or ""))
        if not title or not is_relevant_tech_role(title, category, desc):
            continue
        if cfg.internship_only and not is_internship_role(title, extra):
            continue

        job = _build_job(
            source=source,
            raw_id=str(item.get("slug") or item.get("url")),
            company=str(item.get("company_name") or ""),
            role_title=title,
            location=str(item.get("location") or ""),
            job_url=str(item.get("url") or ""),
            description=desc,
            posted_at=_epoch_to_iso(item.get("created_at")),
            category=category,
            is_remote_flag=bool(item.get("remote")),
            profile=profile,
            preferred_regions=cfg.preferred_regions,
        )
        if cfg.include_all_regions or _matches_preferred_regions(job, cfg.preferred_regions):
            kept.append(job)

    return kept, SyncSourceStat(source=source, fetched=len(items), kept=len(kept))


async def fetch_greenhouse_board(
    client: httpx.AsyncClient,
    company: WatchlistCompany,
    profile: MasterProfile,
    cfg: DiscoveryConfig,
) -> tuple[list[DiscoveredJob], SyncSourceStat]:
    source = f"greenhouse:{company.slug}"
    url = f"https://boards-api.greenhouse.io/v1/boards/{company.slug}/jobs?content=true"
    try:
        resp = await client.get(url)
        resp.raise_for_status()
        items = resp.json().get("jobs") or []
    except Exception as exc:
        return [], SyncSourceStat(source=source, error=str(exc)[:180])

    kept: list[DiscoveredJob] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        desc = _html_to_text(str(item.get("content") or ""))
        if not title or not is_relevant_tech_role(title, "", desc):
            continue
        if cfg.internship_only and not is_internship_role(title):
            continue

        loc_obj = item.get("location") or {}
        loc = str(loc_obj.get("name") or "") if isinstance(loc_obj, dict) else str(loc_obj)
        job = _build_job(
            source=source,
            raw_id=str(item.get("id") or item.get("absolute_url")),
            company=company.name,
            role_title=title,
            location=loc,
            job_url=str(item.get("absolute_url") or ""),
            description=desc,
            posted_at=str(item.get("updated_at") or ""),
            region_hint=company.region_hint,
            profile=profile,
            preferred_regions=cfg.preferred_regions,
        )
        if cfg.include_all_regions or _matches_preferred_regions(job, cfg.preferred_regions):
            kept.append(job)

    return kept, SyncSourceStat(source=source, fetched=len(items), kept=len(kept))


async def fetch_lever_board(
    client: httpx.AsyncClient,
    company: WatchlistCompany,
    profile: MasterProfile,
    cfg: DiscoveryConfig,
) -> tuple[list[DiscoveredJob], SyncSourceStat]:
    source = f"lever:{company.slug}"
    url = f"https://api.lever.co/v0/postings/{company.slug}?mode=json"
    try:
        resp = await client.get(url)
        resp.raise_for_status()
        items = resp.json()
        if not isinstance(items, list):
            items = []
    except Exception as exc:
        return [], SyncSourceStat(source=source, error=str(exc)[:180])

    kept: list[DiscoveredJob] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        title = str(item.get("text") or "").strip()
        cats = item.get("categories") or {}
        cat_str = f"{cats.get('team', '')} {cats.get('department', '')}" if isinstance(cats, dict) else ""
        lists_text = "\n".join(
            f"{lst.get('text', '')}\n{_html_to_text(lst.get('content', ''), 2000)}"
            for lst in (item.get("lists") or [])
            if isinstance(lst, dict)
        )
        desc = (str(item.get("descriptionPlain") or "") + "\n" + lists_text).strip()[:8000]
        commitment = str(cats.get("commitment") or "") if isinstance(cats, dict) else ""
        if not title or not is_relevant_tech_role(title, cat_str, desc):
            continue
        if cfg.internship_only and not is_internship_role(title, commitment):
            continue

        loc = str(cats.get("location") or "") if isinstance(cats, dict) else ""
        workplace = str(item.get("workplaceType") or "")
        is_remote = workplace.lower() == "remote" or "remote" in loc.lower()
        job = _build_job(
            source=source,
            raw_id=str(item.get("id") or item.get("hostedUrl")),
            company=company.name,
            role_title=title,
            location=loc or workplace,
            job_url=str(item.get("hostedUrl") or item.get("applyUrl") or ""),
            description=desc,
            posted_at=_epoch_to_iso(item.get("createdAt")),
            category=cat_str,
            is_remote_flag=is_remote,
            region_hint=company.region_hint,
            profile=profile,
            preferred_regions=cfg.preferred_regions,
        )
        if cfg.include_all_regions or _matches_preferred_regions(job, cfg.preferred_regions):
            kept.append(job)

    return kept, SyncSourceStat(source=source, fetched=len(items), kept=len(kept))


async def fetch_ashby_board(
    client: httpx.AsyncClient,
    company: WatchlistCompany,
    profile: MasterProfile,
    cfg: DiscoveryConfig,
) -> tuple[list[DiscoveredJob], SyncSourceStat]:
    source = f"ashby:{company.slug}"
    url = f"https://api.ashbyhq.com/posting-api/job-board/{company.slug}"
    try:
        resp = await client.get(url)
        resp.raise_for_status()
        items = resp.json().get("jobs") or []
    except Exception as exc:
        return [], SyncSourceStat(source=source, error=str(exc)[:180])

    kept: list[DiscoveredJob] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        dept = f"{item.get('department', '')} {item.get('team', '')}"
        desc = str(item.get("descriptionPlain") or "") or _html_to_text(str(item.get("descriptionHtml") or ""))
        emp_type = str(item.get("employmentType") or "")
        if not title or not is_relevant_tech_role(title, dept, desc):
            continue
        if cfg.internship_only and not is_internship_role(title, emp_type):
            continue

        secondary = item.get("secondaryLocations") or []
        sec_names = [
            str(s.get("location") or "") if isinstance(s, dict) else str(s)
            for s in secondary
        ]
        loc = ", ".join(x for x in [str(item.get("location") or ""), *sec_names] if x)
        is_remote = bool(item.get("isRemote")) or str(item.get("workplaceType") or "").lower() == "remote"
        job = _build_job(
            source=source,
            raw_id=str(item.get("id") or item.get("jobUrl")),
            company=company.name,
            role_title=title,
            location=loc,
            job_url=str(item.get("jobUrl") or item.get("applyUrl") or ""),
            description=desc[:8000],
            posted_at=str(item.get("publishedAt") or ""),
            category=dept,
            is_remote_flag=is_remote,
            region_hint=company.region_hint,
            profile=profile,
            preferred_regions=cfg.preferred_regions,
        )
        if cfg.include_all_regions or _matches_preferred_regions(job, cfg.preferred_regions):
            kept.append(job)

    return kept, SyncSourceStat(source=source, fetched=len(items), kept=len(kept))


async def fetch_workable_board(
    client: httpx.AsyncClient,
    company: WatchlistCompany,
    profile: MasterProfile,
    cfg: DiscoveryConfig,
) -> tuple[list[DiscoveredJob], SyncSourceStat]:
    source = f"workable:{company.slug}"
    url = f"https://apply.workable.com/api/v1/widget/accounts/{company.slug}"
    try:
        resp = await client.get(url)
        resp.raise_for_status()
        items = resp.json().get("jobs") or []
    except Exception as exc:
        return [], SyncSourceStat(source=source, error=str(exc)[:180])

    kept: list[DiscoveredJob] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or "").strip()
        dept = str(item.get("department") or item.get("function") or "")
        emp_type = str(item.get("employment_type") or "")
        if not title or not is_relevant_tech_role(title, dept):
            continue
        if cfg.internship_only and not is_internship_role(title, emp_type):
            continue

        loc_parts = [str(item.get("city") or ""), str(item.get("state") or ""), str(item.get("country") or "")]
        loc = ", ".join(p for p in loc_parts if p)
        job = _build_job(
            source=source,
            raw_id=str(item.get("shortcode") or item.get("url")),
            company=company.name,
            role_title=title,
            location=loc,
            job_url=str(item.get("url") or item.get("application_url") or ""),
            description=f"{company.name} — {title}. Department: {dept}. Location: {loc}.",
            posted_at=str(item.get("published_on") or item.get("created_at") or ""),
            category=dept,
            is_remote_flag=bool(item.get("telecommuting")),
            region_hint=company.region_hint,
            profile=profile,
            preferred_regions=cfg.preferred_regions,
        )
        if cfg.include_all_regions or _matches_preferred_regions(job, cfg.preferred_regions):
            kept.append(job)

    return kept, SyncSourceStat(source=source, fetched=len(items), kept=len(kept))


def _dispatch_watchlist(
    client: httpx.AsyncClient,
    company: WatchlistCompany,
    profile: MasterProfile,
    cfg: DiscoveryConfig,
):
    if company.provider == "greenhouse":
        return fetch_greenhouse_board(client, company, profile, cfg)
    if company.provider == "lever":
        return fetch_lever_board(client, company, profile, cfg)
    if company.provider == "ashby":
        return fetch_ashby_board(client, company, profile, cfg)
    return fetch_workable_board(client, company, profile, cfg)


# --- Generic Curated GitHub Markdown Table Parser (Jobright, SpeedyApply, Vansh, Egypt Guide) ---

_MD_LINK_URL = re.compile(r"\]\((https?://[^)\s]+)\)")
_HTML_HREF_URL = re.compile(r'href=["\'](https?://[^"\']+)["\']', re.I)
_BARE_URL = re.compile(r"(https?://[^\s<>|)]+)")
_MD_LINK_TEXT = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_REL_AGE_PAT = re.compile(r"^(\d+)\s*(d|w|mo|h)$", re.I)
_SHORT_DATE_PAT = re.compile(r"^([A-Za-z]{3,9})\s+(\d{1,2})(?:,?\s*(\d{4}))?$")
_CONTINUATION_MARKERS = {"", "↳", "↪", "└", "└─", '"', "”", "“", "-", "—", "–"}
_REDIRECT_HOSTS = ("jobright.ai/jobs/info/", "go.vansh.nyc/")


def _extract_first_url(cell: str) -> str:
    if not cell:
        return ""
    for pat in (_HTML_HREF_URL, _MD_LINK_URL, _BARE_URL):
        m = pat.search(cell)
        if m:
            return m.group(1).strip()
    return ""


def _clean_cell_text(cell: str) -> str:
    if not cell:
        return ""
    text = cell.strip()
    if "<" in text and ">" in text:
        soup = BeautifulSoup(text, "html.parser")
        text = soup.get_text(" ", strip=True)
    text = _MD_LINK_TEXT.sub(r"\1", text)
    text = text.replace("**", "").replace("__", "").replace("`", "")
    text = re.sub(r"\s+", " ", text).strip(" *")
    return text


def _parse_short_date(raw: str) -> str:
    cleaned = _clean_cell_text(raw).strip()
    if not cleaned:
        return ""
    now = datetime.now(timezone.utc)
    if re.match(r"^\d{4}-\d{2}-\d{2}", cleaned):
        return cleaned[:10] + "T00:00:00+00:00"
    m_rel = _REL_AGE_PAT.match(cleaned)
    if m_rel:
        qty = int(m_rel.group(1))
        unit = m_rel.group(2).lower()
        days = qty if unit == "d" else (qty * 7 if unit == "w" else (qty * 30 if unit == "mo" else 0))
        return (now - timedelta(days=days)).isoformat()
    m_short = _SHORT_DATE_PAT.match(cleaned)
    if m_short:
        mon_str, day_str, yr_str = m_short.groups()
        year = int(yr_str) if yr_str else now.year
        for fmt in ("%b %d %Y", "%B %d %Y"):
            try:
                dt = datetime.strptime(f"{mon_str} {day_str} {year}", fmt).replace(tzinfo=timezone.utc)
                if not yr_str and dt > now + timedelta(days=2):
                    dt = dt.replace(year=year - 1)
                return dt.isoformat()
            except ValueError:
                continue
    return ""


def _split_md_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [c.strip() for c in stripped.split("|")]


def _map_table_columns(headers: list[str]) -> dict[str, int] | None:
    col_map: dict[str, int] = {}
    for idx, raw_h in enumerate(headers):
        h = _clean_cell_text(raw_h).lower()
        if "company" in h and "company" not in col_map:
            col_map["company"] = idx
        elif any(k in h for k in ("job title", "internship title", "position", "role", "title")) and "title" not in col_map:
            col_map["title"] = idx
        elif "location" in h and "location" not in col_map:
            col_map["location"] = idx
        elif any(k in h for k in ("work model", "workplace", "mode")) and "work_model" not in col_map:
            col_map["work_model"] = idx
        elif any(k in h for k in ("posting", "application", "apply", "link", "url")) and "link" not in col_map:
            col_map["link"] = idx
        elif any(k in h for k in ("date", "posted", "age")) and "date" not in col_map:
            col_map["date"] = idx
        elif any(k in h for k in ("salary", "pay", "comp")) and "salary" not in col_map:
            col_map["salary"] = idx
    if "company" in col_map and "title" in col_map:
        return col_map
    return None


_ARCHIVED_HEADING = re.compile(
    r"\b(archived|archive|closed|expired|inactive|past|2023|2024|2025)\b",
    re.I,
)
_OLD_YEAR_TITLE = re.compile(r"\b(2023|2024|2025)\b")
_CURRENT_YEAR_TITLE = re.compile(r"\b(2026|2027|2028)\b")
_MD_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*$")


def parse_markdown_internship_table(
    markdown_text: str,
    repo: GitHubRepoFeed,
    profile: MasterProfile,
    cfg: DiscoveryConfig,
) -> tuple[int, list[DiscoveredJob]]:
    """Parse active GitHub README Markdown internship tables, skipping archived sections."""
    lines = markdown_text.splitlines()
    source = f"github:{repo.id}"
    fetched = 0
    candidates: list[DiscoveredJob] = []
    skip_until_level: int | None = None

    i = 0
    while i < len(lines) - 1:
        raw_line = lines[i]
        m_head = _MD_HEADING.match(raw_line.strip())
        if m_head:
            level = len(m_head.group(1))
            heading_text = m_head.group(2)
            if skip_until_level is not None and level <= skip_until_level:
                skip_until_level = None
            if _ARCHIVED_HEADING.search(heading_text):
                skip_until_level = level
            i += 1
            continue

        if skip_until_level is not None:
            i += 1
            continue

        line = raw_line.strip()
        next_line = lines[i + 1].strip()
        if not line.startswith("|") or not (next_line.startswith("|") and "---" in next_line):
            i += 1
            continue

        headers = _split_md_row(line)
        col_map = _map_table_columns(headers)
        if not col_map:
            i += 1
            continue

        i += 2
        last_company = ""
        while i < len(lines) and lines[i].strip().startswith("|"):
            cells = _split_md_row(lines[i])
            i += 1
            if len(cells) < 2:
                continue

            raw_comp = _clean_cell_text(cells[col_map["company"]]) if col_map["company"] < len(cells) else ""
            if raw_comp in _CONTINUATION_MARKERS or raw_comp.startswith("↳"):
                company = last_company
            else:
                company = raw_comp
                last_company = raw_comp
            if not company:
                continue

            title_cell = cells[col_map["title"]] if col_map["title"] < len(cells) else ""
            title = _clean_cell_text(title_cell)
            if not title:
                continue
            if _OLD_YEAR_TITLE.search(title) and not _CURRENT_YEAR_TITLE.search(title):
                continue

            link_cell = cells[col_map["link"]] if "link" in col_map and col_map["link"] < len(cells) else ""
            if "🔒" in link_cell or "🔒" in title_cell or link_cell.strip().lower() == "closed":
                continue

            job_url = _extract_first_url(link_cell) or _extract_first_url(title_cell)
            if not job_url.startswith(("http://", "https://")):
                continue

            fetched += 1
            if not is_relevant_tech_role(title, repo.default_track):
                continue
            if _INTERN_NEGATIVE.search(title) and not re.search(r"\bintern\b", title, re.I):
                continue

            loc_raw = _clean_cell_text(cells[col_map["location"]]) if "location" in col_map and col_map["location"] < len(cells) else ""
            work_model = _clean_cell_text(cells[col_map["work_model"]]) if "work_model" in col_map and col_map["work_model"] < len(cells) else ""
            date_raw = cells[col_map["date"]] if "date" in col_map and col_map["date"] < len(cells) else ""
            salary = _clean_cell_text(cells[col_map["salary"]]) if "salary" in col_map and col_map["salary"] < len(cells) else ""

            is_remote_flag = "remote" in work_model.lower() or "remote" in loc_raw.lower()
            loc_display = loc_raw or work_model or repo.region_hint or "Unspecified"
            if is_remote_flag and "remote" not in loc_display.lower():
                loc_display = f"{loc_display} (Remote)"

            desc_parts = [f"{company} — {title}."]
            if work_model:
                desc_parts.append(f"Work Model: {work_model}.")
            if loc_display:
                desc_parts.append(f"Location: {loc_display}.")
            if salary and salary.lower() not in {"n/a", "-", ""}:
                desc_parts.append(f"Compensation: {salary}.")
            desc_parts.append(f"Source: {repo.name}.")

            job = _build_job(
                source=source,
                raw_id=f"{company}:{title}:{job_url}",
                company=company,
                role_title=title,
                location=loc_display,
                job_url=job_url,
                description=" ".join(desc_parts),
                posted_at=_parse_short_date(date_raw),
                category=repo.default_track,
                is_remote_flag=is_remote_flag,
                region_hint=repo.region_hint,
                profile=profile,
                preferred_regions=cfg.preferred_regions,
            )
            if repo.default_track and job.track == "Software Engineering":
                job.track = repo.default_track
            candidates.append(job)

    candidates.sort(key=lambda j: (j.local_score, j.posted_at), reverse=True)
    if not cfg.include_all_regions:
        kept = [j for j in candidates if _matches_preferred_regions(j, cfg.preferred_regions)][:120]
    else:
        kept = candidates[:120]
    return fetched, kept


async def fetch_github_repo_feed(
    client: httpx.AsyncClient,
    repo: GitHubRepoFeed,
    profile: MasterProfile,
    cfg: DiscoveryConfig,
) -> tuple[list[DiscoveredJob], SyncSourceStat]:
    source = f"github:{repo.id}"
    try:
        resp = await client.get(repo.raw_url, timeout=20.0)
        resp.raise_for_status()
        markdown_text = resp.text
    except Exception as exc:
        return [], SyncSourceStat(source=source, error=str(exc)[:180])

    fetched, kept = parse_markdown_internship_table(markdown_text, repo, profile, cfg)
    return kept, SyncSourceStat(source=source, fetched=fetched, kept=len(kept))


def _dedupe_cross_source(jobs: list[DiscoveredJob]) -> list[DiscoveredJob]:
    """Deduplicate by ID first, then by normalized (company, role_title) keeping richest entry."""
    by_id: dict[str, DiscoveredJob] = {}
    for job in jobs:
        prev = by_id.get(job.id)
        if prev is None or len(job.description) > len(prev.description):
            by_id[job.id] = job

    def _norm_key(j: DiscoveredJob) -> tuple[str, str]:
        return (
            re.sub(r"[^a-z0-9]", "", j.company.lower()),
            re.sub(r"[^a-z0-9]", "", j.role_title.lower()),
        )

    def _quality(j: DiscoveredJob) -> tuple[int, int]:
        is_direct = 0 if any(r in j.job_url for r in _REDIRECT_HOSTS) else 1
        return (len(j.description) + (120 if is_direct else 0), j.local_score)

    by_role: dict[tuple[str, str], DiscoveredJob] = {}
    for job in by_id.values():
        key = _norm_key(job)
        prev = by_role.get(key)
        if prev is None or _quality(job) > _quality(prev):
            by_role[key] = job
    return list(by_role.values())


async def sync_discovery_sources(
    profile: MasterProfile,
    cfg: DiscoveryConfig,
) -> DiscoverySyncResponse:
    """Concurrently fetch, filter, locally score, and persist internships."""
    sem = asyncio.Semaphore(8)

    async def _guarded(coro):
        async with sem:
            return await coro

    headers = {"User-Agent": USER_AGENT, "Accept": "application/json, text/plain, */*"}
    async with httpx.AsyncClient(timeout=15.0, follow_redirects=True, headers=headers) as client:
        tasks = []
        if cfg.enable_simplify:
            tasks.append(_guarded(fetch_simplify_jobs(client, profile, cfg)))
        if cfg.enable_remotive:
            tasks.append(_guarded(fetch_remotive_jobs(client, profile, cfg)))
        if cfg.enable_arbeitnow:
            tasks.append(_guarded(fetch_arbeitnow_jobs(client, profile, cfg)))
        if cfg.enable_github_repos:
            for repo in cfg.github_repos:
                if repo.enabled:
                    tasks.append(_guarded(fetch_github_repo_feed(client, repo, profile, cfg)))
        if cfg.enable_watchlist:
            for company in cfg.watchlist:
                if company.enabled:
                    tasks.append(_guarded(_dispatch_watchlist(client, company, profile, cfg)))

        results = await asyncio.gather(*tasks, return_exceptions=True)

    all_jobs: list[DiscoveredJob] = []
    source_stats: list[SyncSourceStat] = []
    successful_github_ids: dict[str, set[str]] = {}
    total_fetched = 0

    for res in results:
        if isinstance(res, Exception):
            source_stats.append(SyncSourceStat(source="unknown", error=str(res)[:180]))
            continue
        jobs, stat = res
        source_stats.append(stat)
        total_fetched += stat.fetched
        all_jobs.extend(jobs)
        if stat.source.startswith("github:") and not stat.error:
            successful_github_ids[stat.source] = {j.id for j in jobs}

    deduped = _dedupe_cross_source(all_jobs)

    # Guarantee the feed isn't sparse if preferred regions yielded < 15 postings
    if not cfg.include_all_regions and len(deduped) < 15 and cfg.enable_simplify:
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True, headers=headers) as client:
            fallback_cfg = cfg.model_copy(update={"include_all_regions": True})
            global_jobs, _ = await fetch_simplify_jobs(client, profile, fallback_cfg)
        global_jobs.sort(key=lambda j: (j.local_score, j.posted_at), reverse=True)
        deduped = _dedupe_cross_source([*deduped, *global_jobs[:40]])

    new_jobs, updated_jobs = storage.upsert_discovered_jobs(deduped)

    # Prune stale un-saved rows from GitHub sources (e.g., archived 2024/2025 sections)
    for gh_source, valid_ids in successful_github_ids.items():
        storage.prune_stale_source_jobs(gh_source, valid_ids)

    return DiscoverySyncResponse(
        total_fetched=total_fetched,
        total_kept=len(deduped),
        new_jobs=new_jobs,
        updated_jobs=updated_jobs,
        synced_at=_utc_now_iso(),
        sources=source_stats,
    )


# --- Link Verification & On-Demand Full JD Enrichment ---

_CLOSED_PAGE_MARKERS = (
    "no longer accepting applications",
    "job has expired",
    "this job is closed",
    "position has been filled",
    "posting is no longer available",
    "job not found",
    "this posting is closed",
    "job you are looking for is no longer",
    "we're sorry, this job is no longer available",
    "sorry, this position is no longer available",
)

_BROWSER_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


async def verify_single_job_link(
    client: httpx.AsyncClient,
    job: DiscoveredJob,
) -> tuple[str, str | None]:
    """Check whether a job URL is live, closed/expired, or blocked/unknown."""
    url = (job.job_url or "").strip()
    if not url.startswith(("http://", "https://")):
        return "closed", None
    try:
        resp = await client.get(url, timeout=9.0)
    except Exception:
        return "unknown", None

    if resp.status_code in (404, 410):
        return "closed", None
    if resp.status_code in (401, 403, 405, 429, 999) or resp.status_code >= 500:
        return "unknown", None

    soup = BeautifulSoup(resp.text, "html.parser")
    page_title = soup.title.get_text(" ", strip=True).lower() if soup.title else ""
    for tag in soup(["script", "style", "noscript", "svg", "nav", "footer", "header"]):
        tag.decompose()
    main = soup.find("main") or soup.find("article") or soup.find(attrs={"role": "main"}) or soup.body or soup
    lines = [ln.strip() for ln in main.get_text("\n").splitlines() if ln.strip()]
    body_text = "\n".join(lines)
    check_blob = f"{page_title}\n{body_text[:4000]}".lower()

    if any(marker in check_blob for marker in _CLOSED_PAGE_MARKERS):
        return "closed", None

    if len(body_text) > 8000:
        body_text = body_text[:8000].rstrip() + "\n...[truncated]"
    return "live", (body_text if len(body_text) >= 250 else None)


async def verify_job_links(
    profile: MasterProfile,
    job_ids: list[str] | None = None,
    limit: int = 25,
) -> VerifyLinksResponse:
    """Concurrently verify external posting URLs and enrich live descriptions."""
    cfg = storage.load_discovery_config()
    if job_ids:
        targets = [
            job
            for jid in job_ids[:limit]
            if (job := storage.get_discovered_job(jid)) is not None
        ]
    else:
        active = storage.list_discovered_jobs(status="active", include_closed=True, limit=200)
        unchecked = [j for j in active if j.link_status == "unchecked"]
        targets = (unchecked or active)[:limit]

    if not targets:
        return VerifyLinksResponse(checked=0, live=0, closed=0, unknown=0)

    sem = asyncio.Semaphore(8)
    headers = {
        "User-Agent": _BROWSER_UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }

    async def _check(client: httpx.AsyncClient, job: DiscoveredJob):
        async with sem:
            status, fetched_desc = await verify_single_job_link(client, job)
            return job, status, fetched_desc

    async with httpx.AsyncClient(timeout=9.0, follow_redirects=True, headers=headers) as client:
        results = await asyncio.gather(*[_check(client, j) for j in targets])

    counts = {"live": 0, "closed": 0, "unknown": 0}
    checked_at = _utc_now_iso()
    for job, status, fetched_desc in results:
        counts[status] = counts.get(status, 0) + 1
        update_kw: dict[str, object] = {
            "link_status": status,
            "link_checked_at": checked_at,
        }
        if fetched_desc and len(fetched_desc) > len(job.description or "") + 100:
            new_score, matched, missing = score_job_locally(
                profile=profile,
                role_title=job.role_title,
                track=job.track,
                description=fetched_desc,
                region_tags=job.region_tags,
                preferred_regions=cfg.preferred_regions,
            )
            update_kw["description"] = fetched_desc
            update_kw["local_score"] = new_score
            if job.ai_score is None:
                update_kw["matched_skills"] = matched
                update_kw["missing_skills"] = missing
        storage.update_discovered_job(job.id, **update_kw)

    return VerifyLinksResponse(
        checked=len(results),
        live=counts["live"],
        closed=counts["closed"],
        unknown=counts["unknown"],
    )


async def fetch_and_enrich_job(job_id: str, profile: MasterProfile) -> DiscoveredJob | None:
    """Verify link and fetch full job description on demand for one discovered job."""
    job = storage.get_discovered_job(job_id)
    if not job:
        return None
    cfg = storage.load_discovery_config()
    headers = {
        "User-Agent": _BROWSER_UA,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }
    async with httpx.AsyncClient(timeout=12.0, follow_redirects=True, headers=headers) as client:
        status, fetched_desc = await verify_single_job_link(client, job)

    update_kw: dict[str, object] = {
        "link_status": status,
        "link_checked_at": _utc_now_iso(),
    }
    if fetched_desc and len(fetched_desc) > len(job.description or ""):
        new_score, matched, missing = score_job_locally(
            profile=profile,
            role_title=job.role_title,
            track=job.track,
            description=fetched_desc,
            region_tags=job.region_tags,
            preferred_regions=cfg.preferred_regions,
        )
        update_kw["description"] = fetched_desc
        update_kw["local_score"] = new_score
        if job.ai_score is None:
            update_kw["matched_skills"] = matched
            update_kw["missing_skills"] = missing
    return storage.update_discovered_job(job_id, **update_kw)


def rescore_stored_jobs(profile: MasterProfile) -> int:
    """Recompute local relevance scores for all stored discovered jobs after profile updates."""
    cfg = storage.load_discovery_config()
    jobs = storage.list_discovered_jobs(status="all", limit=500)
    for job in jobs:
        new_score, matched, missing = score_job_locally(
            profile=profile,
            role_title=job.role_title,
            track=job.track,
            description=job.description,
            region_tags=job.region_tags,
            preferred_regions=cfg.preferred_regions,
        )
        storage.update_discovered_job(
            job.id,
            local_score=new_score,
            matched_skills=matched if job.ai_score is None else None,
            missing_skills=missing if job.ai_score is None else None,
        )
    return len(jobs)
