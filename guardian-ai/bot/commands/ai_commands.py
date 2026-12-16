from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message
from sqlalchemy.ext.asyncio import AsyncSession

from ai.assistant.service import answer_public_question
from ai.conversational_admin.service import cancel_confirmation, confirm_and_execute, create_pending_confirmation, parse_admin_request
from ai.conversational_admin.tools import execute_whitelisted_tool
from bot.commands.members import _is_admin

router = Router(name="ai_commands")


@router.message(Command("aihelp"))
async def cmd_aihelp(message: Message) -> None:
    await message.answer("🤖 /ask <question> (public) | /ai <instruction> (admins only)")


@router.message(Command("ask"))
async def cmd_ask(message: Message, db: AsyncSession) -> None:
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        await message.answer("Usage: /ask <question>")
        return
    await message.answer(await answer_public_question(db, parts[1].strip()))


@router.message(Command("ai"))
async def cmd_admin_ai(message: Message, db: AsyncSession) -> None:
    if not await _is_admin(message) or not message.from_user:
        await message.answer("⛔ Admin permission required.")
        return
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        await message.answer("Usage: /ai <instruction>")
        return
    try:
        proposal = await parse_admin_request(parts[1].strip())
    except Exception:
        await message.answer("⚠️ Local AI unavailable.")
        return
    if not proposal.requires_confirmation:
        await message.answer(await execute_whitelisted_tool(db, message.from_user.id, proposal))
        return
    token = create_pending_confirmation(message.from_user.id, proposal)
    kb = InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="✅ Confirm", callback_data=f"convai:confirm:{token}"),
        InlineKeyboardButton(text="❌ Cancel", callback_data=f"convai:cancel:{token}"),
    ]])
    await message.answer(f"🧠 <b>Proposed Change</b>\n{proposal.explanation}\nParams: <code>{proposal.arguments}</code>", reply_markup=kb)


@router.callback_query(F.data.startswith("convai:"))
async def on_convai_callback(callback: CallbackQuery, db: AsyncSession) -> None:
    parts = (callback.data or "").split(":")
    if len(parts) != 3:
        return
    _, action, token = parts
    ok, text = await confirm_and_execute(db, token, callback.from_user.id) if action == "confirm" else cancel_confirmation(token, callback.from_user.id)
    await callback.answer(text[:180], show_alert=not ok)
    if ok and callback.message:
        await callback.message.edit_text(text)
