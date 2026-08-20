"""批量处理：结果打包下载（不扣额度）。"""
from __future__ import annotations

import io
import zipfile

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import Response

from .auth import require_user

router = APIRouter(prefix="/api/batch", tags=["batch"], dependencies=[Depends(require_user)])


@router.post("/zip")
async def batch_zip(files: list[UploadFile] = File(...)):
    """接收多张结果图，打包为 zip 返回。"""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for i, f in enumerate(files):
            data = await f.read()
            zf.writestr(f"result_{i + 1:02d}.png", data)
    buf.seek(0)
    return Response(
        content=buf.read(), media_type="application/zip",
        headers={"Content-Disposition": "attachment; filename=results.zip"},
    )
