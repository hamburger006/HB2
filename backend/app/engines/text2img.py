"""文生图（diffusers + SDXL 或 SD1.5）。"""
from __future__ import annotations

import os

from ..model_registry import Engine, ModelRegistry

# 默认用 SD1.5 作为低门槛默认，可通过环境变量切换为 SDXL
MODEL_ID = os.environ.get("AI_RETOUCH_T2I_MODEL", "runwayml/stable-diffusion-v1-5")


def _load():
    import torch
    from diffusers import StableDiffusionPipeline

    pipe = StableDiffusionPipeline.from_pretrained(
        MODEL_ID,
        torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
        safety_checker=None,
    )
    if torch.cuda.is_available():
        pipe = pipe.to("cuda")
    pipe.enable_attention_slicing()
    return pipe


def _run(payload: dict, _image=None):
    pipe = payload["model"]
    prompt = payload["prompt"]
    negative = payload.get("negative", "")
    steps = payload.get("steps", 30)
    guidance = payload.get("guidance", 7.5)
    width = payload.get("width", 512)
    height = payload.get("height", 512)
    result = pipe(
        prompt=prompt,
        negative_prompt=negative,
        num_inference_steps=steps,
        guidance_scale=guidance,
        width=width,
        height=height,
    ).images[0]
    return result


_engine = Engine(
    id="text2img",
    name="文生图",
    description="输入文字描述，生成对应图片（SD1.5，可切 SDXL）",
    deps={"diffusers": "diffusers", "torch": "torch", "transformers": "transformers"},
    model_hint=f"{MODEL_ID}（约 4GB，首次运行自动下载）",
    gpu_required=True,
    gpu_recommended=True,
    loader=_load,
)
ModelRegistry.register(_engine)
