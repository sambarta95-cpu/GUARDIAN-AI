from datetime import datetime, timedelta, timezone
from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from database.models import Member, Sanction, Warning
from moderation.punishment import issue_warning_and_escalate, mute_permissions, unmute_permissions

router = Router(name="member_commands")


async def _is_admin(message: Message) -> bool:
    if not message.from_user:
        return False
    if message.from_user.id == settings.owner_user_id:
        return True
    if message.chat.type in ("group", "supergroup"):
        member = await message.bot.get_chat_member(message.chat.id, message.from_user.id)
        return member.status in ("administrator", "creator")
    return False


def _extract_target_user_id(message: Message) -> tuple[int | None, str]:
    parts = (message.text or "").split(maxsplit=2)
    if message.reply_to_message and message.reply_to_message.from_user:
        return message.reply_to_message.from_user.id, " ".join(parts[1:]) if len(parts) > 1 else "No reason"
    if len(parts) >= 2 and parts[1].isdigit():
        return int(parts[1]), parts[2] if len(parts) >= 3 else "No reason"
    return None, ""


@router.message(Command("warn"))
async def cmd_warn(message: Message, db: AsyncSession) -> None:
    if not await _is_admin(message):
        await message.answer("⛔ Admin permission required.")
        return
    target_id, reason = _extract_target_user_id(message)
    if not target_id:
        await message.answer("Usage: Reply with /warn [reason] or /warn <user_id> [reason]")
        return
    count, action = await issue_warning_and_escalate(message.bot, db, settings.allowed_group_id, target_id, reason, issued_by=str(message.from_user.id))
    await message.answer(f"⚠️ User <code>{target_id}</code> warned (Total: {count}). Action: <b>{action}</b>.")


@router.message(Command("warnings"))
async def cmd_warnings(message: Message, db: AsyncSession) -> None:
    target_id, _ = _extract_target_user_id(message)
    target_id = target_id or (message.from_user.id if message.from_user else 0)
    rows = (await db.execute(select(Warning).where(Warning.user_id == target_id, Warning.active.is_(True)))).scalars().all()
    await message.answer(f"⚠️ User <code>{target_id}</code> has <b>{len(rows)}</b> active warning(s).")


@router.message(Command("mute"))
async def cmd_mute(message: Message, db: AsyncSession) -> None:
    if not await _is_admin(message):
        await message.answer("⛔ Admin permission required.")
        return
    target_id, arg = _extract_target_user_id(message)
    if not target_id:
        await message.answer("Usage: Reply with /mute [minutes]")
        return
    minutes = int(arg.split()[0]) if arg and arg.split()[0].isdigit() else 15
    until = datetime.now(timezone.utc) + timedelta(minutes=minutes)
    await message.bot.restrict_chat_member(settings.allowed_group_id, target_id, mute_permissions(), until_date=until)
    db.add(Sanction(user_id=target_id, sanction_type="mute", reason=f"Manual mute ({minutes}m)", duration_seconds=minutes * 60, issued_by=str(message.from_user.id), expires_at=until))
    await db.commit()
    await message.answer(f"🔇 Muted <code>{target_id}</code> for {minutes}m.")


@router.message(Command("unmute"))
async def cmd_unmute(message: Message) -> None:
    if not await _is_admin(message):
        await message.answer("⛔ Admin permission required.")
        return
    target_id, _ = _extract_target_user_id(message)
    if target_id:
        await message.bot.restrict_chat_member(settings.allowed_group_id, target_id, unmute_permissions())
        await message.answer(f"🔊 Unmuted <code>{target_id}</code>.")


@router.message(Command("ban"))
async def cmd_ban(message: Message, db: AsyncSession) -> None:
    if not await _is_admin(message):
        await message.answer("⛔ Admin permission required.")
        return
    target_id, reason = _extract_target_user_id(message)
    if target_id:
        await message.bot.ban_chat_member(settings.allowed_group_id, target_id)
        db.add(Sanction(user_id=target_id, sanction_type="ban", reason=reason, issued_by=str(message.from_user.id)))
        await db.commit()
        await message.answer(f"🚫 Banned <code>{target_id}</code>.")


@router.message(Command("unban"))
async def cmd_unban(message: Message) -> None:
    if not await _is_admin(message):
        await message.answer("⛔ Admin permission required.")
        return
    target_id, _ = _extract_target_user_id(message)
    if target_id:
        await message.bot.unban_chat_member(settings.allowed_group_id, target_id, only_if_banned=True)
        await message.answer(f"✅ Unbanned <code>{target_id}</code>.")


@router.message(Command("approve"))
async def cmd_approve(message: Message, db: AsyncSession) -> None:
    if not await _is_admin(message):
        await message.answer("⛔ Admin permission required.")
        return
    target_id, _ = _extract_target_user_id(message)
    if target_id:
        member = await db.get(Member, target_id) or Member(user_id=target_id)
        member.is_verified, member.is_approved = True, True
        db.add(member)
        await db.commit()
        await message.answer(f"⭐ Approved <code>{target_id}</code>.")
