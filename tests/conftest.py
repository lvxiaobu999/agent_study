"""测试辅助：按路径加载课程里的示例文件，并提供离线的假模型。"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

import pytest
from mock_llm import MockLLM

ROOT = Path(__file__).resolve().parents[1]
LESSONS = ROOT / "lessons"


def load_module(path: Path) -> Any:
    """把一个 .py 文件当模块加载（课程目录名带连字符，不能直接 import）。"""
    spec = importlib.util.spec_from_file_location(f"lesson_{path.parent.name}_{path.stem}", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def mock_llm() -> Any:
    """用法：mock_llm(["第一条回复", {"tool_calls": [...]}]) 返回一个 MockLLM。"""

    def make(script: list[Any], model: str = "mock-model", **kwargs: Any) -> MockLLM:
        return MockLLM(script, model, **kwargs)

    return make
