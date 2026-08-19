"""指令编辑：用自然语言描述修改图片。

MVP 默认采用 InstructPix2Pix（SD1.5 级，约 4GB 显存可跑，门槛低），
Step1X-Edit 作为可选的 SOTA 高阶后端（需 48GB+ 显存）通过环境变量切换预留。
"""
from __future__ import annotations

import os

from ..model_registry import Engine, ModelRegistry

# 默认轻量方案；Step1X-Edit 等重模型通过环境变量切换（二期能力预留接口）
BACKEND = os.environ.get("AI_RETOUCH_EDIT_BACKEND", "instruct-pix2pix")
IP2P_MODEL_ID = "timbrooks/instruct-pix2pix"


def _load_ip2p():
    import torch
    from diffusers import StableDiffusionInstructPix2PixPipeline

    pipe = StableDiffusionInstructPix2PixPipeline.from_pretrained(
        IP2P_MODEL_ID,
        torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
        safety_checker=None,
    )
    if torch.cuda.is_available():
        pipe = pipe.to("cuda")
    pipe.enable_attention_slicing()
    return pipe


def _load():
    if BACKEND == "instruct-pix2pix":
        return _load_ip2p()
    raise RuntimeError(f"不支持的指令编辑后端: {BACKEND}（当前支持 instruct-pix2pix）")


def _run(payload: dict, image):
    pipe = payload["model"]
    prompt = payload["prompt"]
    steps = payload.get("steps", 20)
    guidance = payload.get("guidance", 7.5)
    image_guidance = payload.get("image_guidance", 1.5)

    w, h = image.size
    image = image.convert("RGB").resize(((w // 8) * 8, (h // 8) * 8))

    result = pipe(
        prompt=prompt,
        image=image,
        num_inference_steps=steps,
        guidance_scale=guidance,
        image_guidance_scale=image_guidance,
    ).images[0]
    return result


_engine = Engine(
    id="instruct_edit",
    name="指令编辑",
    description="用自然语言修改图片（如「把天空换成星空」「去掉右边路人」）",
    deps={"diffusers": "diffusers", "torch": "torch", "transformers": "transformers"},
    model_hint=f"{IP2P_MODEL_ID}（约 4GB，首次运行自动下载）",
    gpu_required=True,
    gpu_recommended=True,
    loader=_load,
)
ModelRegistry.register(_engine)
