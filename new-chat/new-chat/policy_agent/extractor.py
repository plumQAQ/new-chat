from __future__ import annotations

import re
from datetime import date

from policy_agent.crawler import find_first_date
from policy_agent.models import CrawledPage, PolicyBrief, PolicyLevel, SourceConfig


SUPPORT_PATTERNS = {
    "资金补贴": ["补贴", "补助", "奖补", "奖励", "扶持资金", "专项资金"],
    "税费优惠": ["减免", "退税", "税收优惠", "缓缴"],
    "融资支持": ["贷款", "贴息", "担保", "融资"],
    "人才支持": ["人才", "培训", "用工", "就业"],
    "场地支持": ["租金", "场地", "厂房", "园区"],
}

ENTITY_TERMS = [
    "中小企业",
    "小微企业",
    "高新技术企业",
    "专精特新",
    "民营企业",
    "制造业企业",
    "科技型企业",
    "个体工商户",
    "创业团队",
]

MATERIAL_TERMS = [
    "申请表",
    "营业执照",
    "申报书",
    "财务报表",
    "审计报告",
    "承诺书",
    "项目计划书",
    "证明材料",
]


class PolicyExtractor:
    def __init__(self, sources: list[SourceConfig]) -> None:
        self.sources_by_name = {source.name: source for source in sources}

    def extract_many(self, pages: list[CrawledPage]) -> list[PolicyBrief]:
        briefs = [self.extract(page) for page in pages]
        return sorted(
            briefs,
            key=lambda item: (item.published_at or date.min, item.confidence),
            reverse=True,
        )

    def extract(self, page: CrawledPage) -> PolicyBrief:
        source = self.sources_by_name.get(page.source_name)
        text = page.text
        deadline = extract_deadline(text)
        target_entities = pick_terms(text, ENTITY_TERMS)
        support_type = extract_support_types(text)
        funding_amount = extract_funding_amount(text)
        application_materials = pick_terms(text, MATERIAL_TERMS)
        departments = extract_departments(text)
        confidence = calculate_confidence(text, target_entities, support_type, deadline)
        return PolicyBrief(
            title=clean_title(page.title),
            source=page.source_name,
            url=page.url,
            region=source.region if source else infer_region(text),
            level=source.level if source else PolicyLevel.unknown,
            published_at=page.published_at,
            deadline=deadline,
            target_entities=target_entities,
            support_type=support_type,
            funding_amount=funding_amount,
            application_materials=application_materials,
            departments=departments,
            summary=make_summary(text),
            action_items=make_action_items(deadline, application_materials),
            confidence=confidence,
        )


def clean_title(title: str) -> str:
    title = re.sub(r"[_\-—|].*$", "", title).strip()
    return title or "未命名政策"


def extract_deadline(text: str) -> date | None:
    deadline_patterns = [
        r"(?:截止|截至|受理至|申报至|于)(20\d{2}[年\-/\.]\d{1,2}[月\-/\.]\d{1,2})",
        r"(20\d{2}[年\-/\.]\d{1,2}[月\-/\.]\d{1,2})(?:前|止)",
    ]
    for pattern in deadline_patterns:
        match = re.search(pattern, text)
        if match:
            parsed = find_first_date(match.group(1))
            if parsed:
                return parsed
    return None


def pick_terms(text: str, terms: list[str]) -> list[str]:
    return sorted({term for term in terms if term in text})


def extract_support_types(text: str) -> list[str]:
    found = []
    for label, terms in SUPPORT_PATTERNS.items():
        if any(term in text for term in terms):
            found.append(label)
    return found


def extract_funding_amount(text: str) -> list[str]:
    patterns = [
        r"(?:最高|不超过|给予|按照)[^。\n]{0,20}?\d+(?:\.\d+)?\s*(?:万元|亿元|元)",
        r"\d+(?:\.\d+)?\s*(?:万元|亿元|元)(?:[^。\n]{0,10}?补贴|[^。\n]{0,10}?奖励)?",
    ]
    values: list[str] = []
    for pattern in patterns:
        values.extend(re.findall(pattern, text))
    return sorted(set(v.strip() for v in values))[:8]


def extract_departments(text: str) -> list[str]:
    pattern = r"[\u4e00-\u9fa5]{2,20}(?:局|厅|委|委员会|财政部|工信部|发改委|人民政府)"
    return sorted(set(re.findall(pattern, text)))[:8]


def infer_region(text: str) -> str:
    match = re.search(r"([\u4e00-\u9fa5]{2,8}(?:省|市|区|县))", text[:1000])
    return match.group(1) if match else "未知"


def make_summary(text: str) -> str:
    sentences = re.split(r"[。！？\n]", text)
    signal_words = ["申报", "补贴", "奖补", "支持", "扶持", "资金", "企业", "条件"]
    selected = [
        sentence.strip()
        for sentence in sentences
        if 20 <= len(sentence.strip()) <= 120
        and any(word in sentence for word in signal_words)
    ]
    if not selected:
        selected = [sentence.strip() for sentence in sentences if 20 <= len(sentence.strip()) <= 120]
    return "。".join(selected[:3]) + ("。" if selected else "")


def make_action_items(deadline: date | None, materials: list[str]) -> list[str]:
    items = ["核对企业资质、所属行业、纳税和信用记录是否符合申报条件。"]
    if materials:
        items.append("准备材料：" + "、".join(materials[:6]) + "。")
    else:
        items.append("下载原文附件或办事指南，确认完整申报材料清单。")
    if deadline:
        items.append(f"在 {deadline.isoformat()} 前完成内部评审和线上/线下提交。")
    else:
        items.append("确认主管部门受理窗口和截止时间，避免错过申报周期。")
    return items


def calculate_confidence(
    text: str, target_entities: list[str], support_type: list[str], deadline: date | None
) -> float:
    score = 0.35
    if target_entities:
        score += 0.2
    if support_type:
        score += 0.2
    if deadline:
        score += 0.1
    if any(word in text for word in ["申报条件", "申报材料", "支持标准", "联系方式"]):
        score += 0.15
    return min(score, 0.98)
