from datetime import datetime, timezone
import json
from typing import Any, Literal
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from database.models import AntiSpamConfig, AuditLog, GroupConfig, ModerationCategory, ModerationEvent

AllowedToolName = Literal[
    "update_category",
    "update_welcome_message",
    "toggle_antispam_module",
    "set_link_whitelist",
    "get_today_stats",
    "unsupported",
]
SENSITIVE_TOOLS = {"update_category", "toggle_antispam_module", "set_link_whitelist"}


class AdminActionProposal(BaseModel):
    tool_name: AllowedToolName
    arguments: dict[str, Any] = Field(default_factory=dict)
    explanation: str
    requires_confirmation: bool


async def execute_whitelisted_tool(db: AsyncSession, actor_id: int, proposal: AdminActionProposal) -> str:
    tool = proposal.tool_name
    args = proposal.arguments

    if tool == "get_today_stats":
        today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        count = (
            await db.execute(select(func.count()).select_from(ModerationEvent).where(ModerationEvent.created_at >= today_start))
        ).scalar_one()
        return f"📊 Today's moderation events: <b>{count}</b>."

    if tool == "update_category":
        code = str(args.get("code", "")).upper()
        cat = await db.get(ModerationCategory, code)
        if not cat:
            return f"❌ Category '{code}' not found."
        before = {"enabled": cat.enabled, "sensitivity": cat.sensitivity, "punishment_action": cat.punishment_action}
        if "enabled" in args:
            cat.enabled = bool(args["enabled"])
        if "sensitivity" in args:
            cat.sensitivity = max(0.1, min(1.0, float(args["sensitivity"])))
        if "punishment_action" in args and str(args["punishment_action"]).upper() in ("DELETE", "WARN", "RESTRICT", "ADMIN_REVIEW"):
            cat.punishment_action = str(args["punishment_action"]).upper()
        after = {"enabled": cat.enabled, "sensitivity": cat.sensitivity, "punishment_action": cat.punishment_action}
        db.add(AuditLog(actor_id=actor_id, actor_type="conv_ai", action_name=f"update_category:{code}", before_json=json.dumps(before), after_json=json.dumps(after), confirmed=True))
        await db.commit()
        return f"✅ Updated Category <b>{code}</b> ({cat.name}): {after}"

    if tool == "update_welcome_message":
        new_msg = str(args.get("welcome_message", "")).strip()
        if not new_msg:
            return "❌ Welcome message cannot be empty."
        group = await db.get(GroupConfig, settings.allowed_group_id)
        if not group:
            return "❌ Group config not found."
        before = {"welcome_message": group.welcome_message}
        group.welcome_message = new_msg[:500]
        db.add(AuditLog(actor_id=actor_id, actor_type="conv_ai", action_name="update_welcome_message", before_json=json.dumps(before), after_json=json.dumps({"welcome_message": group.welcome_message}), confirmed=True))
        await db.commit()
        return f"✅ Welcome message updated to:\n<i>{group.welcome_message}</i>"

    if tool == "toggle_antispam_module":
        mod_name = str(args.get("module_name", "")).lower()
        mod = await db.get(AntiSpamConfig, mod_name)
        if not mod:
            return f"❌ Anti-spam module '{mod_name}' not found."
        before = {"enabled": mod.enabled}
        mod.enabled = bool(args.get("enabled", not mod.enabled))
        db.add(AuditLog(actor_id=actor_id, actor_type="conv_ai", action_name=f"toggle_antispam:{mod_name}", before_json=json.dumps(before), after_json=json.dumps({"enabled": mod.enabled}), confirmed=True))
        await db.commit()
        return f"✅ Anti-spam module <b>{mod_name}</b> is now {'ON' if mod.enabled else 'OFF'}."

    if tool == "set_link_whitelist":
        mod = await db.get(AntiSpamConfig, "links")
        if not mod:
            return "❌ Links module not found."
        domains = [str(d).lower().strip() for d in args.get("domains", []) if str(d).strip()]
        block_others = bool(args.get("block_all_external", True))
        before = {"whitelist": mod.whitelist_json, "threshold": mod.threshold_json}
        mod.whitelist_json = json.dumps(domains)
        mod.threshold_json = json.dumps({"block_all_external": block_others})
        db.add(AuditLog(actor_id=actor_id, actor_type="conv_ai", action_name="set_link_whitelist", before_json=json.dumps(before), after_json=json.dumps({"whitelist": domains, "block_all_external": block_others}), confirmed=True))
        await db.commit()
        return f"✅ Link policy updated. Allowed domains: <code>{', '.join(domains)}</code> (block others={block_others})."

    return "ℹ️ Request could not be mapped to a supported safe configuration tool."
