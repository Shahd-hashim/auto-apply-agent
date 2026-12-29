"""Application configuration and workspace paths."""

from pathlib import Path
import os
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "backend"
APP_DIR = BACKEND_DIR / "app"
TEMPLATES_DIR = APP_DIR / "templates"
FRONTEND_DIR = ROOT_DIR / "frontend"

DATA_DIR = ROOT_DIR / "data"
RESUMES_DIR = DATA_DIR / "resumes"
SAMPLE_PROFILE_PATH = DATA_DIR / "master_profile.sample.json"
PROFILE_PATH = DATA_DIR / "master_profile.json"
DISCOVERY_CONFIG_PATH = DATA_DIR / "discovery_config.json"
DB_PATH = DATA_DIR / "applications.db"

load_dotenv(ROOT_DIR / ".env", override=True)


def ensure_data_dirs() -> None:
    """Create data and generated resume directories if missing."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RESUMES_DIR.mkdir(parents=True, exist_ok=True)


def get_gemini_api_key() -> str:
    """Return the configured Gemini API key, ignoring placeholder values."""
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key or key == "your_gemini_api_key_here":
        return ""
    return key


def get_gemini_model() -> str:
    """Return the configured Gemini model name."""
    return os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip() or "gemini-3.5-flash-lite"
