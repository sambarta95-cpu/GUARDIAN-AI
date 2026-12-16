import uuid
import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from ai.conversational_admin.tools import SENSITIVE_TOOLS, AdminActionProposal, execute_whitelisted_tool
from core.config import settings

_pending_proposals: dict[str, tuple[int, AdminActionProposal]] = {}

ADMIN_SYSTEM_PROMPT = (
    "You are Guardian AI's Conversational Administration parser.\n"
    "Convert the administrator's natural-language request into ONE whitelisted tool call.\n"
    "Available tools: update_category, update_welcome_message, toggle_antispam_module, set_link_whitelist, get_today_stats, unsupported.\n"
    "SECURITY: Never invent new tools. Return ONLY valid JSON matching the schema."
)


async def parse_admin_request(request_text: str) -> AdminActionProposal:
    payload = {
        "model": settings.ollama_text_model,
        "stream": False,
        "keep_alive": settings.ollama_keep_alive,
        "format": AdminActionProposal.model_json_schema(),
        "options": {"temperature": 0},
        "messages": [
            {"role": "system", "content": ADMIN_SYSTEM_PROMPT},
            {"role": "user", "content": request_text},
        ],
    }
    async with httpx.AsyncClient(timeout=settings.ai_timeout_seconds) as client:
        resp = await client.post(f"{settings.ollama_base_url.rstrip('/')}/api/chat", json=payload)
        resp.raise_for_status()
        raw = resp.json().get("message", {}).get("content", "")

    proposal = AdminActionProposal.model_validate_json(raw)
    if proposal.tool_name in SENSITIVE_TOOLS:
        proposal.requires_confirmation = True
    return proposal


def create_pending_confirmation(admin_user_id: int, proposal: AdminActionProposal) -> str:
    token = uuid.uuid4().hex[:12]
    _pending_proposals[token] = (admin_user_id, proposal)
    return token


async def confirm_and_execute(db: AsyncSession, token: str, actor_user_id: int) -> tuple[bool, str]:
    entry = _pending_proposals.get(token)
    if not entry:
        return False, "This confirmation has expired or was already processed."
    owner_id, proposal = entry
    if owner_id != actor_user_id:
        return False, "⛔ Only the administrator who initiated this change can confirm it."
    _pending_proposals.pop(token, None)
    return True, await execute_whitelisted_tool(db, actor_user_id, proposal)


def cancel_confirmation(token: str, actor_user_id: int) -> tuple[bool, str]:
    entry = _pending_proposals.get(token)
    if not entry:
        return False, "Confirmation already closed."
    if entry[0] != actor_user_id:
        return False, "⛔ You cannot cancel another admin's request."
    _pending_proposals.pop(token, None)
    return True, "❌ Configuration change cancelled."
