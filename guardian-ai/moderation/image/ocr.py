import asyncio
from pathlib import Path
import shutil
import pytesseract
from PIL import Image

from moderation.text.normalizer import normalize_text


def _run_ocr_sync(image_path: Path, languages: str) -> str:
    if shutil.which("tesseract") is None:
        return ""
    try:
        with Image.open(image_path) as img:
            return normalize_text(pytesseract.image_to_string(img, lang=languages))[:1000]
    except Exception:
        return ""


async def extract_ocr_text(image_path: Path, languages: str = "eng+hin+ben") -> str:
    return await asyncio.to_thread(_run_ocr_sync, image_path, languages)
