from aiogram import F, Router
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from ai.providers.ollama import OllamaProvider
from moderation.image.service import moderate_image_frames
from moderation.media_utils import convert_to_png, download_telegram_file, extract_representative_frames, temp_media_dir

router = Router(name="media_moderation_handlers")
ollama_provider = OllamaProvider()


@router.message(F.chat.type.in_({"group", "supergroup"}), F.photo)
async def on_group_photo(message: Message, db: AsyncSession) -> None:
    if not message.from_user or message.from_user.is_bot or not message.photo:
        return
    photo = message.photo[-1]
    async with temp_media_dir() as tmp:
        raw = tmp / "photo.jpg"
        if await download_telegram_file(message.bot, photo.file_id, photo.file_size, raw):
            await moderate_image_frames(message.bot, message, db, ollama_provider, [convert_to_png(raw, tmp / "p.png")], "photo")


@router.message(F.chat.type.in_({"group", "supergroup"}), F.sticker)
async def on_group_sticker(message: Message, db: AsyncSession) -> None:
    if not message.from_user or message.from_user.is_bot or not message.sticker:
        return
    s = message.sticker
    async with temp_media_dir() as tmp:
        if s.is_video:
            raw = tmp / "s.webm"
            if await download_telegram_file(message.bot, s.file_id, s.file_size, raw):
                await moderate_image_frames(message.bot, message, db, ollama_provider, await extract_representative_frames(raw, tmp, 2), "video_sticker")
        elif s.is_animated and s.thumbnail:
            raw = tmp / "t.webp"
            if await download_telegram_file(message.bot, s.thumbnail.file_id, s.thumbnail.file_size, raw):
                await moderate_image_frames(message.bot, message, db, ollama_provider, [convert_to_png(raw, tmp / "t.png")], "animated_sticker")
        elif not s.is_animated:
            raw = tmp / "s.webp"
            if await download_telegram_file(message.bot, s.file_id, s.file_size, raw):
                await moderate_image_frames(message.bot, message, db, ollama_provider, [convert_to_png(raw, tmp / "s.png")], "sticker")


@router.message(F.chat.type.in_({"group", "supergroup"}), F.animation)
async def on_group_gif(message: Message, db: AsyncSession) -> None:
    if not message.from_user or message.from_user.is_bot or not message.animation:
        return
    async with temp_media_dir() as tmp:
        raw = tmp / "a.mp4"
        if await download_telegram_file(message.bot, message.animation.file_id, message.animation.file_size, raw):
            await moderate_image_frames(message.bot, message, db, ollama_provider, await extract_representative_frames(raw, tmp, 3), "gif")
