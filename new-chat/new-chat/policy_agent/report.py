from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from policy_agent.models import PolicyBrief


def write_json(briefs: list[PolicyBrief], path: str | Path) -> None:
    payload = [brief.model_dump(mode="json") for brief in briefs]
    Path(path).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def write_markdown(briefs: list[PolicyBrief], path: str | Path) -> None:
    lines = [
        "# 政府扶持政策标准化简报",
        "",
        f"- 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- 政策数量：{len(briefs)}",
        "",
    ]
    for idx, brief in enumerate(briefs, start=1):
        lines.extend(
            [
                f"## {idx}. {brief.title}",
                "",
                f"- 来源：{brief.source}",
                f"- 地区/层级：{brief.region} / {brief.level.value}",
                f"- 发布时间：{brief.published_at.isoformat() if brief.published_at else '未识别'}",
                f"- 截止时间：{brief.deadline.isoformat() if brief.deadline else '未识别'}",
                f"- 适用对象：{format_list(brief.target_entities)}",
                f"- 支持方式：{format_list(brief.support_type)}",
                f"- 金额标准：{format_list(brief.funding_amount)}",
                f"- 申报材料：{format_list(brief.application_materials)}",
                f"- 主管部门：{format_list(brief.departments)}",
                f"- 置信度：{brief.confidence:.2f}",
                f"- 原文链接：{brief.url}",
                "",
                "**政策摘要**",
                "",
                brief.summary or "未能自动生成摘要，请查看原文。",
                "",
                "**行动建议**",
                "",
            ]
        )
        lines.extend(f"- {item}" for item in brief.action_items)
        lines.append("")
    Path(path).write_text("\n".join(lines), encoding="utf-8")


def format_list(values: list[str]) -> str:
    return "、".join(values) if values else "未识别"
