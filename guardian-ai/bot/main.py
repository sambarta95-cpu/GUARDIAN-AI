import asyncio
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
import structlog

from bot.commands.ai_commands import router as ai_commands_router
from bot.commands.automations import router as automation_commands_router
from bot.commands.general import router as general_router
from bot.commands.members import router as member_commands_router
from bot.commands.moderation import router as moderation_commands_router
from bot.commands.protection import router as protection_commands_router
from bot.handlers.av_moderation import router as av_moderation_router
from bot.handlers.media_moderation import router as media_moderation_router
from bot.handlers.text_moderation import router as text_moderation_router
from bot.handlers.verification import router as verification_router
from bot.middlewares.scope import GroupScopeAndDBMiddleware
from core.config import settings
from core.hardware import detect_hardware
from core.logging import setup_logging
from database.retention import retention_background_loop
from database.seed import seed_database
from database.session import AsyncSessionLocal, Base, engine
import database.models  # noqa: F401
from verification.service import verification_timeout_reaper

logger = structlog.get_logger()


async def init_db() -> None:
    _ = settings.data_dir
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with AsyncSessionLocal() as session:
        await seed_database(session)


async def main() -> None:
    setup_logging(settings.log_level)
    hw = detect_hardware()
    logger.info("guardian_ai_starting", tier=hw.recommended_tier, ram_gb=hw.total_ram_gb)
    await init_db()

    bot = Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()

    scope_mw = GroupScopeAndDBMiddleware()
    dp.message.middleware(scope_mw)
    dp.callback_query.middleware(scope_mw)
    dp.chat_member.middleware(scope_mw)

    for r in (
        general_router, ai_commands_router, automation_commands_router,
        moderation_commands_router, member_commands_router, protection_commands_router,
        verification_router, media_moderation_router, av_moderation_router, text_moderation_router,
    ):
        dp.include_router(r)

    reaper_task = asyncio.create_task(verification_timeout_reaper(bot))
    retention_task = asyncio.create_task(retention_background_loop())

    try:
        await dp.start_polling(bot, allowed_updates=["message", "callback_query", "chat_member"])
    finally:
        reaper_task.cancel()
        retention_task.cancel()
        await bot.session.close()
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
