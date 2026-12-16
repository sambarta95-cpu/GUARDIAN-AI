import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
import shutil
import tempfile
from typing import AsyncGenerator
from aiogram import Bot
from PIL import Image
import structlog

from core.config import settings

logger = structlog.get_logger()


@asynccontextmanager
async def temp_media_dir() -> AsyncGenerator[Path, None]:
    tmp = Path(tempfile.mkdtemp(prefix="guardian_media_"))
    try:
        yield tmp
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


async def download_telegram_file(bot: Bot, file_id: str, file_size: int | None, dest_path: Path) -> bool:
    if file_size and file_size > settings.max_media_bytes:
        return False
    try:
        tg_file = await asyncio.wait_for(bot.get_file(file_id), timeout=settings.media_download_timeout_seconds)
        if not tg_file.file_path:
            return False
        await asyncio.wait_for(bot.download_file(tg_file.file_path, destination=dest_path), timeout=settings.media_download_timeout_seconds)
        return dest_path.exists() and dest_path.stat().st_size <= settings.max_media_bytes
    except Exception as exc:
        logger.warning("media_download_failed", file_id=file_id, error=str(exc))
        return False


def convert_to_png(src_path: Path, dest_path: Path, max_dim: int = 1024) -> Path:
    with Image.open(src_path) as img:
        img = img.convert("RGB")
        img.thumbnail((max_dim, max_dim))
        img.save(dest_path, format="PNG")
    return dest_path


async def extract_representative_frames(media_path: Path, out_dir: Path, max_frames: int = 3) -> list[Path]:
    if shutil.which("ffmpeg") is None:
        return []
    pattern = str(out_dir / "frame_%02d.png")
    cmd = ["ffmpeg", "-y", "-i", str(media_path), "-vf", "fps=1,scale='min(1024,iw)':-1", "-vframes", str(max_frames), pattern]
    proc = await asyncio.create_subprocess_exec(*cmd, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
    try:
        await asyncio.wait_for(proc.wait(), timeout=15)
    except asyncio.TimeoutError:
        proc.kill()
        return []
    return sorted(out_dir.glob("frame_*.png"))
