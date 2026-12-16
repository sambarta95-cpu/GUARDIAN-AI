from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import ModerationCategory, ModerationEvent, ReviewQueueItem

router = Router(name="moderation_commands")


@router.message(Command("categories"))
async def cmd_categories(message: Message, db: AsyncSession) -> None:
    cats = (await db.execute(select(ModerationCategory).order_by(ModerationCategory.code))).scalars().all()
    lines = [f"<b>{c.code}</b>: {'✅' if c.enabled else '❌'} {c.name} (<i>{c.punishment_action}</i>)" for c in cats]
    await message.answer("🛡️ <b>Moderation Categories</b>\n" + "\n".join(lines))


@router.message(Command("modlog"))
async def cmd_modlog(message: Message, db: AsyncSession) -> None:
    events = (await db.execute(select(ModerationEvent).order_by(desc(ModerationEvent.id)).limit(5))).scalars().all()
    if not events:
        await message.answer("📋 No moderation events recorded yet.")
        return
    lines = [f"• <b>#{e.id}</b> [{e.final_action}] Cat {e.category_code} ({e.confidence:.0%})" for e in events]
    await message.answer("📋 <b>Recent Moderation Log</b>\n" + "\n".join(lines))


@router.message(Command("review"))
async def cmd_review(message: Message, db: AsyncSession) -> None:
    pending = (await db.execute(select(ReviewQueueItem).where(ReviewQueueItem.status == "pending").order_by(desc(ReviewQueueItem.id)).limit(5))).scalars().all()
    if not pending:
        await message.answer("✅ Review queue is empty.")
        return
    lines = [f"• Review <b>#{r.id}</b> — Event #{r.moderation_event_id}" for r in pending]
    await message.answer("🧐 <b>Pending Admin Reviews</b>\n" + "\n".join(lines))
