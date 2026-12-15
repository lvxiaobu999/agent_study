"""配置与客户端：读取 .env，创建 OpenAI 兼容的客户端。"""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from dataclasses import dataclass

from dotenv import find_dotenv, load_dotenv
from openai import APIError, OpenAI

# 默认按智谱 GLM 配置；换厂商时改 .env 里的 LLM_BASE_URL / LLM_MODEL 即可。
DEFAULT_BASE_URL = "https://open.bigmodel.cn/api/paas/v4"
DEFAULT_MODEL = "glm-4.7-flash"

_PLACEHOLDER = "把这里换成"


def load_env() -> None:
    """从当前目录向上查找 .env 并加载。已存在的环境变量优先，不会被 .env 覆盖。"""
    load_dotenv(find_dotenv(usecwd=True), override=False)


@dataclass(frozen=True)
class Settings:
    api_key: str
    base_url: str
    model: str


def get_settings() -> Settings:
    """读取 LLM_API_KEY / LLM_BASE_URL / LLM_MODEL，任何一步没配置好都给出明确提示。"""
    load_env()
    api_key = os.environ.get("LLM_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError(
            "没有找到 LLM_API_KEY。请把 .env.example 复制为 .env，并填入你的 API Key。"
        )
    if _PLACEHOLDER in api_key:
        raise RuntimeError("LLM_API_KEY 还是 .env.example 里的占位文字，请换成你真实的 Key。")
    return Settings(
        api_key=api_key,
        base_url=os.environ.get("LLM_BASE_URL", "").strip() or DEFAULT_BASE_URL,
        model=os.environ.get("LLM_MODEL", "").strip() or DEFAULT_MODEL,
    )


def get_client(settings: Settings | None = None, *, max_retries: int = 2, timeout: float = 60.0) -> OpenAI:
    """创建客户端。智谱、DeepSeek、通义千问、OpenAI 都兼容同一套接口。"""
    settings = settings or get_settings()
    return OpenAI(
        api_key=settings.api_key,
        base_url=settings.base_url,
        max_retries=max_retries,
        timeout=timeout,
    )


def run_example(main: Callable[[], object]) -> None:
    """示例和脚本统一的入口：出错时打印一两行看得懂的提示，而不是甩出一整屏报错。"""
    try:
        main()
    except RuntimeError as exc:
        print(f"\n[配置问题] {exc}", file=sys.stderr)
        raise SystemExit(1) from None
    except APIError as exc:
        print(f"\n[调用模型失败] {type(exc).__name__}: {exc}", file=sys.stderr)
        print("排查思路见 docs/setup.md 的「常见问题」，以及 B01 的「常见报错速查」。", file=sys.stderr)
        raise SystemExit(1) from None
