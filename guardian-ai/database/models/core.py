from datetime import datetime, timezone
from sqlalchemy import BigInteger, Boolean, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from database.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class GroupConfig(Base):
    __tablename__ = "group_config"

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    group_name: Mapped[str] = mapped_column(String(255), default="Protected Group")
    emergency_mode: Mapped[bool] = mapped_column(Boolean, default=False)
    group_locked: Mapped[bool] = mapped_column(Boolean, default=False)
    welcome_message: Mapped[str] = mapped_column(
        Text,
        default="Welcome {mention}! Please complete verification to participate in the group.",
    )
    retention_days: Mapped[int] = mapped_column(Integer, default=30)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ModerationCategory(Base):
    __tablename__ = "moderation_categories"

    code: Mapped[str] = mapped_column(String(8), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    sensitivity: Mapped[float] = mapped_column(Float, default=0.7)
    confidence_threshold: Mapped[float] = mapped_column(Float, default=0.8)
    review_threshold: Mapped[float] = mapped_column(Float, default=0.55)
    punishment_action: Mapped[str] = mapped_column(String(32), default="WARN")
    exceptions_json: Mapped[str] = mapped_column(Text, default="[]")
    human_review_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    log_enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class Member(Base):
    __tablename__ = "members"

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    username: Mapped[str | None] = mapped_column(String(128), nullable=True)
    full_name: Mapped[str] = mapped_column(String(255), default="")
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    is_approved: Mapped[bool] = mapped_column(Boolean, default=False)
    warning_count: Mapped[int] = mapped_column(Integer, default=0)
    risk_score: Mapped[float] = mapped_column(Float, default=0.0)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class AdminPermission(Base):
    __tablename__ = "admin_permissions"

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    role: Mapped[str] = mapped_column(String(32), default="moderator")
    can_edit_categories: Mapped[bool] = mapped_column(Boolean, default=False)
    can_use_conv_ai: Mapped[bool] = mapped_column(Boolean, default=False)
    can_manage_automations: Mapped[bool] = mapped_column(Boolean, default=False)
    can_trigger_emergency: Mapped[bool] = mapped_column(Boolean, default=False)
    synced_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    actor_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    actor_type: Mapped[str] = mapped_column(String(32), default="admin")
    action_name: Mapped[str] = mapped_column(String(128), nullable=False)
    before_json: Mapped[str] = mapped_column(Text, default="{}")
    after_json: Mapped[str] = mapped_column(Text, default="{}")
    confirmed: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
