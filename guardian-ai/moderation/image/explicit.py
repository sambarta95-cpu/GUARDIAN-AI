import asyncio
from pathlib import Path

EXPLICIT_LABELS = {"FEMALE_GENITALIA_EXPOSED", "MALE_GENITALIA_EXPOSED", "FEMALE_BREAST_EXPOSED", "ANUS_EXPOSED", "BUTTOCKS_EXPOSED"}
_detector = None


def _get_detector():
    global _detector
    if _detector is None:
        try:
            from nudenet import NudeDetector
            _detector = NudeDetector()
        except Exception:
            _detector = False
    return _detector if _detector is not False else None


def _detect_sync(image_path: Path) -> tuple[bool, float, str]:
    detector = _get_detector()
    if detector is None:
        return False, 0.0, ""
    try:
        highest_score, highest_label = 0.0, ""
        for item in detector.detect(str(image_path)):
            label, score = item.get("class", ""), float(item.get("score", 0.0))
            if label in EXPLICIT_LABELS and score > highest_score:
                highest_score, highest_label = score, label
        return highest_score >= 0.60, highest_score, highest_label
    except Exception:
        return False, 0.0, ""


async def check_explicit_image(image_path: Path) -> tuple[bool, float, str]:
    return await asyncio.to_thread(_detect_sync, image_path)
