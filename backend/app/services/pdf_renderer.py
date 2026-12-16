"""Render tailored resumes to ATS-friendly HTML and compile to PDF via headless browser."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from jinja2 import Environment, FileSystemLoader, select_autoescape

from .. import config
from ..schemas import TailoredResume

_jinja_env = Environment(
    loader=FileSystemLoader(str(config.TEMPLATES_DIR)),
    autoescape=select_autoescape(["html", "xml"]),
)


def render_resume_html(resume: TailoredResume) -> str:
    """Render a TailoredResume into clean ATS-safe HTML."""
    template = _jinja_env.get_template("resume_ats.html")
    return template.render(resume=resume)


def find_chromium_binary() -> str | None:
    """Locate Chrome, Edge, or Chromium binary for headless PDF printing."""
    env_path = os.getenv("CHROME_PATH", "").strip()
    if env_path and Path(env_path).is_file():
        return env_path

    candidates = [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    ]
    for path_str in candidates:
        if Path(path_str).is_file():
            return path_str

    for cmd in ("msedge", "chrome", "google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(cmd)
        if found:
            return found

    return None


def _run_headless_print(
    browser_bin: str,
    html_uri: str,
    output_path: Path,
    user_data_dir: str,
    headless_flag: str,
) -> subprocess.CompletedProcess[str]:
    cmd = [
        browser_bin,
        headless_flag,
        "--disable-gpu",
        "--no-first-run",
        "--no-default-browser-check",
        "--no-pdf-header-footer",
        f"--user-data-dir={user_data_dir}",
        f"--print-to-pdf={str(output_path)}",
        html_uri,
    ]
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        timeout=35,
        check=False,
    )


def render_resume_pdf(resume: TailoredResume, output_path: Path) -> Path:
    """Compile a TailoredResume HTML document into a PDF file."""
    browser_bin = find_chromium_binary()
    if not browser_bin:
        raise RuntimeError(
            "No Chrome, Edge, or Chromium binary found to compile PDF. "
            "Set CHROME_PATH in .env or install Microsoft Edge / Google Chrome."
        )

    output_path = output_path.resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    html_content = render_resume_html(resume)

    with tempfile.TemporaryDirectory(prefix="internapply_pdf_") as tmp_dir:
        tmp_path = Path(tmp_dir)
        html_file = tmp_path / "resume.html"
        html_file.write_text(html_content, encoding="utf-8")
        user_data_dir = tmp_path / "profile"
        user_data_dir.mkdir(parents=True, exist_ok=True)

        html_uri = html_file.as_uri()
        for flag in ("--headless=new", "--headless"):
            if output_path.exists():
                output_path.unlink(missing_ok=True)
            proc = _run_headless_print(
                browser_bin,
                html_uri,
                output_path,
                str(user_data_dir),
                flag,
            )
            if output_path.is_file() and output_path.stat().st_size > 100:
                with output_path.open("rb") as fh:
                    if fh.read(4) == b"%PDF":
                        return output_path

        raise RuntimeError(
            f"Headless browser PDF compilation failed (exit {proc.returncode}). "
            f"stderr: {proc.stderr.strip()[:400]}"
        )
