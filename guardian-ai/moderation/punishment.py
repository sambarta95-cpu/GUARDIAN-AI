from datetime import datetime, timedelta, timezone
from aiogram import Bot
from aiogram.types import ChatPermissions
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from core.config import settings
from database.models import Member, PunishmentPolicy, Sanction, Warning

logger = structlog.get_logger()


def mute_permissions() -> ChatPermissions:
    return ChatPermissions(
        can_send_messages=False, can_send_audios=False, can_send_documents=False,
        can_send_photos=False, can_send_videos=False, can_send_video_notes=False,
        can_send_voice_notes=False, can_send_polls=False, can_send_other_messages=False,
        can_add_web_page_previews=False,
    )


def unmute_permissions() -> ChatPermissions:
    return ChatPermissions(
        can_send_messages=True, can_send_audios=True, can_send_documents=True,
        can_send_photos=True, can_send_videos=True, can_send_video_notes=True,
        can_send_voice_notes=True, can_send_polls=True, can_send_other_messages=True,
        can_add_web_page_previews=True,
    )


async def issue_warning_and_escalate(
    bot: Bot | None, db: AsyncSession, chat_id: int, user_id: int,
    reason: str, category_code: str = "MANUAL", issued_by: str = "ai",
) -> tuple[int, str]:
    member = await db.get(Member, user_id)
    if not member:
        member = Member(user_id=user_id, full_name=f"User {user_id}")
        db.add(member)

    db.add(Warning(user_id=user_id, category_code=category_code, reason=reason, issued_by=issued_by))
    await db.flush()

    warn_count = (await db.execute(select(func.count()).select_from(Warning).where(Warning.user_id == user_id, Warning.active.is_(True)))).scalar_one()
    member.warning_count = warn_count
    member.risk_score = min(1.0, round(member.risk_score + 0.15, 2))

    policy = await db.get(PunishmentPolicy, chat_id) or PunishmentPolicy(chat_id=chat_id)
    executed = "WARN"
    duration_min: int | None = None

    if warn_count == 1:
        executed = policy.warn_step_1_action
    elif warn_count == 2:
        executed, duration_min = policy.warn_step_2_action, policy.warn_step_2_minutes
    elif warn_count == 3:
        executed, duration_min = policy.warn_step_3_action, policy.warn_step_3_minutes
    elif warn_count >= policy.escalate_to_review_at:
        executed = "ADMIN_REVIEW"

    if executed in ("MUTE", "RESTRICT") and duration_min:
        until = datetime.now(timezone.utc) + timedelta(minutes=duration_min)
        db.add(Sanction(user_id=user_id, sanction_type=executed.lower(), reason=f"Escalation (Warning #{warn_count}): {reason}", duration_seconds=duration_min * 60, issued_by=issued_by, expires_at=until))
        if bot:
            try:
                await bot.restrict_chat_member(chat_id=chat_id, user_id=user_id, permissions=mute_permissions(), until_date=until)
            except Exception as exc:
                logger.warning("escalation_restrict_failed", user_id=user_id, error=str(exc))

    await db.commit()
    return warn_count, executed
