import time
from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from ai.base import AIProvider, TextModerationOutput
from ai.prompts.moderation import build_text_moderation_prompts
from core.config import settings
from database.models import ModerationCategory, ModerationEvent, ReviewQueueItem
from moderation.decision_engine import ModerationDecision, decide_action
from moderation.text.normalizer import context_buffer, normalize_text

logger = structlog.get_logger()


def build_review_keyboard(review_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[
            InlineKeyboardButton(text="✅ Allow", callback_data=f"review:allow:{review_id}"),
            InlineKeyboardButton(text="🗑️ Delete Message", callback_data=f"review:delete:{review_id}"),
        ]]
    )


async def moderate_text_message(bot: Bot, message: Message, db: AsyncSession, provider: AIProvider) -> ModerationDecision | None:
    normalized = normalize_text(message.text or message.caption or "")
    if not normalized or not message.from_user:
        return None

    enabled_categories = (await db.execute(select(ModerationCategory).where(ModerationCategory.enabled.is_(True)))).scalars().all()
    if not enabled_categories:
        return None

    cat_map = {c.code: c for c in enabled_categories}
    sys_prompt, user_prompt = build_text_moderation_prompts(normalized, context_buffer.get_context(message.chat.id), list(enabled_categories))

    start_ts = time.perf_counter()
    try:
        ai_output = await provider.classify_text(sys_prompt, user_prompt)
    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - start_ts) * 1000)
        logger.warning("text_ai_inference_failed", error=str(exc))
        ai_output = TextModerationOutput(is_violation=False, category_code="NONE", detected_language="unknown", confidence=0.0, severity="none", explanation=f"Local AI unavailable: {type(exc).__name__}")
        return decide_action(f"msg:{message.message_id}", message.from_user.id, "text", ai_output, None, elapsed_ms)

    elapsed_ms = int((time.perf_counter() - start_ts) * 1000)
    decision = decide_action(f"msg:{message.message_id}", message.from_user.id, "text", ai_output, cat_map.get(ai_output.category_code), elapsed_ms)

    if decision.final_action == "ALLOW":
        context_buffer.add_message(message.chat.id, message.from_user.full_name, normalized)
        return decision

    event = ModerationEvent(
        content_id=decision.content_id, sender_id=decision.sender_id, content_type=decision.content_type,
        detected_language=decision.detected_language, category_code=decision.category_code,
        confidence=decision.confidence, severity=decision.severity, explanation=decision.explanation,
        recommended_action=decision.recommended_action, final_action=decision.final_action,
        processing_ms=decision.processing_ms, content_preview=normalized[:280],
    )
    db.add(event)
    await db.flush()

    if decision.final_action == "ADMIN_REVIEW":
        review = ReviewQueueItem(moderation_event_id=event.id, chat_id=message.chat.id, message_id=message.message_id, status="pending")
        db.add(review)
        await db.commit()
        try:
            await bot.send_message(
                chat_id=settings.owner_user_id,
                text=f"🧐 <b>Admin Review Needed (#{review.id})</b>\n• User: <code>{message.from_user.id}</code>\n• Category: <b>{decision.category_code}</b> ({decision.confidence:.0%})\n• Reason: {decision.explanation}",
                reply_markup=build_review_keyboard(review.id),
            )
        except Exception:
            pass
        return decision

    await db.commit()
    if decision.final_action in ("DELETE", "WARN", "RESTRICT"):
        try:
            await message.delete()
        except Exception:
            pass
    if decision.final_action == "WARN":
        await bot.send_message(chat_id=message.chat.id, text=f"⚠️ <a href=\"tg://user?id={message.from_user.id}\">{message.from_user.full_name}</a>, your message was removed (Category {decision.category_code}).")
    return decision
