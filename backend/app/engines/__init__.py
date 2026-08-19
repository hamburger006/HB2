"""engines 包：AI 能力的具体实现，统一在 import 时注册到 ModelRegistry。"""
from . import (  # noqa: F401
    enhance,
    filters,
    scenes,
    portrait,
    remove_bg,
    upscale,
    inpaint,
    text2img,
    instruct_edit,
)
