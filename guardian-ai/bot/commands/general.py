from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from core.hardware import detect_hardware
from database.models import GroupConfig, ModerationCategory

router = Router(name="general_commands")


@router.message(Command("start"))
async def cmd_start(message: Message) -> None:
    await message.answer("🛡️ <b>Guardian AI</b> is active. Use /help to view commands or /status for system health.")


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(
        "<b>Guardian AI Commands</b>\n"
        "General: /start /help /setup /status /settings\n"
        "Moderation: /categories /modlog /review\n"
        "Members: /warn /warnings /mute /unmute /ban /unban /approve\n"
        "Protection: /antispam /lock /unlock /emergency /automations\n"
        "AI: /ai /ask /aihelp"
    )


@router.message(Command("setup"))
async def cmd_setup(message: Message, db: AsyncSession) -> None:
    if message.chat.type not in ("group", "supergroup"):
        await message.answer("Run /setup inside your target Telegram Supergroup.")
        return
    me = await message.bot.get_me()
    bot_member = await message.bot.get_chat_member(message.chat.id, me.id)
    can_delete = getattr(bot_member, "can_delete_messages", False)
    can_restrict = getattr(bot_member, "can_restrict_members", False)
    group = await db.get(GroupConfig, settings.allowed_group_id)
    if group and message.chat.title:
        group.group_name = message.chat.title
        await db.commit()
    await message.answer(
        f"⚙️ <b>Setup Check — {message.chat.title}</b>\n"
        f"• Delete Messages: {'✅' if can_delete else '❌'}\n"
        f"• Restrict Members: {'✅' if can_restrict else '❌'}"
    )


@router.message(Command("status"))
async def cmd_status(message: Message, db: AsyncSession) -> None:
    hw = detect_hardware()
    enabled_count = (await db.execute(select(func.count()).select_from(ModerationCategory).where(ModerationCategory.enabled.is_(True)))).scalar_one()
    await message.answer(
        f"📊 <b>Guardian AI Status</b>\n• Tier: <b>{hw.recommended_tier.upper()}</b> ({hw.total_ram_gb} GB RAM)\n"
        f"• Models: <code>{hw.recommended_text_model}</code> / <code>{hw.recommended_vision_model}</code>\n"
        f"• Active Categories: {enabled_count}/16"
    )


@router.message(Command("settings"))
async def cmd_settings(message: Message, db: AsyncSession) -> None:
    group = await db.get(GroupConfig, settings.allowed_group_id)
    if group:
        await message.answer(
            f"🛠️ <b>{group.group_name}</b>\n• Emergency: {'🚨 ON' if group.emergency_mode else 'OFF'}\n"
            f"• Locked: {'🔒 YES' if group.group_locked else 'NO'}\n• Retention: {group.retention_days} days"
        )
