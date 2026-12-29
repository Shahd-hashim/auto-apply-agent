"""FastAPI application entrypoint for InternApply AI."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import config
from .routers import applications, discovery, profile, tailor
from .services import pdf_renderer, storage


@asynccontextmanager
async def lifespan(_: FastAPI):
    config.ensure_data_dirs()
    storage.init_db()
    yield


app = FastAPI(
    title="InternApply AI",
    description="AI/ML & Backend SWE Internship Discovery, Resume Tailor, and Tracker",
    version="0.2.0",
    lifespan=lifespan,
)

app.include_router(profile.router)
app.include_router(discovery.router)
app.include_router(tailor.router)
app.include_router(applications.router)


@app.get("/api/health")
def health() -> dict[str, object]:
    """Return service health and environment readiness."""
    return {
        "status": "ok",
        "gemini_configured": bool(config.get_gemini_api_key()),
        "gemini_model": config.get_gemini_model(),
        "pdf_browser_found": bool(pdf_renderer.find_chromium_binary()),
    }


if config.FRONTEND_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(config.FRONTEND_DIR)), name="static")


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    """Serve the single-page web dashboard."""
    return FileResponse(config.FRONTEND_DIR / "index.html")
