import json
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from automations.builder import build_automation_from_text
from bot.commands.members import _is_admin
from database.models import AuditLog, AutomationRule

router = Router(name="automation_commands")


@router.message(Command("automations"))
async def cmd_automations(message: Message, db: AsyncSession) -> None:
    if not await _is_admin(message) or not message.from_user:
        await message.answer("⛔ Admin permission required.")
        return
    parts = (message.text or "").split(maxsplit=2)
    if len(parts) == 1:
        rules = (await db.execute(select(AutomationRule))).scalars().all()
        if not rules:
            await message.answer("⚡ No automations yet. Use /automations add <description>")
            return
        lines = [f"• <b>#{r.id}</b> {'✅' if r.enabled else '❌'} {r.name} ({r.trigger_type} → {r.action_type})" for r in rules]
        await message.answer("⚡ <b>Automations</b>\n" + "\n".join(lines))
        return
    if parts[1].lower() == "toggle" and len(parts) == 3 and parts[2].isdigit():
        rule = await db.get(AutomationRule, int(parts[2]))
        if rule:
            rule.enabled = not rule.enabled
            await db.commit()
            await message.answer(f"⚡ Rule #{rule.id} is now {'ENABLED' if rule.enabled else 'DISABLED'}.")
        return
    if parts[1].lower() == "add" and len(parts) == 3:
        try:
            draft = await build_automation_from_text(parts[2])
        except Exception:
            await message.answer("⚠️ Could not parse rule.")
            return
        rule = AutomationRule(
            name=draft.name, enabled=True, trigger_type=draft.trigger_type,
            conditions_json=json.dumps(draft.conditions), action_type=draft.action_type,
            action_params_json=json.dumps(draft.action_params), created_by=message.from_user.id,
        )
        db.add(rule)
        await db.flush()
        db.add(AuditLog(actor_id=message.from_user.id, action_name=f"create_automation:{rule.id}"))
        await db.commit()
        await message.answer(f"✅ Created Automation #{rule.id}: {rule.name}")
