from datetime import datetime, timezone
from sqlalchemy import BigInteger, Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from database.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Warning(Base):
    __tablename__ = "warnings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, index=True, nullable=False)
    category_code: Mapped[str] = mapped_column(String(16), default="MANUAL")
    reason: Mapped[str] = mapped_column(Text, default="")
    issued_by: Mapped[str] = mapped_column(String(32), default="ai")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Sanction(Base):
    __tablename__ = "sanctions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, index=True, nullable=False)
    sanction_type: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str] = mapped_column(Text, default="")
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    issued_by: Mapped[str] = mapped_column(String(32), default="ai")
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AntiSpamConfig(Base):
    __tablename__ = "antispam_config"

    module_name: Mapped[str] = mapped_column(String(32), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    threshold_json: Mapped[str] = mapped_column(Text, default="{}")
    whitelist_json: Mapped[str] = mapped_column(Text, default="[]")
    action: Mapped[str] = mapped_column(String(32), default="DELETE")


class PunishmentPolicy(Base):
    __tablename__ = "punishment_policies"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    warn_step_1_action: Mapped[str] = mapped_column(String(32), default="WARN")
    warn_step_2_action: Mapped[str] = mapped_column(String(32), default="MUTE")
    warn_step_2_minutes: Mapped[int] = mapped_column(Integer, default=15)
    warn_step_3_action: Mapped[str] = mapped_column(String(32), default="RESTRICT")
    warn_step_3_minutes: Mapped[int] = mapped_column(Integer, default=1440)
    escalate_to_review_at: Mapped[int] = mapped_column(Integer, default=4)
