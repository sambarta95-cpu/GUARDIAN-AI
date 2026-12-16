from dataclasses import dataclass
from ai.base import TextModerationOutput
from database.models import ModerationCategory


@dataclass(frozen=True)
class ModerationDecision:
    content_id: str
    sender_id: int
    content_type: str
    detected_language: str
    category_code: str
    confidence: float
    severity: str
    explanation: str
    recommended_action: str
    final_action: str
    processing_ms: int


def decide_action(
    content_id: str,
    sender_id: int,
    content_type: str,
    ai_output: TextModerationOutput,
    category: ModerationCategory | None,
    processing_ms: int,
) -> ModerationDecision:
    if not ai_output.is_violation or ai_output.category_code == "NONE" or category is None or not category.enabled:
        return ModerationDecision(
            content_id=content_id, sender_id=sender_id, content_type=content_type,
            detected_language=ai_output.detected_language, category_code="NONE",
            confidence=ai_output.confidence, severity="none", explanation=ai_output.explanation,
            recommended_action="ALLOW", final_action="ALLOW", processing_ms=processing_ms,
        )

    recommended = category.punishment_action.upper()
    if recommended not in ("DELETE", "WARN", "RESTRICT", "ADMIN_REVIEW"):
        recommended = "WARN"

    if ai_output.confidence >= category.confidence_threshold:
        final_action = recommended
    elif ai_output.confidence >= category.review_threshold and category.human_review_enabled:
        final_action = "ADMIN_REVIEW"
    else:
        final_action = "ALLOW"

    return ModerationDecision(
        content_id=content_id, sender_id=sender_id, content_type=content_type,
        detected_language=ai_output.detected_language, category_code=category.code,
        confidence=ai_output.confidence, severity=ai_output.severity, explanation=ai_output.explanation,
        recommended_action=recommended, final_action=final_action, processing_ms=processing_ms,
    )
