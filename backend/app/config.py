"""全局配置：路径、设备、模型目录等。"""
from __future__ import annotations

import os
from pathlib import Path

# 项目根目录（backend/ 的上一级）
BASE_DIR = Path(__file__).resolve().parent.parent.parent
# 模型缓存目录：优先用环境变量，默认放在项目根目录下 models/
MODELS_DIR = Path(os.environ.get("AI_RETOUCH_MODELS_DIR", BASE_DIR / "models"))
# 上传/输出临时目录
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
OUTPUT_DIR = DATA_DIR / "outputs"

for _d in (MODELS_DIR, UPLOAD_DIR, OUTPUT_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# 推理设备：优先 cuda，其次 mps（苹果），最后 cpu
def resolve_device() -> str:
    import importlib.util

    if importlib.util.find_spec("torch") is not None:
        import torch

        if torch.cuda.is_available():
            return "cuda"
        if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
            return "mps"
    return "cpu"


DEVICE = resolve_device()
