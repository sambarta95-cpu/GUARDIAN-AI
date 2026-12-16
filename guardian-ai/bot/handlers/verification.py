from aiogram import F, Router
from aiogram.filters import ChatMemberUpdatedFilter, JOIN_TRANSITION
from aiogram.types import CallbackQuery, ChatMemberUpdated
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from database.models import VerificationConfig
from verification.service import apply_failed_action, evaluate_verification_attempt, start_verification, verified_permissions

router = Router(name="verification_handlers")


@router.chat_member(ChatMemberUpdatedFilter(member_status_changed=JOIN_TRANSITION))
async def on_member_join(event: ChatMemberUpdated, db: AsyncSession) -> None:
    if event.chat.id != settings.allowed_group_id or event.new_chat_member.user.is_bot:
        return
    u = event.new_chat_member.user
    await start_verification(event.bot, db, event.chat.id, u.id, u.username, u.full_name)


@router.callback_query(F.data.startswith("verify:"))
async def on_verification_callback(callback: CallbackQuery, db: AsyncSession) -> None:
    parts = (callback.data or "").split(":")
    if len(parts) != 4:
        return
    outcome, session = await evaluate_verification_attempt(db, int(parts[1]), callback.from_user.id, parts[3])
    if outcome == "forbidden":
        await callback.answer("⛔ Not your verification challenge.", show_alert=True)
    elif outcome == "passed" and session:
        cfg = await db.get(VerificationConfig, session.chat_id)
        if cfg:
            await callback.bot.restrict_chat_member(session.chat_id, session.user_id, verified_permissions(cfg))
        await callback.answer("✅ Verified!", show_alert=True)
        if callback.message:
            await callback.message.delete()
    elif outcome == "retry" and session:
        await callback.answer(f"❌ Try again ({session.max_attempts - session.attempts} left).", show_alert=True)
    elif outcome in ("failed", "expired") and session:
        cfg = await db.get(VerificationConfig, session.chat_id)
        await callback.answer("❌ Verification failed.", show_alert=True)
        if callback.message:
            try:
                await callback.message.delete()
            except Exception:
                pass
        await apply_failed_action(callback.bot, session.chat_id, session.user_id, cfg.failed_action if cfg else "kick", outcome)
