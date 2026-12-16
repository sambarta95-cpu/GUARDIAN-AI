from datetime import datetime, timezone
from sqlalchemy import BigInteger, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from database.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ModerationEvent(Base):
    __tablename__ = "moderation_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    content_id: Mapped[str] = mapped_column(String(64), nullable=False)
    sender_id: Mapped[int] = mapped_column(BigInteger, index=True, nullable=False)
    content_type: Mapped[str] = mapped_column(String(32), default="text")
    detected_language: Mapped[str] = mapped_column(String(32), default="unknown")
    category_code: Mapped[str] = mapped_column(String(8), default="NONE")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    severity: Mapped[str] = mapped_column(String(16), default="low")
    explanation: Mapped[str] = mapped_column(Text, default="")
    recommended_action: Mapped[str] = mapped_column(String(32), default="ALLOW")
    final_action: Mapped[str] = mapped_column(String(32), default="ALLOW")
    processing_ms: Mapped[int] = mapped_column(Integer, default=0)
    content_preview: Mapped[str] = mapped_column(String(300), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ReviewQueueItem(Base):
    __tablename__ = "review_queue"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    moderation_event_id: Mapped[int] = mapped_column(ForeignKey("moderation_events.id"), nullable=False)
    chat_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    message_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending")
    assigned_admin_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    resolution_note: Mapped[str] = mapped_column(Text, default="")
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
