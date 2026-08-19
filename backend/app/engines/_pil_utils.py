"""共享的 PIL 图像处理工具（纯 CPU，无额外依赖）。"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter


def adjust_brightness(img: Image.Image, factor: float) -> Image.Image:
    return ImageEnhance.Brightness(img).enhance(max(0.0, factor))


def adjust_contrast(img: Image.Image, factor: float) -> Image.Image:
    return ImageEnhance.Contrast(img).enhance(max(0.0, factor))


def adjust_saturation(img: Image.Image, factor: float) -> Image.Image:
    return ImageEnhance.Color(img).enhance(max(0.0, factor))


def adjust_sharpness(img: Image.Image, factor: float) -> Image.Image:
    return ImageEnhance.Sharpness(img).enhance(max(0.0, factor))


def adjust_temperature(img: Image.Image, temp: float) -> Image.Image:
    """色温调整：temp > 0 偏暖（加红减蓝），temp < 0 偏冷（加蓝减红）。"""
    if abs(temp) < 1e-6:
        return img
    r, g, b = img.split()
    r = r.point(lambda i: min(255, int(i * (1.0 + temp * 0.25))))
    b = b.point(lambda i: min(255, int(i * (1.0 - temp * 0.25))))
    return Image.merge("RGB", (r, g, b))


def adjust_gamma(img: Image.Image, gamma: float) -> Image.Image:
    """Gamma 调整，用于提亮阴影或压暗高光。"""
    if abs(gamma - 1.0) < 1e-6:
        return img
    inv = 1.0 / gamma
    return img.point(lambda i: int(255 * (i / 255.0) ** inv))


def add_grain(img: Image.Image, amount: float) -> Image.Image:
    """加胶片颗粒。"""
    if amount <= 0:
        return img
    arr = np.array(img.convert("RGB")).astype(np.float32)
    noise = np.random.normal(0, amount * 255, arr.shape).astype(np.float32)
    out = np.clip(arr + noise, 0, 255).astype(np.uint8)
    return Image.fromarray(out)


def skin_smooth(img: Image.Image, strength: float = 1.0) -> Image.Image:
    """简易磨皮：检测肤色区域，仅在肤色区域做高斯模糊，保留背景与五官边缘细节。"""
    arr = np.array(img.convert("RGB")).astype(np.float32)
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]

    # 肤色检测（RGB 经验规则）
    skin = (
        (r > 95) & (g > 40) & (b > 20)
        & (r > g) & (r > b)
        & ((r - g) > 15)
    )
    radius = max(1.0, 2.5 * strength)
    blurred = np.array(img.filter(ImageFilter.GaussianBlur(radius=radius))).astype(np.float32)

    # 肤色越明显，磨皮越强（用 r-g 归一化做权重）
    weight = np.clip((r - g) / 40.0, 0.0, 1.0)
    mask = (skin.astype(np.float32) * weight)[..., None]
    out = arr * (1.0 - mask) + blurred * mask
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))
