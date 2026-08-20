"""管理员路由：用户管理、统计、额度设置。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from .. import auth
from .auth import require_admin

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])


class QuotaBody(BaseModel):
    daily_limit: int


@router.get("/users")
def list_users():
    return {"users": auth.list_users()}


@router.delete("/users/{user_id}")
def delete_user(user_id: int):
    if not auth.delete_user(user_id):
        raise HTTPException(status_code=404, detail="用户不存在或不可删除（管理员账号不可删除）")
    return {"ok": True}


@router.patch("/users/{user_id}/quota")
def set_quota(user_id: int, payload: QuotaBody):
    if payload.daily_limit < 0:
        raise HTTPException(status_code=400, detail="额度不能为负数")
    if not auth.set_user_quota(user_id, payload.daily_limit):
        raise HTTPException(status_code=404, detail="用户不存在")
    return {"ok": True}


@router.get("/stats")
def stats():
    base = auth.stats()
    # 附加今日用量合计
    total_used = sum(u.get("today_count") or 0 for u in auth.list_users())
    return {**base, "today_used": total_used}
