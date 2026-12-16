from pathlib import Path
import time
from aiogram import Bot
from aiogram.types import Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ai.base import AIProvider, TextModerationOutput
from ai.prompts.moderation import build_image_moderation_prompts
from core.config import settings
from database.models import ModerationCategory, ModerationEvent, ReviewQueueItem
from moderation.decision_engine import ModerationDecision, decide_action
from moderation.image.explicit import check_explicit_image
from moderation.image.ocr import extract_ocr_text
from moderation.text.normalizer import normalize_text
from moderation.text.service import build_review_keyboard


async def moderate_image_frames(
    bot: Bot, message: Message, db: AsyncSession, provider: AIProvider, frame_paths: list[Path], content_type: str
) -> ModerationDecision | None:
    if not frame_paths or not message.from_user:
        return None

    enabled_categories = (await db.execute(select(ModerationCategory).where(ModerationCategory.enabled.is_(True)))).scalars().all()
    if not enabled_categories:
        return None

    cat_map = {c.code: c for c in enabled_categories}
    caption = normalize_text(message.caption or "")
    start_ts = time.perf_counter()
    final_decision: ModerationDecision | None = None

    for frame in frame_paths:
        if "A" in cat_map:
            is_explicit, score, label = await check_explicit_image(frame)
            if is_explicit:
                elapsed_ms = int((time.perf_counter() - start_ts) * 1000)
                ai_out = TextModerationOutput(is_violation=True, category_code="A", detected_language="Visual", confidence=score, severity="critical", explanation=f"Explicit content ({label}).")
                final_decision = decide_action(f"{content_type}:{message.message_id}", message.from_user.id, content_type, ai_out, cat_map["A"], elapsed_ms)
                break

        ocr_text = await extract_ocr_text(frame)
        sys_prompt, user_prompt = build_image_moderation_prompts(caption, ocr_text, content_type, list(enabled_categories))
        try:
            ai_out = await provider.classify_image(sys_prompt, user_prompt, frame)
        except Exception:
            continue

        elapsed_ms = int((time.perf_counter() - start_ts) * 1000)
        final_decision = decide_action(f"{content_type}:{message.message_id}", message.from_user.id, content_type, ai_out, cat_map.get(ai_out.category_code), elapsed_ms)
        if final_decision.final_action != "ALLOW":
            break

    if not final_decision or final_decision.final_action == "ALLOW":
        return final_decision

    event = ModerationEvent(
        content_id=final_decision.content_id, sender_id=final_decision.sender_id, content_type=final_decision.content_type,
        detected_language=final_decision.detected_language, category_code=final_decision.category_code,
        confidence=final_decision.confidence, severity=final_decision.severity, explanation=final_decision.explanation,
        recommended_action=final_decision.recommended_action, final_action=final_decision.final_action,
        processing_ms=final_decision.processing_ms, content_preview=f"[{content_type}] {caption[:200]}",
    )
    db.add(event)
    await db.flush()

    if final_decision.final_action == "ADMIN_REVIEW":
        review = ReviewQueueItem(moderation_event_id=event.id, chat_id=message.chat.id, message_id=message.message_id, status="pending")
        db.add(review)
        await db.commit()
        try:
            await bot.send_message(chat_id=settings.owner_user_id, text=f"🧐 <b>Media Review Needed (#{review.id})</b> ({content_type})", reply_markup=build_review_keyboard(review.id))
        except Exception:
            pass
        return final_decision

    await db.commit()
    if final_decision.final_action in ("DELETE", "WARN", "RESTRICT"):
        try:
            await message.delete()
        except Exception:
            pass
    return final_decision
