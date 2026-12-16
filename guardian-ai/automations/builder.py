from typing import Any, Literal
import httpx
from pydantic import BaseModel, Field

from core.config import settings

TriggerType = Literal["member_join", "moderation_violation", "message_received"]
ActionType = Literal["WARN", "MUTE", "RESTRICT_MEDIA", "DELETE_MESSAGE", "NOTIFY_ADMIN"]


class AutomationRuleDraft(BaseModel):
    name: str = Field(max_length=120)
    trigger_type: TriggerType
    conditions: dict[str, Any] = Field(default_factory=dict)
    action_type: ActionType
    action_params: dict[str, Any] = Field(default_factory=dict)


async def build_automation_from_text(description: str) -> AutomationRuleDraft:
    payload = {
        "model": settings.ollama_text_model,
        "stream": False,
        "keep_alive": settings.ollama_keep_alive,
        "format": AutomationRuleDraft.model_json_schema(),
        "options": {"temperature": 0},
        "messages": [
            {"role": "system", "content": "Convert the admin's automation request into a safe Trigger-Condition-Action JSON rule."},
            {"role": "user", "content": description},
        ],
    }
    async with httpx.AsyncClient(timeout=settings.ai_timeout_seconds) as client:
        resp = await client.post(f"{settings.ollama_base_url.rstrip('/')}/api/chat", json=payload)
        resp.raise_for_status()
        return AutomationRuleDraft.model_validate_json(resp.json().get("message", {}).get("content", ""))
