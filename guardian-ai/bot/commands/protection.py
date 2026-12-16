from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from bot.commands.members import _is_admin
from core.config import settings
from database.models import AntiSpamConfig, AuditLog, GroupConfig
from moderation.punishment import mute_permissions, unmute_permissions

router = Router(name="protection_commands")


@router.message(Command("lock"))
async def cmd_lock(message: Message, db: AsyncSession) -> None:
    if not await _is_admin(message):
        await message.answer("⛔ Admin permission required.")
        return
    await message.bot.set_chat_permissions(settings.allowed_group_id, mute_permissions())
    group = await db.get(GroupConfig, settings.allowed_group_id)
    if group:
        group.group_locked = True
    db.add(AuditLog(actor_id=message.from_user.id, action_name="group_lock"))
    await db.commit()
    await message.answer("🔒 Group locked.")


@router.message(Command("unlock"))
async def cmd_unlock(message: Message, db: AsyncSession) -> None:
    if not await _is_admin(message):
        await message.answer("⛔ Admin permission required.")
        return
    await message.bot.set_chat_permissions(settings.allowed_group_id, unmute_permissions())
    group = await db.get(GroupConfig, settings.allowed_group_id)
    if group:
        group.group_locked = False
        group.emergency_mode = False
    db.add(AuditLog(actor_id=message.from_user.id, action_name="group_unlock"))
    await db.commit()
    await message.answer("🔓 Group unlocked.")


@router.message(Command("emergency"))
async def cmd_emergency(message: Message, db: AsyncSession) -> None:
    if not await _is_admin(message):
        await message.answer("⛔ Admin permission required.")
        return
    await message.bot.set_chat_permissions(settings.allowed_group_id, mute_permissions())
    group = await db.get(GroupConfig, settings.allowed_group_id)
    if group:
        group.emergency_mode = True
        group.group_locked = True
    db.add(AuditLog(actor_id=message.from_user.id, action_name="emergency_mode_on"))
    await db.commit()
    await message.answer("🚨 Emergency mode active. Use /unlock when safe.")


@router.message(Command("antispam", "antiraid"))
async def cmd_antispam(message: Message, db: AsyncSession) -> None:
    modules = (await db.execute(select(AntiSpamConfig))).scalars().all()
    lines = [f"• <b>{m.module_name}</b>: {'✅ ON' if m.enabled else '❌ OFF'} ({m.action})" for m in modules]
    await message.answer("🛡️ <b>Anti-Spam Modules</b>\n" + "\n".join(lines))
