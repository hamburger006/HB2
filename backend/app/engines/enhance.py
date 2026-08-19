"""基础画质增强（纯 PIL 实现，无 GPU、无额外依赖，永远可用）。"""
from __future__ import annotations

from PIL import Image, ImageEnhance

from ..model_registry import Engine, ModelRegistry


def _enhance(image: Image.Image, brightness: float, contrast: float,
             saturation: float, sharpness: float) -> Image.Image:
    img = image.convert("RGB")
    if abs(brightness) > 1e-6:
        img = ImageEnhance.Brightness(img).enhance(1.0 + brightness)
    if abs(contrast) > 1e-6:
        img = ImageEnhance.Contrast(img).enhance(1.0 + contrast)
    if abs(saturation) > 1e-6:
        img = ImageEnhance.Color(img).enhance(1.0 + saturation)
    if abs(sharpness) > 1e-6:
        img = ImageEnhance.Sharpness(img).enhance(1.0 + sharpness)
    return img


def _auto_enhance(image: Image.Image) -> Image.Image:
    """一键自动增强：轻微提亮 + 提对比 + 提饱和 + 锐化，参数为经验值。"""
    return _enhance(image, brightness=0.06, contrast=0.12, saturation=0.15, sharpness=0.35)


_engine = Engine(
    id="enhance",
    name="基础画质增强",
    description="亮度/对比度/饱和度/锐化的轻量增强，纯 CPU，无额外依赖",
    deps={"Pillow": "PIL"},
    loader=lambda: {"enhance": _enhance, "auto": _auto_enhance},
)
ModelRegistry.register(_engine)
