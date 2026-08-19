"""超分辨率放大（Real-ESRGAN，BSD-3 协议）。"""
from __future__ import annotations

from PIL import Image

from ..model_registry import Engine, ModelRegistry


def _load():
    import torch
    from basicsr.archs.rrdbnet_arch import RRDBNet
    from realesrgan import RealESRGANer

    model = RRDBNet(num_in_ch=3, num_out_ch=3, num_feat=64, num_block=23, num_grow_ch=32, scale=4)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    upsampler = RealESRGANer(
        scale=4,
        model_path=None,  # 使用官方默认权重，首次运行自动下载
        model=model,
        tile=0,
        tile_pad=10,
        pre_pad=0,
        half=(device == "cuda"),
        device=torch.device(device),
    )
    return {"upsampler": upsampler}


def _run(payload: dict, image: Image.Image) -> Image.Image:
    import numpy as np

    upsampler = payload["model"]["upsampler"]
    img = np.array(image.convert("RGB"))
    output, _ = upsampler.enhance(img, outscale=payload.get("scale", 2))
    return Image.fromarray(output)


_engine = Engine(
    id="upscale",
    name="超分辨率放大",
    description="低清图放大 2x/4x 并增强清晰度（Real-ESRGAN）",
    deps={
        "realesrgan": "realesrgan",
        "basicsr": "basicsr",
        "torch": "torch",
        "numpy": "numpy",
    },
    model_hint="RealESRGAN_x4plus（首次运行自动下载）",
    gpu_recommended=True,
    loader=_load,
)
ModelRegistry.register(_engine)
