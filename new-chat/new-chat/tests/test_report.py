import json

from policy_agent.models import PolicyBrief, PolicyLevel
from policy_agent.report import write_json, write_markdown


def test_report_outputs(tmp_path) -> None:
    brief = PolicyBrief(
        title="测试政策",
        source="测试源",
        url="https://example.gov.cn/a.html",
        region="全国",
        level=PolicyLevel.national,
        target_entities=["中小企业"],
        support_type=["资金补贴"],
        summary="支持中小企业申报补贴。",
        confidence=0.9,
    )

    json_path = tmp_path / "brief.json"
    md_path = tmp_path / "brief.md"
    write_json([brief], json_path)
    write_markdown([brief], md_path)

    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload[0]["title"] == "测试政策"
    markdown = md_path.read_text(encoding="utf-8")
    assert "# 政府扶持政策标准化简报" in markdown
    assert "测试政策" in markdown
