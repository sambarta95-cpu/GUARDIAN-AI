import json
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from core.config import settings
from database.models import (
    AISettings,
    AdminPermission,
    AntiSpamConfig,
    GroupConfig,
    ModerationCategory,
    PunishmentPolicy,
    VerificationConfig,
)

DEFAULT_CATEGORIES: list[tuple[str, str, str]] = [
    ("A", "Sexual and explicit content", "DELETE"),
    ("B", "Vulgarity and obscenity", "WARN"),
    ("C", "Sexual harassment", "RESTRICT"),
    ("D", "Sexual violence-related harassment and threats", "RESTRICT"),
    ("E", "Abusive language", "WARN"),
    ("F", "Personal attacks and bullying", "WARN"),
    ("G", "Hate speech", "RESTRICT"),
    ("H", "Racism and discrimination", "RESTRICT"),
    ("I", "Graphic violence", "DELETE"),
    ("J", "Disturbing imagery", "DELETE"),
    ("K", "Spam", "DELETE"),
    ("L", "Scam messages", "DELETE"),
    ("M", "Phishing links", "DELETE"),
    ("N", "Unwanted promotions", "WARN"),
    ("O", "Offensive gestures and symbols", "WARN"),
    ("P", "Inappropriate memes and stickers", "DELETE"),
]

DEFAULT_ANTISPAM: list[tuple[str, bool, dict, list, str]] = [
    ("flood", True, {"max_messages": 6, "window_seconds": 10}, [], "MUTE"),
    ("raid", True, {"max_joins": 8, "window_seconds": 30}, [], "LOCK"),
    ("links", True, {"block_all_external": False}, ["youtube.com", "youtu.be", "github.com"], "DELETE"),
    ("forwards", False, {"block_channel_forwards": True}, [], "DELETE"),
    ("duplicates", True, {"max_repeats": 3, "window_seconds": 60}, [], "WARN"),
]


async def seed_database(session: AsyncSession) -> None:
    if not await session.get(GroupConfig, settings.allowed_group_id):
        session.add(GroupConfig(chat_id=settings.allowed_group_id))

    if not await session.get(VerificationConfig, settings.allowed_group_id):
        session.add(VerificationConfig(chat_id=settings.allowed_group_id))

    if not await session.get(PunishmentPolicy, settings.allowed_group_id):
        session.add(PunishmentPolicy(chat_id=settings.allowed_group_id))

    if not await session.get(AISettings, settings.allowed_group_id):
        session.add(AISettings(chat_id=settings.allowed_group_id))

    if not await session.get(AdminPermission, settings.owner_user_id):
        session.add(
            AdminPermission(
                user_id=settings.owner_user_id,
                role="owner",
                can_edit_categories=True,
                can_use_conv_ai=True,
                can_manage_automations=True,
                can_trigger_emergency=True,
            )
        )

    existing_codes = set((await session.execute(select(ModerationCategory.code))).scalars().all())
    for code, name, default_action in DEFAULT_CATEGORIES:
        if code not in existing_codes:
            session.add(ModerationCategory(code=code, name=name, enabled=True, punishment_action=default_action))

    existing_modules = set((await session.execute(select(AntiSpamConfig.module_name))).scalars().all())
    for mod_name, enabled, thresholds, whitelist, action in DEFAULT_ANTISPAM:
        if mod_name not in existing_modules:
            session.add(
                AntiSpamConfig(
                    module_name=mod_name,
                    enabled=enabled,
                    threshold_json=json.dumps(thresholds),
                    whitelist_json=json.dumps(whitelist),
                    action=action,
                )
            )

    await session.commit()
