from collections import defaultdict, deque
from dataclasses import dataclass
import json
import re
import time
from urllib.parse import urlparse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from database.models import AntiSpamConfig

URL_RE = re.compile(r"(https?://\S+|t\.me/\S+|www\.\S+)", re.IGNORECASE)


@dataclass(frozen=True)
class AntiSpamResult:
    triggered: bool
    module: str = ""
    action: str = "ALLOW"
    reason: str = ""


class AntiSpamEngine:
    def __init__(self) -> None:
        self._user_msgs: dict[int, deque[float]] = defaultdict(deque)
        self._user_hashes: dict[int, deque[tuple[float, str]]] = defaultdict(deque)
        self._join_times: deque[float] = deque()

    def _extract_domains(self, text: str) -> list[str]:
        domains: list[str] = []
        for match in URL_RE.findall(text):
            url = match if match.startswith("http") else f"https://{match}"
            host = (urlparse(url).hostname or "").lower().removeprefix("www.")
            if host:
                domains.append(host)
        return domains

    async def check_message(self, db: AsyncSession, user_id: int, text: str, is_forwarded: bool = False) -> AntiSpamResult:
        configs = {c.module_name: c for c in (await db.execute(select(AntiSpamConfig))).scalars().all()}
        now = time.monotonic()

        flood = configs.get("flood")
        if flood and flood.enabled:
            params = json.loads(flood.threshold_json or "{}")
            max_msgs, window = int(params.get("max_messages", 6)), int(params.get("window_seconds", 10))
            q = self._user_msgs[user_id]
            q.append(now)
            while q and now - q[0] > window:
                q.popleft()
            if len(q) > max_msgs:
                return AntiSpamResult(True, "flood", flood.action, f"Flooding ({len(q)} msgs in {window}s).")

        fwd = configs.get("forwards")
        if fwd and fwd.enabled and is_forwarded:
            return AntiSpamResult(True, "forwards", fwd.action, "Forwarded messages are blocked.")

        links = configs.get("links")
        if links and links.enabled and text:
            params = json.loads(links.threshold_json or "{}")
            if params.get("block_all_external", False):
                allowed = {d.lower() for d in json.loads(links.whitelist_json or "[]")}
                for domain in self._extract_domains(text):
                    if not any(domain == a or domain.endswith(f".{a}") for a in allowed):
                        return AntiSpamResult(True, "links", links.action, f"Blocked external link: {domain}")

        dups = configs.get("duplicates")
        if dups and dups.enabled and len(text.strip()) >= 8:
            params = json.loads(dups.threshold_json or "{}")
            max_repeats, window = int(params.get("max_repeats", 3)), int(params.get("window_seconds", 60))
            norm = text.strip().lower()
            hq = self._user_hashes[user_id]
            hq.append((now, norm))
            while hq and now - hq[0][0] > window:
                hq.popleft()
            if sum(1 for _, c in hq if c == norm) >= max_repeats:
                return AntiSpamResult(True, "duplicates", dups.action, "Repeated identical message.")

        return AntiSpamResult(triggered=False)


antispam_engine = AntiSpamEngine()
