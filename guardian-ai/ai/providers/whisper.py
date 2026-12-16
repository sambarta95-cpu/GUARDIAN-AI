import asyncio
from pathlib import Path
import structlog

from core.config import settings

logger = structlog.get_logger()


class LocalWhisperProvider:
    def __init__(self, model_name: str | None = None) -> None:
        self.model_name = model_name or settings.stt_model

    def _transcribe_sync(self, audio_path: Path) -> str | None:
        try:
            import mlx_whisper  # type: ignore

            result = mlx_whisper.transcribe(str(audio_path), path_or_hf_repo=self.model_name)
            return (result.get("text") or "").strip()
        except ImportError:
            pass
        except Exception as exc:
            logger.warning("mlx_whisper_failed", error=str(exc))

        try:
            from faster_whisper import WhisperModel  # type: ignore

            model = WhisperModel("small", device="cpu", compute_type="int8")
            segments, _ = model.transcribe(str(audio_path))
            return " ".join(seg.text.strip() for seg in segments).strip()
        except ImportError:
            logger.info("no_local_stt_installed")
            return None
        except Exception as exc:
            logger.warning("faster_whisper_failed", error=str(exc))
            return None

    async def transcribe(self, audio_path: Path, timeout_seconds: int = 45) -> str | None:
        try:
            return await asyncio.wait_for(asyncio.to_thread(self._transcribe_sync, audio_path), timeout=timeout_seconds)
        except asyncio.TimeoutError:
            logger.warning("stt_timeout", audio_path=str(audio_path))
            return None
