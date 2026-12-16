from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from core.config import settings
from core.security import verify_telegram_init_data
from database.models import AdminPermission
from database.session import get_session


async def require_admin(x_telegram_init_data: str = Header(default=""), db: AsyncSession = Depends(get_session)) -> dict:
    user = verify_telegram_init_data(x_telegram_init_data, settings.bot_token)
    if not user or "id" not in user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired Telegram initData.")
    user_id = int(user["id"])
    if user_id == settings.owner_user_id or await db.get(AdminPermission, user_id):
        return user
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator privileges required.")
