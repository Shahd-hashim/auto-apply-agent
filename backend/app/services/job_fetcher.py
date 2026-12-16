"""Fetch and clean job description text from a posting URL."""

from __future__ import annotations

from urllib.parse import urlparse
from bs4 import BeautifulSoup
import httpx

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)


async def fetch_job_description(url: str) -> dict[str, str]:
    """Fetch a job posting URL and return cleaned title + description text."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Please provide a valid http:// or https:// job posting URL.")

    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }

    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=15.0, headers=headers) as client:
            response = await client.get(url.strip())
            response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise RuntimeError(
            f"The job site returned HTTP {exc.response.status_code}. "
            "Many portals block automated fetches—please copy and paste the job description text directly."
        ) from exc
    except httpx.RequestError as exc:
        raise RuntimeError(
            f"Could not reach the URL ({exc}). Please paste the job description text directly."
        ) from exc

    soup = BeautifulSoup(response.text, "html.parser")
    page_title = soup.title.get_text(" ", strip=True) if soup.title else ""

    for tag in soup(["script", "style", "noscript", "svg", "nav", "footer", "header"]):
        tag.decompose()

    main_container = (
        soup.find("main")
        or soup.find("article")
        or soup.find(attrs={"role": "main"})
        or soup.body
        or soup
    )

    lines = [
        line.strip()
        for line in main_container.get_text("\n").splitlines()
        if line.strip()
    ]
    cleaned = "\n".join(lines)

    if len(cleaned) < 120:
        raise RuntimeError(
            "Fetched page contained very little readable text (it may require JavaScript or login). "
            "Please copy and paste the job description directly."
        )

    if len(cleaned) > 12000:
        cleaned = cleaned[:12000].rstrip() + "\n...[truncated]"

    return {
        "title": page_title,
        "job_description": cleaned,
    }
