from typing import Any
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ai.conversational_admin.service import parse_admin_request
from ai.conversational_admin.tools import execute_whitelisted_tool
from api.deps import require_admin
from core.config import settings
from database.models import AntiSpamConfig, AuditLog, GroupConfig, Member, ModerationCategory, ModerationEvent, ReviewQueueItem
from database.session import get_session

router = APIRouter(prefix="/api", tags=["dashboard"])


class CategoryPatch(BaseModel):
    enabled: bool | None = None
    sensitivity: float | None = None
    confidence_threshold: float | None = None
    punishment_action: str | None = None


class ConvAIRequest(BaseModel):
    prompt: str
    confirmed: bool = False


@router.get("/overview")
async def get_overview(_admin: dict = Depends(require_admin), db: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    total_members = (await db.execute(select(func.count()).select_from(Member))).scalar_one()
    watching = (await db.execute(select(func.count()).select_from(Member).where(Member.risk_score >= 0.25))).scalar_one()
    pending_reviews = (await db.execute(select(func.count()).select_from(ReviewQueueItem).where(ReviewQueueItem.status == "pending"))).scalar_one()
    risky_users = (await db.execute(select(Member).order_by(desc(Member.risk_score)).limit(5))).scalars().all()
    recent_events = (await db.execute(select(ModerationEvent).order_by(desc(ModerationEvent.id)).limit(5))).scalars().all()
    group = await db.get(GroupConfig, settings.allowed_group_id)
    return {
        "group_name": group.group_name if group else "Protected Group",
        "emergency_mode": group.emergency_mode if group else False,
        "community_health": max(0, 100 - min(40, pending_reviews * 3 + watching * 2)),
        "users_monitored": total_members,
        "watching": watching,
        "pending_reviews": pending_reviews,
        "users_requiring_attention": [{"user_id": u.user_id, "name": u.username or u.full_name, "warnings": u.warning_count, "risk_score": u.risk_score} for u in risky_users],
        "escalations": [{"id": e.id, "category": e.category_code, "action": e.final_action, "explanation": e.explanation} for e in recent_events],
    }


@router.get("/categories")
async def list_categories(_admin: dict = Depends(require_admin), db: AsyncSession = Depends(get_session)) -> list[dict[str, Any]]:
    rows = (await db.execute(select(ModerationCategory).order_by(ModerationCategory.code))).scalars().all()
    return [{"code": c.code, "name": c.name, "enabled": c.enabled, "sensitivity": c.sensitivity, "punishment_action": c.punishment_action} for c in rows]


@router.patch("/categories/{code}")
async def update_category(code: str, body: CategoryPatch, admin: dict = Depends(require_admin), db: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    cat = await db.get(ModerationCategory, code.upper())
    if not cat:
        raise HTTPException(status_code=404, detail="Category not found")
    if body.enabled is not None:
        cat.enabled = body.enabled
    if body.sensitivity is not None:
        cat.sensitivity = max(0.1, min(1.0, body.sensitivity))
    db.add(AuditLog(actor_id=int(admin["id"]), action_name=f"dashboard_update_category:{cat.code}"))
    await db.commit()
    return {"status": "ok", "code": cat.code, "enabled": cat.enabled}


@router.get("/antispam")
async def list_antispam(_admin: dict = Depends(require_admin), db: AsyncSession = Depends(get_session)) -> list[dict[str, Any]]:
    rows = (await db.execute(select(AntiSpamConfig))).scalars().all()
    return [{"module_name": m.module_name, "enabled": m.enabled, "action": m.action} for m in rows]


@router.get("/logs")
async def search_logs(q: str = Query(default=""), _admin: dict = Depends(require_admin), db: AsyncSession = Depends(get_session)) -> list[dict[str, Any]]:
    stmt = select(ModerationEvent).order_by(desc(ModerationEvent.id)).limit(50)
    if q.strip():
        stmt = stmt.where(ModerationEvent.content_preview.ilike(f"%{q.strip()}%"))
    events = (await db.execute(stmt)).scalars().all()
    return [{"id": e.id, "category": e.category_code, "confidence": e.confidence, "action": e.final_action, "preview": e.content_preview} for e in events]


@router.post("/emergency/toggle")
async def toggle_emergency(admin: dict = Depends(require_admin), db: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    group = await db.get(GroupConfig, settings.allowed_group_id)
    if not group:
        raise HTTPException(status_code=404, detail="Group not found")
    group.emergency_mode = not group.emergency_mode
    group.group_locked = group.emergency_mode
    db.add(AuditLog(actor_id=int(admin["id"]), action_name="dashboard_emergency_toggle"))
    await db.commit()
    return {"emergency_mode": group.emergency_mode}


@router.post("/conv-ai")
async def dashboard_conv_ai(body: ConvAIRequest, admin: dict = Depends(require_admin), db: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    proposal = await parse_admin_request(body.prompt)
    if proposal.requires_confirmation and not body.confirmed:
        return {"status": "needs_confirmation", "proposal": proposal.model_dump()}
    return {"status": "executed", "result": await execute_whitelisted_tool(db, int(admin["id"]), proposal)}
