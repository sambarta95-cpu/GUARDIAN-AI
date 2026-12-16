from abc import ABC, abstractmethod
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, Field

CategoryCode = Literal[
    "NONE", "A", "B", "C", "D", "E", "F", "G", "H",
    "I", "J", "K", "L", "M", "N", "O", "P",
]
SeverityLevel = Literal["none", "low", "medium", "high", "critical"]


class TextModerationOutput(BaseModel):
    is_violation: bool = Field(description="True if the content violates an enabled category.")
    category_code: CategoryCode = Field(description="Single most relevant category code A-P, or NONE.")
    detected_language: str = Field(description="Language or script, e.g., English, Hindi, Bengali, Hinglish, Visual.")
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence score between 0.0 and 1.0.")
    severity: SeverityLevel = Field(description="Severity of the violation.")
    explanation: str = Field(description="Brief, neutral 1-sentence reason for the classification.")


class AIProvider(ABC):
    @abstractmethod
    async def health_check(self) -> bool: ...

    @abstractmethod
    async def classify_text(self, system_prompt: str, user_prompt: str) -> TextModerationOutput: ...

    @abstractmethod
    async def classify_image(self, system_prompt: str, user_prompt: str, image_path: Path) -> TextModerationOutput: ...
