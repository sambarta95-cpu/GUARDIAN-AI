import asyncio
from datetime import datetime, timedelta, timezone
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from core.config import settings
from database.models import AuditLog, GroupConfig, ModerationEvent
from database.session import AsyncSessionLocal

logger = structlog.get_logger()


async def run_retention_cleanup(db: AsyncSession) -> tuple[int, int]:
    group = await db.get(GroupConfig, settings.allowed_group_id)
    retention_days = group.retention_days if group and group.retention_days > 0 else 30
    cutoff = datetime.now(timezone.utc) - timedelta(days=retention_days)

    res_events = await db.execute(delete(ModerationEvent).where(ModerationEvent.created_at < cutoff))
    res_audits = await db.execute(delete(AuditLog).where(AuditLog.created_at < cutoff))
    await db.commit()

    deleted_events = res_events.rowcount or 0
    deleted_audits = res_audits.rowcount or 0
    if deleted_events or deleted_audits:
        logger.info("retention_cleanup_completed", deleted_events=deleted_events, deleted_audits=deleted_audits)
    return deleted_events, deleted_audits


async def retention_background_loop(interval_hours: int = 12) -> None:
    while True:
        try:
            async with AsyncSessionLocal() as db:
                await run_retention_cleanup(db)
        except Exception as exc:
            logger.error("retention_loop_error", error=str(exc))
        await asyncio.sleep(interval_hours * 3600)
