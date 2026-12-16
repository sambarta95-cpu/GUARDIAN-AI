import asyncio
import json
from pathlib import Path
import shutil


async def probe_media_duration(media_path: Path) -> float | None:
    if shutil.which("ffprobe") is None:
        return None
    proc = await asyncio.create_subprocess_exec(
        "ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(media_path),
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=10)
        return float(json.loads(stdout.decode("utf-8"))["format"]["duration"])
    except Exception:
        return None


async def extract_video_keyframes(video_path: Path, out_dir: Path, duration_seconds: float, num_frames: int = 4) -> list[Path]:
    if shutil.which("ffmpeg") is None:
        return []
    fps = max(num_frames / max(duration_seconds, 1.0), 0.1)
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", "-y", "-i", str(video_path), "-vf", f"fps={fps:.3f},scale='min(1024,iw)':-1",
        "-vframes", str(num_frames), str(out_dir / "vframe_%02d.png"),
        stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        await asyncio.wait_for(proc.wait(), timeout=20)
    except asyncio.TimeoutError:
        proc.kill()
        return []
    return sorted(out_dir.glob("vframe_*.png"))


async def extract_audio_track(media_path: Path, out_wav: Path) -> Path | None:
    if shutil.which("ffmpeg") is None:
        return None
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", "-y", "-i", str(media_path), "-vn", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1", str(out_wav),
        stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        await asyncio.wait_for(proc.wait(), timeout=15)
    except asyncio.TimeoutError:
        proc.kill()
        return None
    return out_wav if out_wav.exists() and out_wav.stat().st_size > 1024 else None
