"""管理员路由：用户管理、统计。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from .. import auth
from .auth import require_admin

router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/users")
def list_users():
    return {"users": auth.list_users()}


@router.delete("/users/{user_id}")
def delete_user(user_id: int):
    if not auth.delete_user(user_id):
        raise HTTPException(status_code=404, detail="用户不存在或不可删除（管理员账号不可删除）")
    return {"ok": True}


@router.get("/stats")
def stats():
    return auth.stats()
