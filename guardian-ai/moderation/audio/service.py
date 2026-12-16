from pathlib import Path
import time
from aiogram import Bot
from aiogram.types import Message
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ai.base import AIProvider
from ai.prompts.moderation import build_text_moderation_prompts
from ai.providers.whisper import LocalWhisperProvider
from core.config import settings
from database.models import ModerationCategory, ModerationEvent, ReviewQueueItem
from moderation.decision_engine import ModerationDecision, decide_action
from moderation.text.normalizer import normalize_text
from moderation.text.service import build_review_keyboard


async def route_unclassified_media_to_review(bot: Bot, message: Message, db: AsyncSession, content_type: str, reason: str) -> ModerationDecision:
    sender_id = message.from_user.id if message.from_user else 0
    decision = ModerationDecision(
        content_id=f"{content_type}:{message.message_id}", sender_id=sender_id, content_type=content_type,
        detected_language="unknown", category_code="NONE", confidence=0.0, severity="low",
        explanation=reason, recommended_action="ADMIN_REVIEW", final_action="ADMIN_REVIEW", processing_ms=0,
    )
    event = ModerationEvent(
        content_id=decision.content_id, sender_id=sender_id, content_type=content_type,
        explanation=reason, recommended_action="ADMIN_REVIEW", final_action="ADMIN_REVIEW",
        content_preview=f"[{content_type}] {reason}",
    )
    db.add(event)
    await db.flush()
    review = ReviewQueueItem(moderation_event_id=event.id, chat_id=message.chat.id, message_id=message.message_id, status="pending")
    db.add(review)
    await db.commit()
    try:
        await bot.send_message(chat_id=settings.owner_user_id, text=f"🧐 <b>Audio/Video Review (#{review.id})</b>\n{reason}", reply_markup=build_review_keyboard(review.id))
    except Exception:
        pass
    return decision


async def moderate_audio_file(
    bot: Bot, message: Message, db: AsyncSession, ai_provider: AIProvider,
    whisper_provider: LocalWhisperProvider, wav_path: Path, content_type: str = "voice",
) -> ModerationDecision | None:
    if not message.from_user:
        return None
    start_ts = time.perf_counter()
    transcript = await whisper_provider.transcribe(wav_path)
    if transcript is None:
        return await route_unclassified_media_to_review(bot, message, db, content_type, "Local speech transcription unavailable.")

    cleaned = normalize_text(transcript)
    if not cleaned:
        return None
    enabled_categories = (await db.execute(select(ModerationCategory).where(ModerationCategory.enabled.is_(True)))).scalars().all()
    if not enabled_categories:
        return None

    cat_map = {c.code: c for c in enabled_categories}
    sys_prompt, user_prompt = build_text_moderation_prompts(cleaned, [], list(enabled_categories))
    try:
        ai_out = await ai_provider.classify_text(sys_prompt, user_prompt)
    except Exception as exc:
        return await route_unclassified_media_to_review(bot, message, db, content_type, f"Transcript classification failed: {type(exc).__name__}")

    elapsed_ms = int((time.perf_counter() - start_ts) * 1000)
    decision = decide_action(f"{content_type}:{message.message_id}", message.from_user.id, content_type, ai_out, cat_map.get(ai_out.category_code), elapsed_ms)
    if decision.final_action == "ALLOW":
        return decision

    event = ModerationEvent(
        content_id=decision.content_id, sender_id=decision.sender_id, content_type=decision.content_type,
        detected_language=decision.detected_language, category_code=decision.category_code,
        confidence=decision.confidence, severity=decision.severity, explanation=decision.explanation,
        recommended_action=decision.recommended_action, final_action=decision.final_action,
        processing_ms=decision.processing_ms, content_preview=f"[{content_type}] {cleaned[:240]}",
    )
    db.add(event)
    await db.commit()
    if decision.final_action in ("DELETE", "WARN", "RESTRICT"):
        try:
            await message.delete()
        except Exception:
            pass
    return decision
