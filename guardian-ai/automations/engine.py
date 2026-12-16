from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
from typing import Any
from aiogram import Bot
from aiogram.types import ChatPermissions
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from database.models import AutomationRule
from moderation.punishment import issue_warning_and_escalate, mute_permissions

ALLOWED_TRIGGERS = {"member_join", "moderation_violation", "message_received"}
ALLOWED_ACTIONS = {"WARN", "MUTE", "RESTRICT_MEDIA", "DELETE_MESSAGE", "NOTIFY_ADMIN"}


@dataclass(frozen=True)
class AutomationContext:
    trigger_type: str
    chat_id: int
    user_id: int
    message_id: int | None = None
    is_verified: bool = True
    category_code: str = "NONE"
    violation_count: int = 0
    contains_link: bool = False


def _conditions_match(conditions: dict[str, Any], ctx: AutomationContext) -> bool:
    if "is_verified" in conditions and bool(conditions["is_verified"]) != ctx.is_verified:
        return False
    if "category_code" in conditions and str(conditions["category_code"]).upper() != ctx.category_code.upper():
        return False
    if "min_violations" in conditions and ctx.violation_count < int(conditions["min_violations"]):
        return False
    if "contains_link" in conditions and bool(conditions["contains_link"]) != ctx.contains_link:
        return False
    return True


async def evaluate_automations(bot: Bot | None, db: AsyncSession, ctx: AutomationContext) -> list[str]:
    if ctx.trigger_type not in ALLOWED_TRIGGERS:
        return []
    rules = (await db.execute(select(AutomationRule).where(AutomationRule.enabled.is_(True), AutomationRule.trigger_type == ctx.trigger_type))).scalars().all()
    executed: list[str] = []
    for rule in rules:
        if rule.action_type not in ALLOWED_ACTIONS:
            continue
        try:
            conditions = json.loads(rule.conditions_json or "{}")
            params = json.loads(rule.action_params_json or "{}")
        except json.JSONDecodeError:
            continue
        if not _conditions_match(conditions, ctx):
            continue
        rule.trigger_count += 1
        executed.append(rule.action_type)
        if rule.action_type == "WARN":
            await issue_warning_and_escalate(bot, db, ctx.chat_id, ctx.user_id, str(params.get("reason", rule.name)), ctx.category_code or "AUTO", "automation")
        elif rule.action_type == "MUTE" and bot:
            until = datetime.now(timezone.utc) + timedelta(minutes=int(params.get("duration_minutes", 15)))
            try:
                await bot.restrict_chat_member(ctx.chat_id, ctx.user_id, mute_permissions(), until_date=until)
            except Exception:
                pass
        elif rule.action_type == "RESTRICT_MEDIA" and bot:
            until = datetime.now(timezone.utc) + timedelta(minutes=int(params.get("duration_minutes", 15)))
            try:
                await bot.restrict_chat_member(ctx.chat_id, ctx.user_id, ChatPermissions(can_send_messages=True, can_send_photos=False, can_send_videos=False), until_date=until)
            except Exception:
                pass
        elif rule.action_type == "DELETE_MESSAGE" and bot and ctx.message_id:
            try:
                await bot.delete_message(ctx.chat_id, ctx.message_id)
            except Exception:
                pass
        elif rule.action_type == "NOTIFY_ADMIN" and bot:
            try:
                await bot.send_message(settings.owner_user_id, f"⚡ Automation Triggered: {rule.name}")
            except Exception:
                pass
    if executed:
        await db.commit()
    return executed
