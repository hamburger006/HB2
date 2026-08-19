"""预设类能力端点：滤镜 / 场景 / 人像美化。

均支持可选的矩形选区（crop）：传入 x/y/w/h 时，只处理框内区域再贴回原图。
"""
from __future__ import annotations

import io
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from PIL import Image

from ..config import OUTPUT_DIR
from ..engines import filters as filters_engine
from ..engines import portrait as portrait_engine
from ..engines import scenes as scenes_engine

import uuid

router = APIRouter(prefix="/api", tags=["presets"])


def _load_image(data: bytes) -> Image.Image:
    try:
        return Image.open(io.BytesIO(data)).convert("RGB")
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"无法解析图片: {e}")


def _to_png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    return buf.getvalue()


def _save(img: Image.Image) -> str:
    name = f"{uuid.uuid4().hex}.png"
    img.save(OUTPUT_DIR / name, format="PNG")
    return name


def _parse_crop(x: Optional[int], y: Optional[int], w: Optional[int], h: Optional[int]):
    """解析矩形选区；四者齐全且 w/h > 0 时返回 (x, y, w, h)，否则返回 None。"""
    if x is None or y is None or w is None or h is None:
        return None
    if w <= 0 or h <= 0:
        return None
    return (x, y, w, h)


def _apply_with_crop(image: Image.Image, crop, process_fn) -> Image.Image:
    """有选区则只处理框内区域并贴回；否则全图处理。"""
    if crop is None:
        return process_fn(image)
    x, y, w, h = crop
    W, H = image.size
    # 裁剪并夹紧到图内
    x = max(0, min(x, W - 1))
    y = max(0, min(y, H - 1))
    w = max(1, min(w, W - x))
    h = max(1, min(h, H - y))
    region = image.crop((x, y, x + w, y + h))
    processed = process_fn(region)
    image.paste(processed, (x, y))
    return image


# ---------- 列表 ----------

@router.get("/filters")
def list_filters():
    return {"filters": filters_engine.list_filters()}


@router.get("/scenes")
def list_scenes():
    return {"scenes": scenes_engine.list_scenes()}


@router.get("/portrait/actions")
def list_portrait_actions():
    return {"actions": portrait_engine.list_actions()}


# ---------- 滤镜 ----------

@router.post("/filter")
async def apply_filter(
    image: UploadFile = File(...),
    preset: str = Form(...),
    x: Optional[int] = Form(None),
    y: Optional[int] = Form(None),
    w: Optional[int] = Form(None),
    h: Optional[int] = Form(None),
):
    img = _load_image(await image.read())
    crop = _parse_crop(x, y, w, h)
    try:
        result = _apply_with_crop(img, crop, lambda im: filters_engine._apply_filter(im, preset))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return Response(content=_to_png(result), media_type="image/png",
                    headers={"X-Output-Name": _save(result)})


# ---------- 场景 ----------

@router.post("/scene")
async def apply_scene(
    image: UploadFile = File(...),
    preset: str = Form(...),
    x: Optional[int] = Form(None),
    y: Optional[int] = Form(None),
    w: Optional[int] = Form(None),
    h: Optional[int] = Form(None),
):
    img = _load_image(await image.read())
    crop = _parse_crop(x, y, w, h)
    try:
        result = _apply_with_crop(img, crop, lambda im: scenes_engine._apply_scene(im, preset))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return Response(content=_to_png(result), media_type="image/png",
                    headers={"X-Output-Name": _save(result)})


# ---------- 人像美化 ----------

@router.post("/portrait")
async def apply_portrait(
    image: UploadFile = File(...),
    action: str = Form(...),
    strength: float = Form(1.0),
    x: Optional[int] = Form(None),
    y: Optional[int] = Form(None),
    w: Optional[int] = Form(None),
    h: Optional[int] = Form(None),
):
    img = _load_image(await image.read())
    crop = _parse_crop(x, y, w, h)
    try:
        result = _apply_with_crop(
            img, crop,
            lambda im: portrait_engine._run({"action": action, "strength": strength}, im),
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except RuntimeError as e:
        raise HTTPException(status_code=501, detail=str(e))
    return Response(content=_to_png(result), media_type="image/png",
                    headers={"X-Output-Name": _save(result)})
