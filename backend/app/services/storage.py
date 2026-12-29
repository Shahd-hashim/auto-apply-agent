"""JSON profile persistence and SQLite application tracker storage."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import uuid

from .. import config
from ..schemas import (
    ApplicationRecord,
    DiscoveredJob,
    DiscoveryConfig,
    GitHubRepoFeed,
    MasterProfile,
    TailorResult,
    WatchlistCompany,
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def is_using_sample_profile() -> bool:
    """Return True when the user has not saved a custom master profile yet."""
    return not config.PROFILE_PATH.exists()


def load_profile() -> MasterProfile:
    """Load the user's master profile, falling back to the bundled sample."""
    config.ensure_data_dirs()
    target = config.PROFILE_PATH if config.PROFILE_PATH.exists() else config.SAMPLE_PROFILE_PATH
    if not target.exists():
        raise FileNotFoundError(f"Profile file not found at {target}")
    raw = json.loads(target.read_text(encoding="utf-8"))
    return MasterProfile.model_validate(raw)


def save_profile(profile: MasterProfile) -> MasterProfile:
    """Persist the user's master profile to JSON."""
    config.ensure_data_dirs()
    config.PROFILE_PATH.write_text(
        json.dumps(profile.model_dump(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return profile


def default_github_repos() -> list[GitHubRepoFeed]:
    """Return verified daily-updated GitHub internship tracker repositories."""
    return [
        GitHubRepoFeed(
            id="jobright_swe",
            name="Jobright — SWE Internships",
            raw_url="https://raw.githubusercontent.com/jobright-ai/2026-Software-Engineer-Internship/master/README.md",
        ),
        GitHubRepoFeed(
            id="jobright_data_ai",
            name="Jobright — Data & AI Internships",
            raw_url="https://raw.githubusercontent.com/jobright-ai/2026-Data-Analysis-Internship/master/README.md",
            default_track="AI / ML / Data Science",
        ),
        GitHubRepoFeed(
            id="egypt_guide",
            name="Egypt Software Internship Guide",
            raw_url="https://raw.githubusercontent.com/dinaashraf20003/Software-Internship-Guide/main/README.md",
            region_hint="Egypt",
        ),
        GitHubRepoFeed(
            id="speedyapply_ai_intl",
            name="SpeedyApply 2027 — AI/ML (International)",
            raw_url="https://raw.githubusercontent.com/speedyapply/2027-AI-College-Jobs/main/INTERN_INTL.md",
            default_track="AI / ML / Data Science",
        ),
        GitHubRepoFeed(
            id="speedyapply_swe_intl",
            name="SpeedyApply 2027 — SWE (International)",
            raw_url="https://raw.githubusercontent.com/speedyapply/2027-SWE-College-Jobs/main/INTERN_INTL.md",
        ),
        GitHubRepoFeed(
            id="speedyapply_ai_us",
            name="SpeedyApply 2027 — AI/ML (US/Remote)",
            raw_url="https://raw.githubusercontent.com/speedyapply/2027-AI-College-Jobs/main/README.md",
            default_track="AI / ML / Data Science",
        ),
        GitHubRepoFeed(
            id="speedyapply_swe_us",
            name="SpeedyApply 2027 — SWE (US/Remote)",
            raw_url="https://raw.githubusercontent.com/speedyapply/2027-SWE-College-Jobs/main/README.md",
        ),
        GitHubRepoFeed(
            id="vanshb03_2027",
            name="Vansh — Summer 2027 Internships",
            raw_url="https://raw.githubusercontent.com/vanshb03/Summer2027-Internships/dev/README.md",
        ),
    ]


def default_discovery_config() -> DiscoveryConfig:
    """Return default Stage 2 discovery settings with verified ATS boards and GitHub feeds."""
    return DiscoveryConfig(
        enable_simplify=True,
        enable_remotive=True,
        enable_arbeitnow=True,
        enable_watchlist=True,
        enable_github_repos=True,
        preferred_regions=["remote", "egypt"],
        include_all_regions=False,
        internship_only=True,
        watchlist=[
            # Egypt / MENA
            WatchlistCompany(provider="greenhouse", slug="careem", name="Careem", region_hint="MENA / Egypt"),
            WatchlistCompany(provider="workable", slug="instabug", name="Instabug", region_hint="Egypt"),
            WatchlistCompany(provider="workable", slug="paymob", name="Paymob", region_hint="Egypt"),
            WatchlistCompany(provider="workable", slug="bosta", name="Bosta", region_hint="Egypt"),
            WatchlistCompany(provider="ashby", slug="thndr", name="Thndr", region_hint="Egypt"),
            WatchlistCompany(provider="workable", slug="nawy-real-estate", name="Nawy", region_hint="Egypt"),
            # Remote Worldwide
            WatchlistCompany(provider="greenhouse", slug="canonical", name="Canonical", region_hint="Remote"),
            WatchlistCompany(provider="greenhouse", slug="gitlab", name="GitLab", region_hint="Remote"),
            WatchlistCompany(provider="workable", slug="huggingface", name="Hugging Face", region_hint="Remote / AI"),
            # AI / ML & Backend SWE
            WatchlistCompany(provider="greenhouse", slug="stripe", name="Stripe"),
            WatchlistCompany(provider="greenhouse", slug="databricks", name="Databricks"),
            WatchlistCompany(provider="greenhouse", slug="anthropic", name="Anthropic"),
            WatchlistCompany(provider="greenhouse", slug="cloudflare", name="Cloudflare"),
            WatchlistCompany(provider="greenhouse", slug="mongodb", name="MongoDB"),
            WatchlistCompany(provider="greenhouse", slug="scaleai", name="Scale AI"),
            WatchlistCompany(provider="ashby", slug="openai", name="OpenAI"),
            WatchlistCompany(provider="ashby", slug="cohere", name="Cohere"),
            WatchlistCompany(provider="ashby", slug="linear", name="Linear"),
            WatchlistCompany(provider="ashby", slug="ramp", name="Ramp"),
            WatchlistCompany(provider="lever", slug="palantir", name="Palantir"),
        ],
        github_repos=default_github_repos(),
    )


def load_discovery_config() -> DiscoveryConfig:
    """Load saved discovery configuration, falling back to defaults."""
    config.ensure_data_dirs()
    if config.DISCOVERY_CONFIG_PATH.exists():
        raw = json.loads(config.DISCOVERY_CONFIG_PATH.read_text(encoding="utf-8"))
        if "github_repos" not in raw:
            raw["github_repos"] = [r.model_dump() for r in default_github_repos()]
            raw.setdefault("enable_github_repos", True)
        return DiscoveryConfig.model_validate(raw)
    return default_discovery_config()


def save_discovery_config(cfg: DiscoveryConfig) -> DiscoveryConfig:
    """Persist discovery configuration and watchlist to JSON."""
    config.ensure_data_dirs()
    config.DISCOVERY_CONFIG_PATH.write_text(
        json.dumps(cfg.model_dump(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return cfg


def _connect() -> sqlite3.Connection:
    config.ensure_data_dirs()
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create the applications SQLite table if it does not already exist."""
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS applications (
                id TEXT PRIMARY KEY,
                company TEXT NOT NULL,
                role_title TEXT NOT NULL,
                job_url TEXT NOT NULL DEFAULT '',
                job_description TEXT NOT NULL,
                track TEXT NOT NULL DEFAULT 'auto',
                status TEXT NOT NULL DEFAULT 'draft',
                match_score INTEGER NOT NULL,
                result_json TEXT NOT NULL,
                pdf_filename TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS discovered_jobs (
                id TEXT PRIMARY KEY,
                source TEXT NOT NULL,
                company TEXT NOT NULL,
                role_title TEXT NOT NULL,
                location TEXT NOT NULL DEFAULT '',
                is_remote INTEGER NOT NULL DEFAULT 0,
                region_tags_json TEXT NOT NULL DEFAULT '[]',
                track TEXT NOT NULL DEFAULT 'Software Engineering',
                job_url TEXT NOT NULL DEFAULT '',
                description TEXT NOT NULL DEFAULT '',
                posted_at TEXT NOT NULL DEFAULT '',
                sponsorship TEXT NOT NULL DEFAULT '',
                local_score INTEGER NOT NULL DEFAULT 0,
                ai_score INTEGER,
                ai_verdict TEXT NOT NULL DEFAULT '',
                matched_skills_json TEXT NOT NULL DEFAULT '[]',
                missing_skills_json TEXT NOT NULL DEFAULT '[]',
                feed_status TEXT NOT NULL DEFAULT 'new',
                application_id TEXT NOT NULL DEFAULT '',
                link_status TEXT NOT NULL DEFAULT 'unchecked',
                link_checked_at TEXT NOT NULL DEFAULT '',
                discovered_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        # Safe migration for pre-existing Stage 2 SQLite databases
        cols = {
            row["name"]
            for row in conn.execute("PRAGMA table_info(discovered_jobs)").fetchall()
        }
        if "link_status" not in cols:
            conn.execute(
                "ALTER TABLE discovered_jobs ADD COLUMN link_status TEXT NOT NULL DEFAULT 'unchecked'"
            )
        if "link_checked_at" not in cols:
            conn.execute(
                "ALTER TABLE discovered_jobs ADD COLUMN link_checked_at TEXT NOT NULL DEFAULT ''"
            )
        conn.commit()


def _row_to_record(row: sqlite3.Row) -> ApplicationRecord:
    result = TailorResult.model_validate_json(row["result_json"])
    pdf_filename = row["pdf_filename"] or ""
    pdf_available = bool(pdf_filename and (config.RESUMES_DIR / pdf_filename).is_file())
    return ApplicationRecord(
        id=row["id"],
        company=row["company"],
        role_title=row["role_title"],
        job_url=row["job_url"],
        track=row["track"],
        status=row["status"],
        match_score=row["match_score"],
        matched_skills=result.matched_skills,
        missing_skills=result.missing_skills,
        tailoring_notes=result.tailoring_notes,
        summary_reasoning=result.summary_reasoning,
        cover_note=result.cover_note,
        screening_answers=result.screening_answers,
        tailored_resume=result.tailored_resume,
        role_track_detected=result.role_track_detected,
        pdf_filename=pdf_filename,
        pdf_available=pdf_available,
        notes=row["notes"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def create_application(
    *,
    app_id: str | None = None,
    company: str,
    role_title: str,
    job_url: str,
    job_description: str,
    track: str,
    result: TailorResult,
    pdf_filename: str,
    notes: str = "",
) -> ApplicationRecord:
    """Insert a new tailored application record and return it."""
    record_id = app_id or uuid.uuid4().hex[:12]
    now = _utc_now_iso()
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO applications (
                id, company, role_title, job_url, job_description, track,
                status, match_score, result_json, pdf_filename, notes,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'draft', ?, ?, ?, ?, ?, ?)
            """,
            (
                record_id,
                company.strip(),
                role_title.strip(),
                job_url.strip(),
                job_description.strip(),
                track,
                int(result.match_score),
                result.model_dump_json(),
                pdf_filename,
                notes,
                now,
                now,
            ),
        )
        conn.commit()
    created = get_application(record_id)
    assert created is not None
    return created


def list_applications(
    status: str | None = None,
    search: str | None = None,
) -> list[ApplicationRecord]:
    """List tracked applications filtered by optional status and search query."""
    clauses: list[str] = []
    params: list[str] = []

    if status and status != "all":
        clauses.append("status = ?")
        params.append(status)

    if search and search.strip():
        like = f"%{search.strip()}%"
        clauses.append("(company LIKE ? OR role_title LIKE ? OR notes LIKE ?)")
        params.extend([like, like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"SELECT * FROM applications {where_sql} ORDER BY created_at DESC"

    with _connect() as conn:
        rows = conn.execute(query, params).fetchall()
    return [_row_to_record(row) for row in rows]


def get_application(app_id: str) -> ApplicationRecord | None:
    """Fetch a single application record by ID."""
    with _connect() as conn:
        row = conn.execute("SELECT * FROM applications WHERE id = ?", (app_id,)).fetchone()
    return _row_to_record(row) if row else None


def update_application(
    app_id: str,
    *,
    status: str | None = None,
    notes: str | None = None,
    pdf_filename: str | None = None,
) -> ApplicationRecord | None:
    """Update mutable fields on an existing application."""
    existing = get_application(app_id)
    if not existing:
        return None

    updates: list[str] = ["updated_at = ?"]
    params: list[str] = [_utc_now_iso()]

    if status is not None:
        updates.append("status = ?")
        params.append(status)
    if notes is not None:
        updates.append("notes = ?")
        params.append(notes)
    if pdf_filename is not None:
        updates.append("pdf_filename = ?")
        params.append(pdf_filename)

    params.append(app_id)
    with _connect() as conn:
        conn.execute(
            f"UPDATE applications SET {', '.join(updates)} WHERE id = ?",
            params,
        )
        conn.commit()
    return get_application(app_id)


def delete_application(app_id: str) -> bool:
    """Delete an application record and remove its generated PDF if present."""
    existing = get_application(app_id)
    if not existing:
        return False

    if existing.pdf_filename:
        pdf_path: Path = config.RESUMES_DIR / existing.pdf_filename
        if pdf_path.is_file():
            pdf_path.unlink(missing_ok=True)

    with _connect() as conn:
        conn.execute("DELETE FROM applications WHERE id = ?", (app_id,))
        conn.commit()
    return True


# --- Stage 2: Discovered Jobs CRUD ---


def _row_to_discovered_job(row: sqlite3.Row) -> DiscoveredJob:
    return DiscoveredJob(
        id=row["id"],
        source=row["source"],
        company=row["company"],
        role_title=row["role_title"],
        location=row["location"],
        is_remote=bool(row["is_remote"]),
        region_tags=json.loads(row["region_tags_json"] or "[]"),
        track=row["track"],
        job_url=row["job_url"],
        description=row["description"],
        posted_at=row["posted_at"],
        sponsorship=row["sponsorship"],
        local_score=int(row["local_score"]),
        ai_score=int(row["ai_score"]) if row["ai_score"] is not None else None,
        ai_verdict=row["ai_verdict"] or "",
        matched_skills=json.loads(row["matched_skills_json"] or "[]"),
        missing_skills=json.loads(row["missing_skills_json"] or "[]"),
        feed_status=row["feed_status"],
        application_id=row["application_id"] or "",
        link_status=row["link_status"] if "link_status" in row.keys() and row["link_status"] else "unchecked",
        link_checked_at=row["link_checked_at"] if "link_checked_at" in row.keys() and row["link_checked_at"] else "",
        discovered_at=row["discovered_at"],
    )


def upsert_discovered_jobs(jobs: list[DiscoveredJob]) -> tuple[int, int]:
    """Insert new discovered jobs or refresh metadata while preserving user state."""
    if not jobs:
        return 0, 0
    now = _utc_now_iso()
    new_count = 0
    updated_count = 0

    with _connect() as conn:
        for job in jobs:
            existing = conn.execute(
                "SELECT id, description, ai_score FROM discovered_jobs WHERE id = ?",
                (job.id,),
            ).fetchone()
            if existing is None:
                conn.execute(
                    """
                    INSERT INTO discovered_jobs (
                        id, source, company, role_title, location, is_remote,
                        region_tags_json, track, job_url, description, posted_at,
                        sponsorship, local_score, ai_score, ai_verdict,
                        matched_skills_json, missing_skills_json, feed_status,
                        application_id, link_status, link_checked_at,
                        discovered_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        job.id,
                        job.source,
                        job.company,
                        job.role_title,
                        job.location,
                        1 if job.is_remote else 0,
                        json.dumps(job.region_tags, ensure_ascii=False),
                        job.track,
                        job.job_url,
                        job.description,
                        job.posted_at,
                        job.sponsorship,
                        int(job.local_score),
                        job.ai_score,
                        job.ai_verdict,
                        json.dumps(job.matched_skills, ensure_ascii=False),
                        json.dumps(job.missing_skills, ensure_ascii=False),
                        job.feed_status,
                        job.application_id,
                        job.link_status,
                        job.link_checked_at,
                        job.discovered_at or now,
                        now,
                    ),
                )
                new_count += 1
            else:
                kept_desc = (
                    job.description
                    if len(job.description) >= len(existing["description"] or "")
                    else existing["description"]
                )
                conn.execute(
                    """
                    UPDATE discovered_jobs
                    SET source = ?, company = ?, role_title = ?, location = ?,
                        is_remote = ?, region_tags_json = ?, track = ?, job_url = ?,
                        description = ?, posted_at = ?, sponsorship = ?,
                        local_score = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        job.source,
                        job.company,
                        job.role_title,
                        job.location,
                        1 if job.is_remote else 0,
                        json.dumps(job.region_tags, ensure_ascii=False),
                        job.track,
                        job.job_url,
                        kept_desc,
                        job.posted_at,
                        job.sponsorship,
                        int(job.local_score),
                        now,
                        job.id,
                    ),
                )
                # Only overwrite skills with local skills when AI deep score hasn't run yet
                if existing["ai_score"] is None:
                    conn.execute(
                        """
                        UPDATE discovered_jobs
                        SET matched_skills_json = ?, missing_skills_json = ?
                        WHERE id = ?
                        """,
                        (
                            json.dumps(job.matched_skills, ensure_ascii=False),
                            json.dumps(job.missing_skills, ensure_ascii=False),
                            job.id,
                        ),
                    )
                updated_count += 1
        conn.commit()
    return new_count, updated_count


def list_discovered_jobs(
    *,
    region: str | None = None,
    track: str | None = None,
    source: str | None = None,
    status: str | None = "active",
    min_score: int | None = None,
    search: str | None = None,
    include_closed: bool = False,
    limit: int = 150,
) -> list[DiscoveredJob]:
    """Query discovered jobs sorted by AI/local relevance score then recency."""
    clauses: list[str] = []
    params: list[object] = []

    if status == "active":
        clauses.append("feed_status IN ('new', 'saved')")
    elif status and status != "all":
        clauses.append("feed_status = ?")
        params.append(status)

    if not include_closed and status != "dismissed":
        clauses.append("link_status != 'closed'")

    if region and region != "all":
        clauses.append("LOWER(region_tags_json) LIKE ?")
        params.append(f'%"{region.lower()}"%')

    if track and track != "all":
        clauses.append("track = ?")
        params.append(track)

    if source and source != "all":
        clauses.append("LOWER(source) LIKE ?")
        params.append(f"%{source.lower()}%")

    if min_score is not None:
        clauses.append("COALESCE(ai_score, local_score) >= ?")
        params.append(int(min_score))

    if search and search.strip():
        like = f"%{search.strip()}%"
        clauses.append("(company LIKE ? OR role_title LIKE ? OR location LIKE ? OR description LIKE ?)")
        params.extend([like, like, like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = (
        f"SELECT * FROM discovered_jobs {where_sql} "
        "ORDER BY COALESCE(ai_score, local_score) DESC, posted_at DESC, discovered_at DESC "
        "LIMIT ?"
    )
    params.append(max(1, min(limit, 500)))

    with _connect() as conn:
        rows = conn.execute(query, params).fetchall()
    return [_row_to_discovered_job(row) for row in rows]


def get_discovered_job(job_id: str) -> DiscoveredJob | None:
    """Fetch one discovered job record by ID."""
    with _connect() as conn:
        row = conn.execute("SELECT * FROM discovered_jobs WHERE id = ?", (job_id,)).fetchone()
    return _row_to_discovered_job(row) if row else None


def update_discovered_job(
    job_id: str,
    *,
    feed_status: str | None = None,
    local_score: int | None = None,
    ai_score: int | None = None,
    ai_verdict: str | None = None,
    matched_skills: list[str] | None = None,
    missing_skills: list[str] | None = None,
    description: str | None = None,
    application_id: str | None = None,
    link_status: str | None = None,
    link_checked_at: str | None = None,
) -> DiscoveredJob | None:
    """Update mutable fields on a discovered job."""
    existing = get_discovered_job(job_id)
    if not existing:
        return None

    updates: list[str] = ["updated_at = ?"]
    params: list[object] = [_utc_now_iso()]

    if feed_status is not None:
        updates.append("feed_status = ?")
        params.append(feed_status)
    if local_score is not None:
        updates.append("local_score = ?")
        params.append(int(local_score))
    if ai_score is not None:
        updates.append("ai_score = ?")
        params.append(int(ai_score))
    if ai_verdict is not None:
        updates.append("ai_verdict = ?")
        params.append(ai_verdict)
    if matched_skills is not None:
        updates.append("matched_skills_json = ?")
        params.append(json.dumps(matched_skills, ensure_ascii=False))
    if missing_skills is not None:
        updates.append("missing_skills_json = ?")
        params.append(json.dumps(missing_skills, ensure_ascii=False))
    if description is not None:
        updates.append("description = ?")
        params.append(description)
    if application_id is not None:
        updates.append("application_id = ?")
        params.append(application_id)
    if link_status is not None:
        updates.append("link_status = ?")
        params.append(link_status)
    if link_checked_at is not None:
        updates.append("link_checked_at = ?")
        params.append(link_checked_at)

    params.append(job_id)
    with _connect() as conn:
        conn.execute(
            f"UPDATE discovered_jobs SET {', '.join(updates)} WHERE id = ?",
            params,
        )
        conn.commit()
    return get_discovered_job(job_id)


def find_discovered_job_by_url_or_title(
    job_url: str,
    company: str,
    role_title: str,
) -> DiscoveredJob | None:
    """Find a matching discovered job so tailoring updates its score consistently."""
    clean_url = (job_url or "").strip()
    clean_c = (company or "").strip().lower()
    clean_r = (role_title or "").strip().lower()
    with _connect() as conn:
        if clean_url:
            row = conn.execute(
                "SELECT * FROM discovered_jobs WHERE job_url = ? LIMIT 1",
                (clean_url,),
            ).fetchone()
            if row:
                return _row_to_discovered_job(row)
        if clean_c and clean_r:
            row = conn.execute(
                "SELECT * FROM discovered_jobs WHERE LOWER(company) = ? AND LOWER(role_title) = ? LIMIT 1",
                (clean_c, clean_r),
            ).fetchone()
            if row:
                return _row_to_discovered_job(row)
    return None


def prune_stale_source_jobs(source: str, valid_ids: set[str]) -> int:
    """Remove un-saved 'new' rows from a source that are no longer returned (e.g. archived)."""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT id FROM discovered_jobs WHERE source = ? AND feed_status = 'new'",
            (source,),
        ).fetchall()
        stale_ids = [row["id"] for row in rows if row["id"] not in valid_ids]
        if not stale_ids:
            return 0
        placeholders = ",".join("?" for _ in stale_ids)
        conn.execute(
            f"DELETE FROM discovered_jobs WHERE id IN ({placeholders})",
            stale_ids,
        )
        conn.commit()
        return len(stale_ids)


def get_discovery_counts() -> dict[str, int]:
    """Return summary counts for the Job Feed badge and filter pills."""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT feed_status, region_tags_json, link_status FROM discovered_jobs"
        ).fetchall()

    counts = {
        "total": len(rows),
        "active": 0,
        "saved": 0,
        "tailored": 0,
        "dismissed": 0,
        "closed": 0,
        "egypt": 0,
        "remote": 0,
    }
    for row in rows:
        st = row["feed_status"]
        link_st = row["link_status"] or "unchecked"
        if link_st == "closed":
            counts["closed"] += 1
            if st != "dismissed":
                continue
        if st in ("new", "saved"):
            counts["active"] += 1
        if st in counts:
            counts[st] += 1
        if st != "dismissed":
            tags = json.loads(row["region_tags_json"] or "[]")
            if "egypt" in tags:
                counts["egypt"] += 1
            if "remote" in tags:
                counts["remote"] += 1
    return counts
