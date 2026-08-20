"""AI 自动修图软件 —— 后端入口。

启动方式（在 backend/ 目录下）：
    uvicorn app.main:app --host 0.0.0.0 --port 8000

启动后访问 http://localhost:8000 即为前端界面。
"""
from __future__ import annotations

from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import auth, engines  # noqa: F401  engines 触发引擎注册
from .config import BASE_DIR
from .routes import models, tasks, presets, custom_models, batch, admin as admin_routes
from .routes import auth as auth_routes
from .routes.auth import require_user, require_quota

# 初始化数据库（用户表 + 默认管理员）
auth.init_db()

app = FastAPI(title="AI 自动修图软件", version="0.3.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# 认证/管理员路由（公开，不需要登录）
app.include_router(auth_routes.router)
app.include_router(admin_routes.router)

# 业务 API：需要登录后才能使用
# AI 处理类（增强/抠图/超分/擦除/文生图/指令编辑/人像/滤镜/场景）扣减每日额度
app.include_router(tasks.router, dependencies=[Depends(require_quota)])
app.include_router(presets.router, dependencies=[Depends(require_quota)])
# 查询/管理类（模型状态、模型管理）仅需登录，不扣额度
app.include_router(models.router, dependencies=[Depends(require_user)])
app.include_router(custom_models.router, dependencies=[Depends(require_user)])
# 批量打包下载（仅登录，不扣额度）
app.include_router(batch.router)

# 前端静态文件
FRONTEND_DIR = Path(BASE_DIR) / "frontend"
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
def index():
    index_file = FRONTEND_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return {"message": "AI 自动修图软件后端已启动，前端文件缺失"}


@app.get("/api/health")
def health():
    return {"status": "ok"}
