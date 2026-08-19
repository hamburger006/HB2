"""自定义 API 模型管理：管理员添加外部大模型 API（OpenAI 兼容），JSON 持久化。

权限由路由层控制：所有登录用户可「查看/选择」，仅管理员可「添加/删除」。
"""
from __future__ import annotations

import json
import threading
import uuid
from datetime import datetime
from typing import Optional

from .config import DATA_DIR

CUSTOM_MODELS_FILE = DATA_DIR / "custom_models.json"
_lock = threading.Lock()


def _load_all() -> list[dict]:
    if not CUSTOM_MODELS_FILE.exists():
        return []
    try:
        return json.loads(CUSTOM_MODELS_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return []


def _save_all(models: list[dict]) -> None:
    CUSTOM_MODELS_FILE.write_text(
        json.dumps(models, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def list_models() -> list[dict]:
    with _lock:
        return _load_all()


def add_model(name: str, base_url: str, api_key: str, model_name: str) -> dict:
    """添加一个 API 模型配置（仅管理员调用）。"""
    if not name.strip():
        raise ValueError("模型名称不能为空")
    if not base_url.strip():
        raise ValueError("Base URL 不能为空")
    if not api_key.strip():
        raise ValueError("API Key 不能为空")
    if not model_name.strip():
        raise ValueError("模型名称（model name）不能为空")
    model = {
        "id": uuid.uuid4().hex[:12],
        "name": name.strip(),
        "base_url": base_url.strip().rstrip("/"),
        "api_key": api_key.strip(),
        "model_name": model_name.strip(),
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    with _lock:
        models = _load_all()
        models.append(model)
        _save_all(models)
    return model


def delete_model(model_id: str) -> bool:
    with _lock:
        models = _load_all()
        new_models = [m for m in models if m["id"] != model_id]
        if len(new_models) == len(models):
            return False
        _save_all(new_models)
        return True


def get_model(model_id: str) -> Optional[dict]:
    for m in _load_all():
        if m["id"] == model_id:
            return m
    return None
