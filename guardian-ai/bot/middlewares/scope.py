from typing import Any, Awaitable, Callable, Dict
from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from core.config import settings
from database.session import AsyncSessionLocal


class GroupScopeAndDBMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        chat, user = None, None
        if isinstance(event, Message):
            chat, user = event.chat, event.from_user
        elif isinstance(event, CallbackQuery) and event.message:
            chat, user = event.message.chat, event.from_user

        if chat is not None:
            if chat.type in ("group", "supergroup") and chat.id != settings.allowed_group_id:
                return None
            if chat.type == "private" and (user is None or user.id != settings.owner_user_id):
                return None

        async with AsyncSessionLocal() as session:
            data["db"] = session
            return await handler(event, data)
