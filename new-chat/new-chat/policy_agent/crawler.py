from __future__ import annotations

import re
from datetime import date

import httpx
from bs4 import BeautifulSoup

from policy_agent.models import AgentConfig, CandidateUrl, CrawledPage


class PolicyCrawler:
    def __init__(self, config: AgentConfig) -> None:
        self.client = httpx.Client(
            timeout=config.timeout_seconds,
            follow_redirects=True,
            headers={"User-Agent": config.user_agent},
        )

    def close(self) -> None:
        self.client.close()

    def fetch_many(self, candidates: list[CandidateUrl], limit: int) -> list[CrawledPage]:
        pages: list[CrawledPage] = []
        for candidate in candidates[:limit]:
            page = self.fetch(candidate)
            if page and len(page.text) >= 100:
                pages.append(page)
        return pages

    def fetch(self, candidate: CandidateUrl) -> CrawledPage | None:
        try:
            resp = self.client.get(str(candidate.url))
            resp.raise_for_status()
        except httpx.HTTPError:
            return None
        content_type = resp.headers.get("content-type", "")
        if "html" not in content_type and not resp.text.lstrip().startswith("<"):
            return None
        title, text, published_at = extract_readable_text(resp.text)
        return CrawledPage(
            url=candidate.url,
            source_name=candidate.source_name,
            title=title or candidate.title or str(candidate.url),
            text=text,
            html=resp.text,
            published_at=published_at,
        )


def extract_readable_text(html: str) -> tuple[str, str, date | None]:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "nav", "footer", "header"]):
        tag.decompose()
    title = ""
    if soup.title and soup.title.string:
        title = soup.title.string.strip()
    h1 = soup.find(["h1", "h2"])
    if h1 and h1.get_text(strip=True):
        title = h1.get_text(" ", strip=True)

    content_nodes = soup.select(
        "article, .article, .content, .main-content, .TRS_Editor, #zoom, #content"
    )
    if content_nodes:
        text = "\n".join(node.get_text("\n", strip=True) for node in content_nodes)
    else:
        text = soup.get_text("\n", strip=True)
    text = normalize_text(text)
    published_at = find_first_date(text[:800])
    return title, text, published_at


def normalize_text(text: str) -> str:
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def find_first_date(text: str) -> date | None:
    match = re.search(r"(20\d{2})[年\-/\.](\d{1,2})[月\-/\.](\d{1,2})", text)
    if not match:
        return None
    year, month, day = map(int, match.groups())
    try:
        return date(year, month, day)
    except ValueError:
        return None
