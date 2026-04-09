"""Optional OpenAI structured decisions for ambiguous fields (deterministic-first)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from backend.core.settings import get_settings
@dataclass
class LlmFieldDecision:
    text: str
    confidence: float


def maybe_resolve_field(
    field: dict[str, Any],
    observed: dict[str, Any],
    profile: Any,
    answer_rows: list[Any],
) -> LlmFieldDecision | None:
    settings = get_settings()
    if not settings.openai_api_key:
        return None
    try:
        from openai import OpenAI
    except ImportError:
        return None

    client = OpenAI(api_key=settings.openai_api_key)
    prompt = (
        "You fill one job application field. Return JSON only: "
        '{"text": string, "confidence": number 0-1}.\n'
        f"Field label: {field.get('label')}\n"
        f"Field type: {field.get('field_type')}\n"
        f"Applicant name: {profile.full_name}\n"
        f"Applicant email: {profile.email}\n"
    )
    resp = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
        response_format={"type": "json_object"},
    )
    raw = resp.choices[0].message.content or "{}"
    import json

    data = json.loads(raw)
    text = str(data.get("text", "")).strip()
    conf = float(data.get("confidence", 0.0))
    return LlmFieldDecision(text=text, confidence=conf)
