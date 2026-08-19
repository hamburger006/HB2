"""模型接口相关端点：查询状态、预加载、卸载。"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..model_registry import ModelRegistry

router = APIRouter(prefix="/api/models", tags=["models"])


@router.get("")
def list_models():
    """列出所有能力及其状态（依赖/模型是否就位/是否已加载）。"""
    return {"models": ModelRegistry.status_all()}


@router.post("/{engine_id}/load")
def load_model(engine_id: str):
    """主动预加载某个能力（可选，首次调用时也会自动加载）。"""
    try:
        engine = ModelRegistry.get(engine_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"未知能力: {engine_id}")
    try:
        engine.load()
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"加载失败: {e}")
    return engine.status()


@router.post("/{engine_id}/unload")
def unload_model(engine_id: str):
    """卸载某个能力，释放显存。"""
    try:
        engine = ModelRegistry.get(engine_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"未知能力: {engine_id}")
    engine.reset()
    return engine.status()
