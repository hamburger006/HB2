"""模型接口层（统一抽象）。

设计目标：把「能力」与「具体模型/后端」解耦，支持：
1. 每个能力对应一个 Engine，Engine 描述自己的依赖、硬件需求、加载状态；
2. 懒加载：首次调用时才真正加载模型，避免启动时拖慢；
3. 状态可查询：依赖是否安装、模型文件是否就位、当前是否已加载；
4. 优雅降级：依赖/模型缺失时返回清晰的错误信息，而不是崩溃。

这样「模型接口」本身就是一个可扩展的能力注册中心，
后续接入新模型（如 Step1X-Edit、SDXL、FLUX）只需新增 Engine 并注册即可。
"""
from __future__ import annotations

import importlib.util
import threading
from dataclasses import dataclass, field
from typing import Callable, Optional


@dataclass
class Engine:
    """一个 AI 能力的元信息 + 加载/执行回调。"""

    id: str
    name: str
    description: str
    # 依赖的 Python 包名 -> import 名（用于检测是否安装）
    deps: dict[str, str] = field(default_factory=dict)
    # 模型文件（相对 MODELS_DIR 的相对路径或 huggingface repo id），用于检测是否就位
    model_hint: str = ""
    # 硬件建议
    gpu_required: bool = False
    gpu_recommended: bool = False
    # 懒加载函数：无参，返回任意可调用对象（pipeline/函数）
    loader: Optional[Callable[[], object]] = None
    # 运行时状态
    _model: Optional[object] = None
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def load(self) -> object:
        """懒加载模型（线程安全，只加载一次）。"""
        if self._model is not None:
            return self._model
        with self._lock:
            if self._model is not None:
                return self._model
            if self.loader is None:
                raise RuntimeError(f"能力 [{self.id}] 未配置加载器")
            self._model = self.loader()
            return self._model

    def reset(self) -> None:
        """卸载模型，释放显存。"""
        with self._lock:
            self._model = None

    def deps_installed(self) -> list[str]:
        """返回缺失的依赖名列表（空列表表示依赖齐全）。"""
        missing = []
        for pkg, mod in self.deps.items():
            if importlib.util.find_spec(mod) is None:
                missing.append(pkg)
        return missing

    def status(self) -> dict:
        missing = self.deps_installed()
        state = (
            "ready" if self._model is not None
            else "available" if not missing
            else "missing_deps"
        )
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "state": state,
            "loaded": self._model is not None,
            "missing_deps": missing,
            "gpu_required": self.gpu_required,
            "gpu_recommended": self.gpu_recommended,
            "model_hint": self.model_hint,
        }


class ModelRegistry:
    """能力注册中心（单例）。"""

    _engines: dict[str, Engine] = {}

    @classmethod
    def register(cls, engine: Engine) -> Engine:
        cls._engines[engine.id] = engine
        return engine

    @classmethod
    def get(cls, engine_id: str) -> Engine:
        if engine_id not in cls._engines:
            raise KeyError(f"未注册的能力: {engine_id}")
        return cls._engines[engine_id]

    @classmethod
    def all(cls) -> list[Engine]:
        return list(cls._engines.values())

    @classmethod
    def status_all(cls) -> list[dict]:
        return [e.status() for e in cls._engines.values()]
