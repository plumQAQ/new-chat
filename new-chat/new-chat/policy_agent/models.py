from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, HttpUrl


class PolicyLevel(str, Enum):
    national = "国家级"
    provincial = "省级"
    municipal = "市级"
    district = "区县级"
    unknown = "未知"


class SourceConfig(BaseModel):
    name: str
    base_url: HttpUrl
    rss_urls: list[HttpUrl] = Field(default_factory=list)
    sitemap_urls: list[HttpUrl] = Field(default_factory=list)
    search_urls: list[str] = Field(default_factory=list)
    include_keywords: list[str] = Field(default_factory=list)
    exclude_keywords: list[str] = Field(default_factory=list)
    region: str = "全国"
    level: PolicyLevel = PolicyLevel.unknown


class AgentConfig(BaseModel):
    query_keywords: list[str] = Field(
        default_factory=lambda: ["扶持政策", "补贴", "奖补", "申报", "专项资金", "惠企政策"]
    )
    max_candidates_per_source: int = 30
    max_pages: int = 80
    timeout_seconds: float = 12
    user_agent: str = "PolicyBriefingAgent/0.1 (+https://example.local)"
    bing_search_key_env: str | None = None
    bing_search_endpoint: str = "https://api.bing.microsoft.com/v7.0/search"
    global_search_domains: list[str] = Field(default_factory=list)
    sources: list[SourceConfig]


class CandidateUrl(BaseModel):
    url: HttpUrl
    source_name: str
    title: str = ""
    discovered_at: datetime = Field(default_factory=datetime.now)
    score: float = 0


class CrawledPage(BaseModel):
    url: HttpUrl
    source_name: str
    title: str
    text: str
    html: str = ""
    published_at: date | None = None
    fetched_at: datetime = Field(default_factory=datetime.now)
    metadata: dict[str, Any] = Field(default_factory=dict)


class PolicyBrief(BaseModel):
    title: str
    source: str
    url: HttpUrl
    region: str = "未知"
    level: PolicyLevel = PolicyLevel.unknown
    published_at: date | None = None
    deadline: date | None = None
    target_entities: list[str] = Field(default_factory=list)
    support_type: list[str] = Field(default_factory=list)
    funding_amount: list[str] = Field(default_factory=list)
    application_materials: list[str] = Field(default_factory=list)
    departments: list[str] = Field(default_factory=list)
    summary: str = ""
    action_items: list[str] = Field(default_factory=list)
    confidence: float = 0.0
