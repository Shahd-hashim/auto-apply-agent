"""JSON profile persistence and SQLite application tracker storage."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import uuid

from .. import config
from ..schemas import ApplicationRecord, MasterProfile, TailorResult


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
