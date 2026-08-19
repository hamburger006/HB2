"""任务执行端点：每个能力一个接口，统一「上传图片 → 处理 → 返回结果图」。

约定：
- 输入图片用 multipart 的 `image` 字段；
- 额外参数用 `Form` 或 JSON 字段；
- 擦除需要 `mask`（涂抹区域），文生图不需要输入图；
- 返回 PNG 字节流。
"""
from __future__ import annotations

import io
import json
import time
import uuid
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from PIL import Image

from ..config import OUTPUT_DIR
from ..model_registry import ModelRegistry

router = APIRouter(prefix="/api", tags=["tasks"])


def _load_image(data: bytes) -> Image.Image:
    try:
        return Image.open(io.BytesIO(data)).convert("RGB")
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"无法解析图片: {e}")


def _parse_crop(x, y, w, h):
    """解析矩形选区；四者齐全且 w/h > 0 时返回 (x, y, w, h)，否则返回 None。"""
    if x is None or y is None or w is None or h is None:
        return None
    if w <= 0 or h <= 0:
        return None
    return (x, y, w, h)


def _apply_region(image: Image.Image, crop, process_fn) -> Image.Image:
    """只对框内区域做 AI 处理，结果贴回原图（自动对齐 8 的倍数再还原尺寸）。"""
    cx, cy, cw, ch = crop
    W, H = image.size
    cx = max(0, min(cx, W - 1))
    cy = max(0, min(cy, H - 1))
    cw = max(1, min(cw, W - cx))
    ch = max(1, min(ch, H - cy))

    region = image.crop((cx, cy, cx + cw, cy + ch))
    # 扩散模型通常要求尺寸为 8 的倍数
    aw, ah = max(8, (cw // 8) * 8), max(8, (ch // 8) * 8)
    region_aligned = region.resize((aw, ah))
    result = process_fn(region_aligned)
    result = result.resize((cw, ch))
    image.paste(result, (cx, cy))
    return image


def _run_engine(engine_id: str, payload: dict, image: Optional[Image.Image]) -> Image.Image:
    try:
        engine = ModelRegistry.get(engine_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"未知能力: {engine_id}")

    missing = engine.deps_installed()
    if missing:
        raise HTTPException(
            status_code=501,
            detail=f"能力 [{engine.name}] 缺少依赖: {', '.join(missing)}，"
                   f"请安装后重试（见 README）",
        )

    try:
        model = engine.load()
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"模型加载失败: {e}")

    payload = dict(payload)
    payload["model"] = model
    t0 = time.time()
    try:
        result = _dispatch(engine_id, payload, image)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"处理失败: {e}")
    elapsed = round(time.time() - t0, 2)

    return result, elapsed


def _dispatch(engine_id: str, payload: dict, image: Optional[Image.Image]):
    """按能力分发到对应执行函数（每个 engine 模块提供 _run）。"""
    from ..engines import enhance, remove_bg, upscale, inpaint, text2img, instruct_edit

    runners = {
        "enhance": enhance._run,
        "remove_bg": remove_bg._run,
        "upscale": upscale._run,
        "inpaint": inpaint._run,
        "text2img": text2img._run,
        "instruct_edit": instruct_edit._run,
    }
    return runners[engine_id](payload, image)


def _to_png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    if img.mode == "RGBA":
        img.save(buf, format="PNG")
    else:
        img.convert("RGB").save(buf, format="PNG")
    return buf.getvalue()


def _save(img: Image.Image) -> str:
    name = f"{uuid.uuid4().hex}.png"
    img.save(OUTPUT_DIR / name, format="PNG")
    return name


# ---------- 各能力端点 ----------

@router.post("/enhance")
async def enhance(
    image: UploadFile = File(...),
    brightness: float = Form(0.06),
    contrast: float = Form(0.12),
    saturation: float = Form(0.15),
    sharpness: float = Form(0.35),
    auto: bool = Form(False),
):
    img = _load_image(await image.read())
    if auto:
        from ..engines.enhance import _auto_enhance

        result = _auto_enhance(img)
    else:
        result, _ = _run_engine(
            "enhance",
            {"brightness": brightness, "contrast": contrast,
             "saturation": saturation, "sharpness": sharpness},
            img,
        )
    return Response(content=_to_png(result), media_type="image/png",
                    headers={"X-Process-Time": "0", "X-Output-Name": _save(result)})


