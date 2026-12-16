import os
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

os.environ.setdefault("BOT_TOKEN", "123456:TEST_TOKEN")
os.environ.setdefault("ALLOWED_GROUP_ID", "-1009999999999")
os.environ.setdefault("OWNER_USER_ID", "111222333")

from core.hardware import detect_hardware
from database.models import ModerationCategory
from database.seed import seed_database
from database.session import Base


def test_hardware():
    hw = detect_hardware()
    assert hw.total_ram_gb > 0


@pytest.mark.asyncio
async def test_seed():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sf = async_sessionmaker(engine, expire_on_commit=False)
    async with sf() as db:
        await seed_database(db)
        assert (await db.execute(select(func.count()).select_from(ModerationCategory))).scalar_one() == 16
    await engine.dispose()
