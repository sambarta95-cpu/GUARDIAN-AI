import asyncio
from datetime import datetime, timedelta, timezone
from aiogram import Bot
from aiogram.types import ChatPermissions, InlineKeyboardButton, InlineKeyboardMarkup
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from core.config import settings
from database.models import GroupConfig, Member, VerificationConfig, VerificationSession
from database.session import AsyncSessionLocal
from verification.captcha import generate_captcha, hash_answer

logger = structlog.get_logger()


def quarantine_permissions() -> ChatPermissions:
    return ChatPermissions(
        can_send_messages=False, can_send_audios=False, can_send_documents=False,
        can_send_photos=False, can_send_videos=False, can_send_video_notes=False,
        can_send_voice_notes=False, can_send_polls=False, can_send_other_messages=False,
        can_add_web_page_previews=False,
    )


def verified_permissions(cfg: VerificationConfig) -> ChatPermissions:
    return ChatPermissions(
        can_send_messages=True,
        can_send_audios=cfg.verified_can_send_media,
        can_send_documents=cfg.verified_can_send_media,
        can_send_photos=cfg.verified_can_send_media,
        can_send_videos=cfg.verified_can_send_media,
        can_send_video_notes=cfg.verified_can_send_media,
        can_send_voice_notes=cfg.verified_can_send_media,
        can_send_polls=True,
        can_send_other_messages=cfg.verified_can_send_other,
        can_add_web_page_previews=cfg.verified_can_add_web_previews,
    )


def build_captcha_keyboard(session_id: int, user_id: int, options: list[str]) -> InlineKeyboardMarkup:
    buttons = [InlineKeyboardButton(text=opt, callback_data=f"verify:{session_id}:{user_id}:{opt}") for opt in options]
    return InlineKeyboardMarkup(inline_keyboard=[buttons[:2], buttons[2:]])


async def start_verification(bot: Bot, db: AsyncSession, chat_id: int, user_id: int, username: str | None, full_name: str) -> VerificationSession | None:
    cfg = await db.get(VerificationConfig, chat_id)
    if not cfg or not cfg.enabled:
        return None

    member = await db.get(Member, user_id)
    if not member:
        member = Member(user_id=user_id, username=username, full_name=full_name, is_verified=False)
        db.add(member)
    else:
        member.username = username
        member.full_name = full_name
        if member.is_approved:
            member.is_verified = True
            await db.commit()
            return None
        member.is_verified = False

    await bot.restrict_chat_member(chat_id=chat_id, user_id=user_id, permissions=quarantine_permissions())

    challenge = generate_captcha(cfg.difficulty)
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=cfg.timeout_seconds)
    ver_session = VerificationSession(
        user_id=user_id, chat_id=chat_id, expected_answer_hash=challenge.answer_hash,
        max_attempts=cfg.max_attempts, status="pending", expires_at=expires_at,
    )
    db.add(ver_session)
    await db.flush()

    group = await db.get(GroupConfig, chat_id)
    mention = f'<a href="tg://user?id={user_id}">{full_name}</a>'
    welcome_text = (group.welcome_message if group else "Welcome {mention}!").replace("{mention}", mention)

    msg = await bot.send_message(
        chat_id=chat_id,
        text=(
            f"{welcome_text}\n\n"
            f"🔐 <b>Verification Required</b>\n{challenge.question}\n"
            f"<i>You have {cfg.timeout_seconds} seconds and {cfg.max_attempts} attempts.</i>"
        ),
        reply_markup=build_captcha_keyboard(ver_session.id, user_id, challenge.options),
    )
    ver_session.prompt_message_id = msg.message_id
    await db.commit()
    return ver_session


async def apply_failed_action(bot: Bot, chat_id: int, user_id: int, action: str, reason: str) -> None:
    try:
        if action == "ban":
            await bot.ban_chat_member(chat_id=chat_id, user_id=user_id)
        elif action == "kick":
            await bot.ban_chat_member(chat_id=chat_id, user_id=user_id)
            await bot.unban_chat_member(chat_id=chat_id, user_id=user_id, only_if_banned=True)
        await bot.send_message(
            chat_id=settings.owner_user_id,
            text=f"⚠️ <b>Verification Alert</b>\nUser <code>{user_id}</code> failed verification ({reason}). Action: <b>{action}</b>.",
        )
    except Exception as exc:
        logger.warning("failed_verification_action_error", user_id=user_id, error=str(exc))


async def evaluate_verification_attempt(db: AsyncSession, session_id: int, actor_user_id: int, selected_answer: str) -> tuple[str, VerificationSession | None]:
    ver_session = await db.get(VerificationSession, session_id)
    if not ver_session or ver_session.status != "pending":
        return "not_found", None
    if ver_session.user_id != actor_user_id:
        return "forbidden", ver_session

    now = datetime.now(timezone.utc)
    expires = ver_session.expires_at if ver_session.expires_at.tzinfo else ver_session.expires_at.replace(tzinfo=timezone.utc)
    if now > expires:
        ver_session.status = "expired"
        await db.commit()
        return "expired", ver_session

    ver_session.attempts += 1
    if hash_answer(selected_answer) == ver_session.expected_answer_hash:
        ver_session.status = "passed"
        member = await db.get(Member, actor_user_id)
        if member:
            member.is_verified = True
        await db.commit()
        return "passed", ver_session

    if ver_session.attempts >= ver_session.max_attempts:
        ver_session.status = "failed"
        await db.commit()
        return "failed", ver_session

    await db.commit()
    return "retry", ver_session


async def verification_timeout_reaper(bot: Bot) -> None:
    while True:
        try:
            async with AsyncSessionLocal() as db:
                now = datetime.now(timezone.utc)
                expired_sessions = (
                    await db.execute(select(VerificationSession).where(VerificationSession.status == "pending", VerificationSession.expires_at <= now))
                ).scalars().all()
                for s in expired_sessions:
                    s.status = "expired"
                    cfg = await db.get(VerificationConfig, s.chat_id)
                    action = cfg.failed_action if cfg else "kick"
                    if s.prompt_message_id:
                        try:
                            await bot.delete_message(chat_id=s.chat_id, message_id=s.prompt_message_id)
                        except Exception:
                            pass
                    await apply_failed_action(bot, s.chat_id, s.user_id, action, "timeout")
                if expired_sessions:
                    await db.commit()
        except Exception as exc:
            logger.error("verification_reaper_error", error=str(exc))
        await asyncio.sleep(15)
