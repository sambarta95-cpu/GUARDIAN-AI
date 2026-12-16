from datetime import datetime, timezone
from aiogram import F, Router
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from ai.providers.ollama import OllamaProvider
from core.config import settings
from database.models import ReviewQueueItem
from moderation.text.service import moderate_text_message

router = Router(name="text_moderation_handlers")
ollama_provider = OllamaProvider()


@router.message(F.chat.type.in_({"group", "supergroup"}), F.text, ~F.text.startswith("/"))
async def on_group_text_message(message: Message, db: AsyncSession) -> None:
    if message.from_user and not message.from_user.is_bot:
        await moderate_text_message(message.bot, message, db, ollama_provider)


@router.callback_query(F.data.startswith("review:"))
async def on_review_decision(callback: CallbackQuery, db: AsyncSession) -> None:
    if callback.from_user.id != settings.owner_user_id:
        await callback.answer("⛔ Admin only.", show_alert=True)
        return
    _, action, review_id_str = (callback.data or "").split(":")
    review = await db.get(ReviewQueueItem, int(review_id_str))
    if not review or review.status != "pending":
        await callback.answer("Already resolved.", show_alert=True)
        return
    review.assigned_admin_id = callback.from_user.id
    review.resolved_at = datetime.now(timezone.utc)
    if action == "delete":
        review.status = "enforced_delete"
        try:
            await callback.bot.delete_message(review.chat_id, review.message_id)
        except Exception:
            pass
    else:
        review.status = "approved_allow"
    await db.commit()
    await callback.answer("✅ Resolved.")
    if callback.message:
        await callback.message.edit_reply_markup(reply_markup=None)
