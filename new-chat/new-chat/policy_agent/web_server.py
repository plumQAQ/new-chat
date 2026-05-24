from __future__ import annotations

import json
import os
import sys
import webbrowser
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import httpx
from bs4 import BeautifulSoup

from policy_agent.config import load_config
from policy_agent.crawler import PolicyCrawler
from policy_agent.discovery import PolicyDiscoverer
from policy_agent.extractor import PolicyExtractor
from policy_agent.llm import LLMConfig, LLMEnhancer
from policy_agent.models import CandidateUrl
from policy_agent.report import write_json, write_markdown


ROOT = Path(__file__).resolve().parents[1]
WEB_ROOT = ROOT / "web"
OUT_DIR = ROOT / "out"
CONFIG_PATH = ROOT / "examples" / "config.yaml"


class WebsiteHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(WEB_ROOT), **kwargs)

    def do_GET(self) -> None:
        if self.path == "/":
            self.path = "/index.html"
        if self.path == "/api/health":
            self.write_json({"ok": True})
            return
        super().do_GET()

    def do_POST(self) -> None:
        if self.path != "/api/run":
            self.send_error(HTTPStatus.NOT_FOUND, "not found")
            return

        try:
            payload = self.read_json_body()
            result = run_agent_from_payload(payload)
            self.write_json({"ok": True, **result})
        except Exception as exc:
            self.write_json(
                {"ok": False, "error": f"{type(exc).__name__}: {exc}"},
                status=HTTPStatus.INTERNAL_SERVER_ERROR,
            )

    def read_json_body(self) -> dict[str, Any]:
        content_length = int(self.headers.get("Content-Length", "0"))
        if content_length <= 0:
            return {}
        raw = self.rfile.read(content_length).decode("utf-8")
        return json.loads(raw) if raw.strip() else {}

    def write_json(self, payload: dict[str, Any], status: HTTPStatus = HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def run_agent_from_payload(payload: dict[str, Any]) -> dict[str, Any]:
    cfg = load_config(CONFIG_PATH)
    keywords = [
        item.strip()
        for item in str(payload.get("keywords", "")).replace("，", ",").split(",")
        if item.strip()
    ]
    if keywords:
        cfg.query_keywords = keywords
    max_pages = payload.get("maxPages")
    if isinstance(max_pages, int) and 1 <= max_pages <= 200:
        cfg.max_pages = max_pages
    bing_key = str(payload.get("bingKey", "")).strip()
    if bing_key:
        os.environ["BING_SEARCH_KEY"] = bing_key

    discoverer = PolicyDiscoverer(cfg)
    crawler = PolicyCrawler(cfg)
    try:
        candidates = discoverer.discover()
        candidates.extend(manual_candidates(payload, cfg.query_keywords, cfg.timeout_seconds))
        candidates = PolicyDiscoverer._dedupe(candidates)
        pages = crawler.fetch_many(candidates, cfg.max_pages)
    finally:
        discoverer.close()
        crawler.close()

    extractor = PolicyExtractor(cfg.sources)
    briefs = extractor.extract_many(pages)
    llm_endpoint = str(payload.get("llmEndpoint", "")).strip()
    llm_key = str(payload.get("llmKey", "")).strip()
    llm_model = str(payload.get("llmModel", "")).strip()
    llm_provider = str(payload.get("llmProvider", "openai")).strip() or "openai"
    if llm_key and llm_model and (llm_provider in {"gemini", "deepseek"} or llm_endpoint):
        briefs = LLMEnhancer(
            LLMConfig(
                endpoint=llm_endpoint,
                api_key=llm_key,
                model=llm_model,
                provider=llm_provider,
            ),
            timeout_seconds=cfg.timeout_seconds * 2,
        ).enhance_many(briefs)
    OUT_DIR.mkdir(exist_ok=True)
    write_json(briefs, OUT_DIR / "policy_briefing.json")
    write_markdown(briefs, OUT_DIR / "policy_briefing.md")
    markdown = (OUT_DIR / "policy_briefing.md").read_text(encoding="utf-8")
    return {
        "items": [brief.model_dump(mode="json") for brief in briefs],
        "markdown": markdown,
        "json": [brief.model_dump(mode="json") for brief in briefs],
        "diagnostics": {
            "candidates": len(candidates),
            "crawled_pages": len(pages),
            "briefs": len(briefs),
            "llm_requested": bool(llm_key and llm_model),
            "llm_provider": llm_provider if llm_key and llm_model else "",
        },
    }


def manual_candidates(
    payload: dict[str, Any], keywords: list[str], timeout_seconds: float
) -> list[CandidateUrl]:
    raw = str(payload.get("manualUrls", "")).strip()
    if not raw:
        return []
    candidates: list[CandidateUrl] = []
    for line in raw.replace(",", "\n").splitlines():
        url = line.strip()
        if not url:
            continue
        if not url.startswith(("http://", "https://")):
            continue
        try:
            candidates.append(
                CandidateUrl(
                    url=url,
                    source_name="手动输入网址",
                    title=url,
                    score=10,
                )
            )
            candidates.extend(discover_links_from_manual_page(url, keywords, timeout_seconds))
        except ValueError:
            continue
    return candidates


def discover_links_from_manual_page(
    url: str, keywords: list[str], timeout_seconds: float
) -> list[CandidateUrl]:
    try:
        response = httpx.get(
            url,
            timeout=timeout_seconds,
            follow_redirects=True,
            headers={"User-Agent": "PolicyBriefingAgent/0.1"},
        )
        response.raise_for_status()
    except httpx.HTTPError:
        return []
    if "html" not in response.headers.get("content-type", "") and not response.text.lstrip().startswith("<"):
        return []
    soup = BeautifulSoup(response.text, "html.parser")
    candidates: list[CandidateUrl] = []
    signals = keywords + ["申报", "补贴", "奖补", "专项资金", "扶持", "通知", "公告"]
    for anchor in soup.find_all("a", href=True):
        title = anchor.get_text(" ", strip=True)
        href = str(anchor["href"]).strip()
        haystack = f"{title} {href}"
        if not any(signal in haystack for signal in signals):
            continue
        full_url = urljoin(url, href)
        if not full_url.startswith(("http://", "https://")):
            continue
        try:
            candidates.append(
                CandidateUrl(
                    url=full_url,
                    source_name="手动栏目页",
                    title=title or full_url,
                    score=9,
                )
            )
        except ValueError:
            continue
    return candidates[:50]


def main() -> None:
    port = int(os.getenv("POLICY_AGENT_PORT", "8765"))
    server = ThreadingHTTPServer(("127.0.0.1", port), WebsiteHandler)
    url = f"http://127.0.0.1:{port}/"
    print(f"Policy Agent website is running: {url}")
    print("Press Ctrl+C to stop.")
    try:
        webbrowser.open(url)
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"Failed to start website: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise
