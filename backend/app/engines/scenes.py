"""场景预设（纯 PIL 实现，5 款，按拍摄场景自动调色）。"""
from __future__ import annotations

from PIL import Image

from ..model_registry import Engine, ModelRegistry
from . import _pil_utils as U

SCENES = {
    "auto": {"name": "智能", "brightness": 1.05, "contrast": 1.06, "saturation": 1.08, "sharpness": 1.05},
    "food": {"name": "美食", "saturation": 1.22, "temperature": 0.08, "contrast": 1.06, "sharpness": 1.05},
    "night": {"name": "夜景", "brightness": 1.12, "gamma": 1.15, "contrast": 1.05},
    "portrait": {"name": "人像", "brightness": 1.05, "saturation": 1.04, "contrast": 0.95, "sharpness": 0.92},
    "landscape": {"name": "风景", "saturation": 1.18, "contrast": 1.12, "sharpness": 1.08},
    "backlit": {"name": "逆光", "gamma": 1.35, "brightness": 1.04, "contrast": 1.02},
}


def _apply_scene(image: Image.Image, preset: str) -> Image.Image:
    cfg = SCENES.get(preset)
    if cfg is None:
        raise ValueError(f"未知场景: {preset}")
    img = image.convert("RGB")
    if "brightness" in cfg:
        img = U.adjust_brightness(img, cfg["brightness"])
    if "gamma" in cfg:
        img = U.adjust_gamma(img, cfg["gamma"])
    if "contrast" in cfg:
        img = U.adjust_contrast(img, cfg["contrast"])
    if "saturation" in cfg:
        img = U.adjust_saturation(img, cfg["saturation"])
    if "temperature" in cfg:
        img = U.adjust_temperature(img, cfg["temperature"])
    if "sharpness" in cfg:
        img = U.adjust_sharpness(img, cfg["sharpness"])
    return img


def _run(payload: dict, image: Image.Image) -> Image.Image:
    return _apply_scene(image, payload.get("preset", "auto"))


_engine = Engine(
    id="scene",
    name="场景预设",
    description="6 款场景自动调色（美食/夜景/人像/风景/逆光等），纯 CPU",
    deps={"Pillow": "PIL", "numpy": "numpy"},
    loader=lambda: {"apply": _apply_scene},
)
ModelRegistry.register(_engine)


def list_scenes() -> list[dict]:
    return [{"id": k, "name": v["name"]} for k, v in SCENES.items()]
