from __future__ import annotations

import re
import os
from dataclasses import dataclass
from html import unescape
from urllib.parse import quote_plus, urljoin
from xml.etree import ElementTree

import feedparser
import httpx
from bs4 import BeautifulSoup

from policy_agent.models import AgentConfig, CandidateUrl, SourceConfig


@dataclass(frozen=True)
class DiscoveryStats:
    source: str
    rss_count: int = 0
    sitemap_count: int = 0
    search_count: int = 0


class PolicyDiscoverer:
    def __init__(self, config: AgentConfig) -> None:
        self.config = config
        self.client = httpx.Client(
            timeout=config.timeout_seconds,
            follow_redirects=True,
            headers={"User-Agent": config.user_agent},
        )

    def close(self) -> None:
        self.client.close()

    def discover(self) -> list[CandidateUrl]:
        candidates: list[CandidateUrl] = []
        candidates.extend(self._from_bing())
        for source in self.config.sources:
            source_candidates = []
            source_candidates.extend(self._from_rss(source))
            source_candidates.extend(self._from_sitemaps(source))
            source_candidates.extend(self._from_search_pages(source))
            ranked = self._rank_and_filter(source, source_candidates)
            candidates.extend(ranked[: self.config.max_candidates_per_source])
        return self._dedupe(candidates)

    def _from_bing(self) -> list[CandidateUrl]:
        if not self.config.bing_search_key_env:
            return []
        key = os.getenv(self.config.bing_search_key_env)
        if not key:
            return []
        candidates: list[CandidateUrl] = []
        domains = self.config.global_search_domains or [
            "gov.cn",
            "miit.gov.cn",
            "ndrc.gov.cn",
            "mof.gov.cn",
            "most.gov.cn",
        ]
        for keyword in self.config.query_keywords:
            query = f'{keyword} (申报 OR 补贴 OR 奖补 OR 专项资金) ({ " OR ".join(f"site:{d}" for d in domains) })'
            try:
                resp = self.client.get(
                    self.config.bing_search_endpoint,
                    params={
                        "q": query,
                        "mkt": "zh-CN",
                        "freshness": "Month",
                        "count": min(20, self.config.max_candidates_per_source),
                    },
                    headers={"Ocp-Apim-Subscription-Key": key},
                )
                resp.raise_for_status()
            except httpx.HTTPError:
                continue
            for item in resp.json().get("webPages", {}).get("value", []):
                url = item.get("url")
                if not url:
                    continue
                candidates.append(
                    CandidateUrl(
                        url=url,
                        source_name="Bing全网搜索",
                        title=item.get("name", ""),
                        score=3.0,
                    )
                )
        return candidates

    def _from_rss(self, source: SourceConfig) -> list[CandidateUrl]:
        candidates: list[CandidateUrl] = []
        for rss_url in source.rss_urls:
            try:
                resp = self.client.get(str(rss_url))
                resp.raise_for_status()
            except httpx.HTTPError:
                continue
            feed = feedparser.parse(resp.text)
            for entry in feed.entries:
                link = getattr(entry, "link", "")
                if not link:
                    continue
                candidates.append(
                    CandidateUrl(
                        url=urljoin(str(source.base_url), link),
                        source_name=source.name,
                        title=unescape(getattr(entry, "title", "")),
                    )
                )
        return candidates

    def _from_sitemaps(self, source: SourceConfig) -> list[CandidateUrl]:
        candidates: list[CandidateUrl] = []
        for sitemap_url in source.sitemap_urls:
            try:
                resp = self.client.get(str(sitemap_url))
                resp.raise_for_status()
            except httpx.HTTPError:
                continue
            for url in extract_sitemap_locations(resp.text):
                candidates.append(CandidateUrl(url=url, source_name=source.name))
        return candidates

    def _from_search_pages(self, source: SourceConfig) -> list[CandidateUrl]:
        candidates: list[CandidateUrl] = []
        keywords = source.include_keywords or self.config.query_keywords
        for template in source.search_urls:
            for keyword in keywords:
                search_url = template.format(keyword=quote_plus(keyword))
                try:
                    resp = self.client.get(search_url)
                    resp.raise_for_status()
                except httpx.HTTPError:
                    continue
                soup = BeautifulSoup(resp.text, "html.parser")
                for anchor in soup.find_all("a", href=True):
                    href = str(anchor["href"]).strip()
                    if href.startswith("javascript:") or href.startswith("#"):
                        continue
                    title = anchor.get_text(" ", strip=True)
                    full_url = urljoin(str(source.base_url), href)
                    candidates.append(
                        CandidateUrl(url=full_url, source_name=source.name, title=title)
                    )
        return candidates

    def _rank_and_filter(
        self, source: SourceConfig, candidates: list[CandidateUrl]
    ) -> list[CandidateUrl]:
        include_terms = source.include_keywords or self.config.query_keywords
        exclude_terms = source.exclude_keywords
        ranked: list[CandidateUrl] = []
        for item in self._dedupe(candidates):
            haystack = f"{item.title} {item.url}".lower()
            if exclude_terms and any(term.lower() in haystack for term in exclude_terms):
                continue
            score = sum(2.0 for term in include_terms if term.lower() in haystack)
            score += sum(
                0.5
                for term in ["通知", "公告", "申报", "资金", "补贴", "奖补", "扶持"]
                if term in haystack
            )
            score += sum(
                0.8
                for term in [
                    "policy",
                    "zhengce",
                    "gonggao",
                    "notice",
                    "tzgg",
                    "zcwj",
                    "zcfg",
                    "2026",
                    "2025",
                ]
                if term in haystack
            )
            if score <= 0:
                continue
            ranked.append(item.model_copy(update={"score": score}))
        ranked.sort(key=lambda item: item.score, reverse=True)
        return ranked

    @staticmethod
    def _dedupe(candidates: list[CandidateUrl]) -> list[CandidateUrl]:
        seen: set[str] = set()
        unique: list[CandidateUrl] = []
        for item in candidates:
            normalized = re.sub(r"[?#].*$", "", str(item.url)).rstrip("/")
            if normalized in seen:
                continue
            seen.add(normalized)
            unique.append(item)
        return unique


def extract_sitemap_locations(xml_text: str) -> list[str]:
    try:
        root = ElementTree.fromstring(xml_text.encode("utf-8"))
    except ElementTree.ParseError:
        return re.findall(r"<loc>\s*([^<]+?)\s*</loc>", xml_text, flags=re.IGNORECASE)
    locations: list[str] = []
    for element in root.iter():
        if element.tag.endswith("loc") and element.text:
            locations.append(element.text.strip())
    return [url for url in locations if url]
