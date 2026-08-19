"""自定义模型管理端点。

权限：GET 所有登录用户可用（查看/选择）；POST/DELETE 仅管理员。
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import custom_models
from .auth import require_admin

router = APIRouter(prefix="/api/custom-models", tags=["custom-models"])


class ModelCreate(BaseModel):
    name: str = Field(..., description="模型显示名称")
    base_url: str = Field(..., description="API 端点，如 https://api.openai.com/v1")
    api_key: str = Field(..., description="API 密钥")
    model_name: str = Field(..., description="实际模型名，如 gpt-image-1 / dall-e-3")


@router.get("")
def list_models():
    """所有登录用户可查看。"""
    return {"models": custom_models.list_models()}


@router.post("", dependencies=[Depends(require_admin)])
def add_model(payload: ModelCreate):
    try:
        model = custom_models.add_model(payload.name, payload.base_url,
                                        payload.api_key, payload.model_name)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return model


@router.delete("/{model_id}", dependencies=[Depends(require_admin)])
def delete_model(model_id: str):
    if not custom_models.delete_model(model_id):
        raise HTTPException(status_code=404, detail="模型不存在")
    return {"ok": True}
