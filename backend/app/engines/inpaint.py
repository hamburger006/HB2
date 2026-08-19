"""智能擦除 / 去水印 / 去路人（inpainting）。

默认用 Stable Diffusion Inpainting（diffusers），
用户在前端涂抹出 mask 区域，模型自动补全该区域内容。
"""
from __future__ import annotations

from PIL import Image

from ..model_registry import Engine, ModelRegistry

# 默认模型：RunwayML 的 SD1.5 inpainting 模型
MODEL_ID = "runwayml/stable-diffusion-inpainting"


def _load():
    import torch
    from diffusers import StableDiffusionInpaintPipeline

    pipe = StableDiffusionInpaintPipeline.from_pretrained(
        MODEL_ID,
        torch_dtype=torch.float16 if torch.cuda.is_available() else torch.float32,
        safety_checker=None,  # 本产品为本地修图工具，关闭 NSFW 过滤避免误伤
    )
    if torch.cuda.is_available():
        pipe = pipe.to("cuda")
    pipe.enable_attention_slicing()
    return pipe


def _run(payload: dict, image: Image.Image) -> Image.Image:
    pipe = payload["model"]
    mask = payload["mask"]  # PIL Image，白色为需要擦除的区域
    prompt = payload.get("prompt", "")
    guidance = payload.get("guidance", 7.5)
    steps = payload.get("steps", 30)

    # 统一尺寸到 8 的倍数，避免潜在精度问题
    w, h = image.size
    w = (w // 8) * 8
    h = (h // 8) * 8
    image = image.convert("RGB").resize((w, h))
    mask = mask.convert("L").resize((w, h))

    result = pipe(
        prompt=prompt or "clean, natural, seamless background",
        image=image,
        mask_image=mask,
        guidance_scale=guidance,
        num_inference_steps=steps,
    ).images[0]
    return result


_engine = Engine(
    id="inpaint",
    name="智能擦除 / 去水印",
    description="涂抹不需要的区域（水印/路人/瑕疵），AI 自动补全背景",
    deps={"diffusers": "diffusers", "torch": "torch", "transformers": "transformers"},
    model_hint="runwayml/stable-diffusion-inpainting（约 5GB，首次运行自动下载）",
    gpu_required=True,
    gpu_recommended=True,
    loader=_load,
)
ModelRegistry.register(_engine)