@router.post("/remove-bg")
async def remove_bg(
    image: UploadFile = File(...),
    background: Optional[str] = Form(None),  # 可选：纯色背景 hex，如 #ffffff
):
    img = _load_image(await image.read())
    result, elapsed = _run_engine("remove_bg", {}, img)
    if background:
        from PIL import Image as _I

        bg = _I.new("RGB", result.size, background)
        bg.paste(result, mask=result.split()[3])
        result = bg
    return Response(content=_to_png(result), media_type="image/png",
                    headers={"X-Process-Time": str(elapsed), "X-Output-Name": _save(result)})


@router.post("/upscale")
async def upscale(
    image: UploadFile = File(...),
    scale: int = Form(2),
):
    if scale not in (2, 4):
        raise HTTPException(status_code=400, detail="scale 仅支持 2 或 4")
    img = _load_image(await image.read())
    result, elapsed = _run_engine("upscale", {"scale": scale}, img)
    return Response(content=_to_png(result), media_type="image/png",
                    headers={"X-Process-Time": str(elapsed), "X-Output-Name": _save(result)})


@router.post("/inpaint")
async def inpaint(
    image: UploadFile = File(...),
    mask: Optional[UploadFile] = File(None),
    prompt: str = Form(""),
    guidance: float = Form(7.5),
    steps: int = Form(30),
    x: Optional[int] = Form(None),
    y: Optional[int] = Form(None),
    w: Optional[int] = Form(None),
    h: Optional[int] = Form(None),
):
    img = _load_image(await image.read())
    crop = _parse_crop(x, y, w, h)
    if crop is not None:
        # 框选区域作为整体擦除区域（白色矩形 mask）
        from PIL import ImageDraw

        cx, cy, cw, ch = crop
        mask_img = Image.new("L", img.size, 0)
        ImageDraw.Draw(mask_img).rectangle([cx, cy, cx + cw, cy + ch], fill=255)
    else:
        if mask is None:
            raise HTTPException(status_code=400, detail="请涂抹或框选需要擦除的区域")
        mask_img = _load_image(await mask.read()).convert("L")
    result, elapsed = _run_engine(
        "inpaint", {"mask": mask_img, "prompt": prompt,
                    "guidance": guidance, "steps": steps}, img,
    )
    return Response(content=_to_png(result), media_type="image/png",
                    headers={"X-Process-Time": str(elapsed), "X-Output-Name": _save(result)})


@router.post("/text2img")
async def text2img(
    prompt: str = Form(...),
    negative: str = Form(""),
    steps: int = Form(30),
    guidance: float = Form(7.5),
    width: int = Form(512),
    height: int = Form(512),
):
    if not prompt.strip():
        raise HTTPException(status_code=400, detail="prompt 不能为空")
    result, elapsed = _run_engine(
        "text2img", {"prompt": prompt, "negative": negative, "steps": steps,
                     "guidance": guidance, "width": width, "height": height}, None,
    )
    return Response(content=_to_png(result), media_type="image/png",
                    headers={"X-Process-Time": str(elapsed), "X-Output-Name": _save(result)})


@router.post("/instruct-edit")
async def instruct_edit(
    image: UploadFile = File(...),
    prompt: str = Form(...),
    steps: int = Form(20),
    guidance: float = Form(7.5),
    image_guidance: float = Form(1.5),
    x: Optional[int] = Form(None),
    y: Optional[int] = Form(None),
    w: Optional[int] = Form(None),
    h: Optional[int] = Form(None),
):
    if not prompt.strip():
        raise HTTPException(status_code=400, detail="指令不能为空")
    img = _load_image(await image.read())
    crop = _parse_crop(x, y, w, h)

    def _edit(im):
        return _run_engine(
            "instruct_edit", {"prompt": prompt, "steps": steps,
                              "guidance": guidance, "image_guidance": image_guidance}, im,
        )[0]

    if crop is not None:
        # 只对框选区域做指令编辑，结果贴回
        result = _apply_region(img, crop, _edit)
        elapsed = 0
    else:
        result, elapsed = _run_engine(
            "instruct_edit", {"prompt": prompt, "steps": steps,
                              "guidance": guidance, "image_guidance": image_guidance}, img,
        )
    return Response(content=_to_png(result), media_type="image/png",
                    headers={"X-Process-Time": str(elapsed), "X-Output-Name": _save(result)})
