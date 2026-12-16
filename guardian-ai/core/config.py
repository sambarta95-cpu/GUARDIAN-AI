from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    bot_token: str
    allowed_group_id: int
    owner_user_id: int
    database_url: str = "sqlite+aiosqlite:///./data/guardian.db"

    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_text_model: str = "qwen3:8b"
    ollama_vision_model: str = "gemma3:4b"
    ollama_keep_alive: str = "5m"
    ai_timeout_seconds: int = 30

    max_media_mb: int = 18
    media_download_timeout_seconds: int = 15
    max_video_seconds: int = 90
    max_audio_seconds: int = 120
    video_sample_frames: int = 4
    stt_model: str = "mlx-community/whisper-small-mlx"

    log_level: str = "INFO"

    @property
    def data_dir(self) -> Path:
        path = Path("./data")
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def max_media_bytes(self) -> int:
        # Respect Telegram Bot API's 20 MB download cap
        return min(self.max_media_mb, 20) * 1024 * 1024


settings = Settings()
