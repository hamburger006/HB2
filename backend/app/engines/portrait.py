"""人像美化：包含 6 个子项。

- 皮肤调整、祛除瑕疵：用纯 PIL/numpy 实现简易版本，立即可用；
- 面部重塑、表情管理、眼睛增强、妆容头发调整：需要专门的人脸编辑模型，
  MVP 阶段做预留入口，调用时返回清晰的「待接入」提示。
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageFilter

from ..model_registry import Engine, ModelRegistry
from . import _pil_utils as U

# 子项定义：available=True 表示当前可用，False 表示预留
ACTIONS = {
    "blemish_removal": {"name": "祛除瑕疵", "available": True},
    "skin_smooth": {"name": "皮肤调整", "available": True},
    "face_reshape": {"name": "面部重塑", "available": False,
                     "note": "需专门的人脸编辑模型，暂未接入"},
    "expression": {"name": "表情管理", "available": False,
                   "note": "需专门的表情编辑模型，暂未接入"},
    "eye_enhance": {"name": "眼睛增强", "available": False,
                    "note": "需专门的人脸增强模型，暂未接入"},
    "makeup_hair": {"name": "妆容头发调整", "available": False,
                    "note": "需专门的妆容/发型模型，暂未接入"},
}


def _skin_mask(arr: np.ndarray) -> np.ndarray:
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    return (r > 95) & (g > 40) & (b > 20) & (r > g) & (r > b) & ((r - g) > 15)


def _blemish_removal(image: Image.Image, strength: float = 1.0) -> Image.Image:
    """简易祛斑：在肤色区域做中值滤波，去除小的色素斑点，保留五官轮廓。"""
    arr = np.array(image.convert("RGB")).astype(np.float32)
    skin = _skin_mask(arr)
    median = np.array(image.filter(ImageFilter.MedianFilter(size=3))).astype(np.float32)
    weight = np.clip(strength, 0.0, 1.0)
    mask = (skin.astype(np.float32) * weight)[..., None]
    out = arr * (1.0 - mask) + median * mask
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def _run(payload: dict, image: Image.Image) -> Image.Image:
    action = payload.get("action", "skin_smooth")
    strength = float(payload.get("strength", 1.0))
    info = ACTIONS.get(action)
    if info is None:
        raise ValueError(f"未知人像美化子项: {action}")
    if not info["available"]:
        raise RuntimeError(f"[{info['name']}] {info.get('note', '暂未接入')}")
    if action == "skin_smooth":
        return U.skin_smooth(image, strength)
    if action == "blemish_removal":
        return _blemish_removal(image, strength)
    raise RuntimeError(f"未实现的子项: {action}")


_engine = Engine(
    id="portrait",
    name="人像美化",
    description="祛除瑕疵/皮肤调整（可用）；面部重塑/表情/眼睛/妆容为预留",
    deps={"Pillow": "PIL", "numpy": "numpy"},
    loader=lambda: {"run": _run},
)
ModelRegistry.register(_engine)


def list_actions() -> list[dict]:
    return [{"id": k, "name": v["name"], "available": v["available"],
             "note": v.get("note", "")} for k, v in ACTIONS.items()]
