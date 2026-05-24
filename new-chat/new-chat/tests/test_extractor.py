from pathlib import Path

from policy_agent.crawler import extract_readable_text
from policy_agent.extractor import PolicyExtractor
from policy_agent.models import CrawledPage, PolicyLevel, SourceConfig


def test_extract_policy_brief_from_sample_html() -> None:
    html = Path("examples/sample_policy.html").read_text(encoding="utf-8")
    title, text, published_at = extract_readable_text(html)
    page = CrawledPage(
        url="https://example.gov.cn/policy/1.html",
        source_name="示例政府网",
        title=title,
        text=text,
        published_at=published_at,
    )
    extractor = PolicyExtractor(
        [
            SourceConfig(
                name="示例政府网",
                base_url="https://example.gov.cn/",
                region="示例市",
                level=PolicyLevel.municipal,
            )
        ]
    )

    brief = extractor.extract(page)

    assert brief.title == "关于组织申报2026年中小企业数字化转型专项资金的通知"
    assert brief.published_at and brief.published_at.isoformat() == "2026-05-20"
    assert brief.deadline and brief.deadline.isoformat() == "2026-06-30"
    assert "中小企业" in brief.target_entities
    assert "资金补贴" in brief.support_type
    assert any("50万元" in amount for amount in brief.funding_amount)
    assert "申请表" in brief.application_materials
    assert brief.region == "示例市"
    assert brief.level == PolicyLevel.municipal
    assert brief.confidence >= 0.8
