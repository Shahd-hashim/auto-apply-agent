"""Application tracker CRUD, HTML preview, and PDF download endpoints."""

from __future__ import annotations

import re
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, HTMLResponse

from .. import config
from ..schemas import ApplicationRecord, ApplicationUpdate
from ..services import pdf_renderer, storage

router = APIRouter(prefix="/api/applications", tags=["applications"])


def _safe_download_name(company: str, role_title: str) -> str:
    clean_c = re.sub(r"[^a-zA-Z0-9]+", "_", company).strip("_") or "Company"
    clean_r = re.sub(r"[^a-zA-Z0-9]+", "_", role_title).strip("_") or "Intern"
    return f"Resume_{clean_c}_{clean_r}.pdf"


@router.get("", response_model=list[ApplicationRecord])
def list_applications(
    status: str | None = Query(default=None),
    q: str | None = Query(default=None),
) -> list[ApplicationRecord]:
    """List saved internship applications newest first."""
    return storage.list_applications(status=status, search=q)


@router.get("/{app_id}", response_model=ApplicationRecord)
def get_application(app_id: str) -> ApplicationRecord:
    """Retrieve one application by ID."""
    record = storage.get_application(app_id)
    if not record:
        raise HTTPException(status_code=404, detail="Application not found.")
    return record


@router.patch("/{app_id}", response_model=ApplicationRecord)
def update_application(app_id: str, payload: ApplicationUpdate) -> ApplicationRecord:
    """Update status or notes on a tracked application."""
    updated = storage.update_application(
        app_id,
        status=payload.status,
        notes=payload.notes,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Application not found.")
    return updated


@router.delete("/{app_id}")
def delete_application(app_id: str) -> dict[str, bool]:
    """Delete an application and its tailored PDF."""
    deleted = storage.delete_application(app_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Application not found.")
    return {"deleted": True}


@router.get("/{app_id}/preview", response_class=HTMLResponse)
def preview_resume(app_id: str) -> HTMLResponse:
    """Render the tailored ATS HTML resume for inline iframe preview."""
    record = storage.get_application(app_id)
    if not record:
        raise HTTPException(status_code=404, detail="Application not found.")
    html = pdf_renderer.render_resume_html(record.tailored_resume)
    return HTMLResponse(content=html)


@router.get("/{app_id}/pdf")
def download_pdf(app_id: str) -> FileResponse:
    """Download the tailored PDF resume, compiling on demand if missing."""
    record = storage.get_application(app_id)
    if not record:
        raise HTTPException(status_code=404, detail="Application not found.")

    filename = record.pdf_filename or f"{record.id}_resume.pdf"
    pdf_path = config.RESUMES_DIR / filename

    if not pdf_path.is_file():
        try:
            pdf_renderer.render_resume_pdf(record.tailored_resume, pdf_path)
            storage.update_application(app_id, pdf_filename=filename)
        except Exception as exc:
            raise HTTPException(
                status_code=500,
                detail=f"Could not generate PDF: {exc}",
            ) from exc

    return FileResponse(
        path=pdf_path,
        media_type="application/pdf",
        filename=_safe_download_name(record.company, record.role_title),
    )
