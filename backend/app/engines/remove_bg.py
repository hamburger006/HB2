"""一键抠图（rembg，MIT 协议，ONNX 推理，CPU 可跑）。"""
from __future__ import annotations

from PIL import Image

from ..model_registry import Engine, ModelRegistry


def _load():
    from rembg import remove, new_session

    session = new_session("u2net")  # 默认通用模型
    return {"remove": remove, "session": session}


def _run(payload: dict, image: Image.Image) -> Image.Image:
    mod = payload["model"]
    # rembg.remove 返回 RGBA（透明背景）
    out = mod["remove"](image, session=mod["session"])
    if isinstance(out, bytes):
        from io import BytesIO

        out = Image.open(BytesIO(out))
    return out.convert("RGBA")


_engine = Engine(
    id="remove_bg",
    name="一键抠图",
    description="自动识别主体并去除背景，输出透明 PNG；可替换纯色背景",
    deps={"rembg": "rembg", "onnxruntime": "onnxruntime"},
    model_hint="u2net（首次运行时自动下载，约 170MB）",
    gpu_recommended=False,
    loader=_load,
)
ModelRegistry.register(_engine)
