"""配置与客户端：读取 .env，创建 OpenAI 兼容的客户端。

这个文件是整个课程里唯一知道"用哪一家厂商、Key 是什么"的地方。其余代码只管调用
get_client() 和 get_settings()，换厂商时只改 .env，不改代码。

三个常用入口：
    get_settings()     读配置，得到一个 Settings
    get_client()       用配置创建 OpenAI 客户端
    run_example(main)  示例和脚本统一的入口，出错时打印看得懂的提示
"""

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
    """把 .env 文件里的变量加载进环境变量。

    从当前目录开始往上找 .env，所以在仓库根目录或任何子目录里运行都能找到。
    已经存在的环境变量优先，不会被 .env 覆盖。所以想临时换一个模型，
    在命令前面写 LLM_MODEL=另一个模型 就行，不用改文件。

    get_settings() 会自动调用它，一般不需要自己调。
    """
    load_dotenv(find_dotenv(usecwd=True), override=False)


@dataclass(frozen=True)
class Settings:
    """从 .env 读出来的三项配置，之后创建客户端要用的就是它们。

    属性：
        api_key   你的 API Key，来自 LLM_API_KEY。只放在内存里，不要打印、不要写进代码
        base_url  接口地址，来自 LLM_BASE_URL，没配就用智谱的地址（DEFAULT_BASE_URL）。
                  写到版本号那一级，例如 "https://open.bigmodel.cn/api/paas/v4"；
                  不要再带 /chat/completions，SDK 会自己拼上
        model     模型名，来自 LLM_MODEL，没配就用 DEFAULT_MODEL

    frozen=True 表示创建之后不能修改（settings.model = "x" 会报错），
    相当于 TypeScript 里的 readonly。
    """
    api_key: str
    base_url: str
    model: str


def get_settings() -> Settings:
    """读取配置：LLM_API_KEY / LLM_BASE_URL / LLM_MODEL，返回一个 Settings。

    调用时会先加载 .env。后两项没配就用默认值（智谱的地址和模型）。

    Key 没配好时不会返回一个残缺的对象，而是直接抛 RuntimeError，并且说明是哪一种情况：
        .env 里没有 LLM_API_KEY
        LLM_API_KEY 还是示例文件里的占位文字

    用法::

        settings = get_settings()
        print(settings.model)            # 现在用的是哪个模型
        client = get_client(settings)
    """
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
    """创建 OpenAI 兼容的客户端。智谱、DeepSeek、通义千问、OpenAI 用的是同一个客户端，
    连哪一家由 settings 里的 base_url 和 api_key 决定。

    参数：
        settings    配置。不传时自己调用 get_settings() 读取
        max_retries SDK 自动重试的次数，默认 2。连接失败、超时、408、409、429（请求太快或
                    余额不足）、5xx 会自动重试，间隔从 0.5 秒开始逐次翻倍，最长 8 秒。
                    Key 不对、模型名不存在这类错误不会重试，因为重试也没用。
                    这是"网络层面的重试"，和第 2 课"校验失败后让模型重新输出"是两回事
        timeout     一次请求最多等多少秒，默认 60。超时算这次失败，然后进入重试

    返回：
        OpenAI 客户端。真正发请求的是 client.chat.completions.create(...)，
        它的参数和返回值见第 1 课 demo 01 顶部的【关键知识点】。

    客户端可以重复使用：创建一次，之后发很多次请求都可以，不必每次新建。用法::

        client = get_client()                                   # 最常见
        client = get_client(get_settings())                     # 和上一行等价
        client = get_client(settings, max_retries=0, timeout=20.0)   # 不想等重试时
    """
    settings = settings or get_settings()
    return OpenAI(
        api_key=settings.api_key,
        base_url=settings.base_url,
        max_retries=max_retries,
        timeout=timeout,
    )


def run_example(main: Callable[[], object]) -> None:
    """示例和脚本统一的入口：出错时打印一两行看得懂的提示，而不是甩出一整屏报错。

    参数：
        main  入口函数，不需要参数，例如 run_example(main)

    它只处理两类错误，处理后以退出码 1 结束程序；其他异常原样往上抛，让你能看到完整的报错：
        RuntimeError  配置问题，例如 .env 里没有 Key。打印 "[配置问题] …"
        APIError      调用模型失败，例如 Key 不对、模型名不存在、网络不通。
                      打印 "[调用模型失败] …"，并告诉你去哪里排查

    用法固定是三行::

        def main() -> None: ...
        if __name__ == "__main__":
            run_example(main)
    """
    try:
        main()
    except RuntimeError as exc:
        print(f"\n[配置问题] {exc}", file=sys.stderr)
        raise SystemExit(1) from None
    except APIError as exc:
        print(f"\n[调用模型失败] {type(exc).__name__}: {exc}", file=sys.stderr)
        print("排查思路见 docs/setup.md 的「常见问题」，以及 B01 的「常见报错速查」。", file=sys.stderr)
        raise SystemExit(1) from None
