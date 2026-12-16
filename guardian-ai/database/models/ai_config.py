from datetime import datetime, timezone
from sqlalchemy import BigInteger, Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from database.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AISettings(Base):
    __tablename__ = "ai_settings"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    assistant_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    assistant_personality: Mapped[str] = mapped_column(String(64), default="helpful and concise")
    assistant_instructions: Mapped[str] = mapped_column(
        Text,
        default="Help members understand group rules, answer FAQs, and assist with translations politely.",
    )
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class FAQEntry(Base):
    __tablename__ = "faq_entries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    topic: Mapped[str] = mapped_column(String(128), nullable=False)
    answer: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(32), default="English")
    updated_by: Mapped[int] = mapped_column(BigInteger, default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)
