"""滤镜预设（纯 PIL 实现，8 款，无需 GPU）。"""
from __future__ import annotations

from PIL import Image

from ..model_registry import Engine, ModelRegistry
from . import _pil_utils as U

# 每款滤镜 = 一组调色参数
# 字段：brightness/contrast/saturation/temperature/gamma/sharpness/grain
FILTERS = {
    "original": {"name": "原图"},
    "japan_fresh": {"name": "日系清新", "brightness": 1.08, "contrast": 0.96, "saturation": 1.05, "temperature": -0.04},
    "film": {"name": "胶片", "saturation": 0.82, "contrast": 1.06, "temperature": 0.05, "grain": 0.03},
    "bw": {"name": "黑白", "saturation": 0.0, "contrast": 1.08},
    "warm": {"name": "暖阳", "temperature": 0.12, "brightness": 1.03},
    "cool": {"name": "冷调", "temperature": -0.12, "brightness": 1.02},
    "vintage": {"name": "复古", "temperature": 0.08, "saturation": 0.78, "contrast": 0.92, "grain": 0.02},
    "vivid": {"name": "鲜明", "saturation": 1.22, "contrast": 1.10},
    "soft_light": {"name": "柔光", "brightness": 1.05, "contrast": 0.90, "saturation": 1.03, "sharpness": 0.9},
}


def _apply_filter(image: Image.Image, preset: str) -> Image.Image:
    cfg = FILTERS.get(preset)
    if cfg is None:
        raise ValueError(f"未知滤镜: {preset}")
    img = image.convert("RGB")
    if "brightness" in cfg:
        img = U.adjust_brightness(img, cfg["brightness"])
    if "contrast" in cfg:
        img = U.adjust_contrast(img, cfg["contrast"])
    if "saturation" in cfg:
        img = U.adjust_saturation(img, cfg["saturation"])
    if "temperature" in cfg:
        img = U.adjust_temperature(img, cfg["temperature"])
    if "gamma" in cfg:
        img = U.adjust_gamma(img, cfg["gamma"])
    if "sharpness" in cfg:
        img = U.adjust_sharpness(img, cfg["sharpness"])
    if cfg.get("grain", 0) > 0:
        img = U.add_grain(img, cfg["grain"])
    return img


def _run(payload: dict, image: Image.Image) -> Image.Image:
    return _apply_filter(image, payload.get("preset", "japan_fresh"))


_engine = Engine(
    id="filter",
    name="滤镜预设",
    description="9 款一键滤镜（日系清新/胶片/黑白/暖阳等），纯 CPU",
    deps={"Pillow": "PIL", "numpy": "numpy"},
    loader=lambda: {"apply": _apply_filter},
)
ModelRegistry.register(_engine)


def list_filters() -> list[dict]:
    return [{"id": k, "name": v["name"]} for k, v in FILTERS.items()]
