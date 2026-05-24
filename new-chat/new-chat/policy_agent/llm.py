from __future__ import annotations

import json
from dataclasses import dataclass

import httpx

from policy_agent.models import PolicyBrief


@dataclass
class LLMConfig:
    endpoint: str
    api_key: str
    model: str
    provider: str = "openai"


class LLMEnhancer:
    """Optional OpenAI-compatible chat completions enhancer."""

    def __init__(self, config: LLMConfig, timeout_seconds: float = 30) -> None:
        self.config = config
        self.timeout_seconds = timeout_seconds

    def enhance_many(self, briefs: list[PolicyBrief]) -> list[PolicyBrief]:
        enhanced: list[PolicyBrief] = []
        for brief in briefs:
            enhanced.append(self.enhance(brief))
        return enhanced

    def enhance(self, brief: PolicyBrief) -> PolicyBrief:
        prompt = {
            "title": brief.title,
            "region": brief.region,
            "level": brief.level.value,
            "target_entities": brief.target_entities,
            "support_type": brief.support_type,
            "funding_amount": brief.funding_amount,
            "deadline": brief.deadline.isoformat() if brief.deadline else None,
            "summary": brief.summary,
            "action_items": brief.action_items,
        }
        try:
            payload = self._call_model(prompt)
            summary = str(payload.get("summary") or brief.summary).strip()
            action_items = payload.get("action_items")
            if not isinstance(action_items, list):
                action_items = brief.action_items
            return brief.model_copy(
                update={
                    "summary": summary[:500],
                    "action_items": [str(item).strip() for item in action_items if str(item).strip()][:6],
                    "confidence": min(0.99, brief.confidence + 0.03),
                }
            )
        except Exception:
            return brief

    def _call_model(self, prompt: dict) -> dict:
        if self.config.provider == "gemini":
            return self._call_gemini(prompt)
        return self._call_openai_compatible(prompt)

    def _call_openai_compatible(self, prompt: dict) -> dict:
        endpoint = self.config.endpoint.strip()
        if self.config.provider == "deepseek" and not endpoint:
            endpoint = "https://api.deepseek.com/chat/completions"
        response = httpx.post(
            endpoint,
            timeout=self.timeout_seconds,
            headers={
                "Authorization": f"Bearer {self.config.api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": self.config.model,
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are a policy analyst. Return compact JSON only: "
                            "{\"summary\":\"...\",\"action_items\":[\"...\"]}. "
                            "Write in Chinese. Do not invent dates or subsidy amounts."
                        ),
                    },
                    {
                        "role": "user",
                        "content": json.dumps(prompt, ensure_ascii=False),
                    },
                ],
                "temperature": 0.2,
            },
        )
        response.raise_for_status()
        content = response.json()["choices"][0]["message"]["content"]
        return json.loads(content)

    def _call_gemini(self, prompt: dict) -> dict:
        endpoint = self.config.endpoint.strip() or (
            "https://generativelanguage.googleapis.com/v1beta/"
            f"models/{self.config.model}:generateContent"
        )
        instruction = (
            "你是政策分析师。只返回 JSON："
            "{\"summary\":\"...\",\"action_items\":[\"...\"]}。"
            "不要编造日期、补贴金额、主管部门或申报条件。"
        )
        response = httpx.post(
            endpoint,
            timeout=self.timeout_seconds,
            headers={
                "x-goog-api-key": self.config.api_key,
                "Content-Type": "application/json",
            },
            json={
                "contents": [
                    {
                        "role": "user",
                        "parts": [
                            {
                                "text": instruction
                                + "\n\n政策抽取结果："
                                + json.dumps(prompt, ensure_ascii=False)
                            }
                        ],
                    }
                ],
                "generationConfig": {
                    "temperature": 0.2,
                    "responseMimeType": "application/json",
                },
            },
        )
        response.raise_for_status()
        data = response.json()
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(text)
