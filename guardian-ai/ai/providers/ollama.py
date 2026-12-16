import base64
from pathlib import Path
import httpx
import structlog

from ai.base import AIProvider, TextModerationOutput
from core.config import settings

logger = structlog.get_logger()


class OllamaProvider(AIProvider):
    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        vision_model: str | None = None,
        timeout_seconds: int | None = None,
    ) -> None:
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.model = model or settings.ollama_text_model
        self.vision_model = vision_model or settings.ollama_vision_model
        self.timeout = timeout_seconds or settings.ai_timeout_seconds

    async def health_check(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=3.0) as client:
                resp = await client.get(f"{self.base_url}/api/tags")
                return resp.status_code == 200
        except Exception:
            return False

    async def classify_text(self, system_prompt: str, user_prompt: str) -> TextModerationOutput:
        payload = {
            "model": self.model,
            "stream": False,
            "keep_alive": settings.ollama_keep_alive,
            "format": TextModerationOutput.model_json_schema(),
            "options": {"temperature": 0},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(f"{self.base_url}/api/chat", json=payload)
            response.raise_for_status()
            data = response.json()

        return TextModerationOutput.model_validate_json(data.get("message", {}).get("content", ""))

    async def classify_image(self, system_prompt: str, user_prompt: str, image_path: Path) -> TextModerationOutput:
        encoded = base64.b64encode(image_path.read_bytes()).decode("ascii")
        payload = {
            "model": self.vision_model,
            "stream": False,
            "keep_alive": settings.ollama_keep_alive,
            "format": TextModerationOutput.model_json_schema(),
            "options": {"temperature": 0},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt, "images": [encoded]},
            ],
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(f"{self.base_url}/api/chat", json=payload)
            response.raise_for_status()
            data = response.json()

        return TextModerationOutput.model_validate_json(data.get("message", {}).get("content", ""))
