"""认证路由 + 登录依赖。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field

from .. import auth

router = APIRouter(prefix="/api/auth", tags=["auth"])


class SendCodeBody(BaseModel):
    phone: str = Field(..., description="11 位手机号")


class RegisterBody(BaseModel):
    phone: str
    code: str
    password: str


class LoginBody(BaseModel):
    phone: str
    password: str


@router.post("/send-code")
def send_code(payload: SendCodeBody):
    """发送验证码。MVP 阶段为模拟验证码，直接在响应中返回（dev 模式）。"""
    if not payload.phone.isdigit() or len(payload.phone) != 11:
        raise HTTPException(status_code=400, detail="请输入 11 位手机号")
    code = auth.send_code(payload.phone)
    return {"ok": True, "dev_code": code, "note": "开发模式：验证码已直接返回，接入短信服务后此字段移除"}


@router.post("/register")
def register(payload: RegisterBody):
    try:
        return auth.register(payload.phone, payload.code, payload.password)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/login")
def login(payload: LoginBody):
    try:
        return auth.login(payload.phone, payload.password)
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))


@router.get("/me")
def me(user_id: int = Depends(lambda auth_header: _require_user(auth_header))):
    return auth.get_public_user_by_id(user_id)


@router.post("/logout")
def logout(authorization: str = Header(None)):
    if authorization and authorization.startswith("Bearer "):
        auth.revoke_token(authorization[7:])
    return {"ok": True}


# ---------- 登录依赖（供其他路由使用） ----------

def _require_user(authorization: str = Header(None)) -> int:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="请先登录")
    user_id = auth.get_user_id_by_token(authorization[7:])
    if user_id is None:
        raise HTTPException(status_code=401, detail="登录已失效，请重新登录")
    return user_id


def require_user(authorization: str = Header(None)) -> int:
    return _require_user(authorization)


def require_admin(authorization: str = Header(None)) -> int:
    user_id = _require_user(authorization)
    if not auth.is_admin(user_id):
        raise HTTPException(status_code=403, detail="需要管理员权限")
    return user_id


def require_quota(user_id: int = Depends(require_user)) -> int:
    """AI 处理前扣减额度；不足则 402。"""
    if not auth.consume_quota(user_id):
        raise HTTPException(status_code=402, detail="今日免费额度已用完，请明日再试或联系管理员提升额度")
    return user_id


@router.get("/quota")
def quota(user_id: int = Depends(require_user)):
    return auth.get_quota(user_id)
