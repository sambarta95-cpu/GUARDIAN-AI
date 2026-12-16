import asyncio
from aiogram import F, Router
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from ai.providers.ollama import OllamaProvider
from ai.providers.whisper import LocalWhisperProvider
from core.config import settings
from moderation.audio.service import moderate_audio_file, route_unclassified_media_to_review
from moderation.media_utils import download_telegram_file, temp_media_dir
from moderation.video.service import moderate_video_file
from moderation.video.utils import extract_audio_track

router = Router(name="av_moderation_handlers")
ollama_provider = OllamaProvider()
whisper_provider = LocalWhisperProvider()
_av_semaphore = asyncio.Semaphore(1)


@router.message(F.chat.type.in_({"group", "supergroup"}), F.voice | F.audio)
async def on_group_voice_or_audio(message: Message, db: AsyncSession) -> None:
    if not message.from_user or message.from_user.is_bot:
        return
    media = message.voice or message.audio
    ctype = "voice" if message.voice else "audio"
    if not media:
        return
    if media.duration and media.duration > settings.max_audio_seconds:
        await route_unclassified_media_to_review(message.bot, message, db, ctype, "Audio exceeds duration limit.")
        return
    async with _av_semaphore:
        async with temp_media_dir() as tmp:
            raw = tmp / "in_audio"
            if not await download_telegram_file(message.bot, media.file_id, media.file_size, raw):
                await route_unclassified_media_to_review(message.bot, message, db, ctype, "Audio download failed/too large.")
                return
            wav = await extract_audio_track(raw, tmp / "audio.wav")
            if wav:
                await moderate_audio_file(message.bot, message, db, ollama_provider, whisper_provider, wav, ctype)


@router.message(F.chat.type.in_({"group", "supergroup"}), F.video | F.video_note)
async def on_group_video(message: Message, db: AsyncSession) -> None:
    if not message.from_user or message.from_user.is_bot:
        return
    media = message.video or message.video_note
    ctype = "video" if message.video else "video_note"
    if not media:
        return
    async with _av_semaphore:
        async with temp_media_dir() as tmp:
            raw = tmp / "in_video.mp4"
            if not await download_telegram_file(message.bot, media.file_id, media.file_size, raw):
                await route_unclassified_media_to_review(message.bot, message, db, ctype, "Video exceeds 20 MB limit.")
                return
            await moderate_video_file(message.bot, message, db, ollama_provider, whisper_provider, raw, tmp, ctype)
