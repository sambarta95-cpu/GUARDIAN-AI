from pathlib import Path
from aiogram import Bot
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from ai.base import AIProvider
from ai.providers.whisper import LocalWhisperProvider
from core.config import settings
from moderation.audio.service import moderate_audio_file, route_unclassified_media_to_review
from moderation.decision_engine import ModerationDecision
from moderation.image.service import moderate_image_frames
from moderation.video.utils import extract_audio_track, extract_video_keyframes, probe_media_duration


async def moderate_video_file(
    bot: Bot, message: Message, db: AsyncSession, ai_provider: AIProvider,
    whisper_provider: LocalWhisperProvider, video_path: Path, work_dir: Path, content_type: str = "video",
) -> ModerationDecision | None:
    duration = await probe_media_duration(video_path)
    if duration is not None and duration > settings.max_video_seconds:
        return await route_unclassified_media_to_review(bot, message, db, content_type, f"Video duration ({int(duration)}s) exceeds limit.")

    frames = await extract_video_keyframes(video_path, work_dir, duration or 10.0, settings.video_sample_frames)
    if frames:
        visual_decision = await moderate_image_frames(bot, message, db, ai_provider, frames, content_type)
        if visual_decision and visual_decision.final_action != "ALLOW":
            return visual_decision

    wav_path = await extract_audio_track(video_path, work_dir / "video_audio.wav")
    if wav_path:
        return await moderate_audio_file(bot, message, db, ai_provider, whisper_provider, wav_path, f"{content_type}_audio")
    return None
