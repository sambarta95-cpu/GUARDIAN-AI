from collections import defaultdict, deque
import re
import unicodedata

ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\ufeff]")
WHITESPACE_RE = re.compile(r"\s+")


def normalize_text(text: str) -> str:
    cleaned = unicodedata.normalize("NFKC", text)
    cleaned = ZERO_WIDTH_RE.sub("", cleaned)
    return WHITESPACE_RE.sub(" ", cleaned).strip()


class ContextBuffer:
    def __init__(self, max_messages: int = 8) -> None:
        self._buffers: dict[int, deque[str]] = defaultdict(lambda: deque(maxlen=max_messages))

    def get_context(self, chat_id: int) -> list[str]:
        return list(self._buffers[chat_id])

    def add_message(self, chat_id: int, author_label: str, text: str) -> None:
        snippet = normalize_text(text)[:200]
        if snippet:
            self._buffers[chat_id].append(f"{author_label}: {snippet}")


context_buffer = ContextBuffer()
