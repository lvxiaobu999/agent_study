"""作业 B02：信息抽取器——把一段文字变成可靠的结构化数据。

把 TODO 的地方补全，然后运行自测（会直接调用真实模型）：

    uv run pytest lessons/01-basic/02-prompt-and-structured-output -q

全部通过，作业就算完成。要求见同目录的 exercise.md。
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Literal

from openai import OpenAI
from pydantic import BaseModel, Field, ValidationError

from agentkit.models import Message


class ExtractResult(BaseModel):
    """抽取结果。字段类型就是校验规则，不合规的数据会被拦下来。"""

    summary: str = Field(description="一句话总结")
    keywords: list[str] = Field(description="3 到 5 个关键词")
    sentiment: Literal["正面", "中性", "负面"]
    confidence: float = Field(ge=0, le=1, description="把握程度，0 到 1")


class OutputParseError(Exception):
    """模型的输出不是合法 JSON，或者不符合 ExtractResult 的结构。"""


def build_extraction_prompt(text: str) -> list[Message]:
    """TODO 1：构造消息，要求模型从 text 中抽取信息，并且只输出一个 JSON 对象。

    提示：把 ExtractResult 的 JSON Schema 放进提示词里，模型才知道要哪些字段。
    """
    ...


def parse_extraction(reply: str) -> ExtractResult:
    """TODO 2：把模型的回复解析成 ExtractResult，失败时抛出 OutputParseError。

    要能处理三种情况：纯 JSON、被 ```json 代码块包着的 JSON、JSON 前后带了解释性文字。
    """
    ...


def extract(
    client: OpenAI,
    model: str,
    text: str,
    max_retries: int = 2,
    say: Callable[..., Any] = print,
) -> ExtractResult:
    """TODO 3：调用真实模型并解析。解析失败时，把问题告诉模型让它重试，最多重试 max_retries 次。

    调用方式参照 demo 03 的 extract_bug_report：client.chat.completions.create(model=model, messages=messages, ...)。
    解析必须调用上面的 parse_extraction：测试会临时替换它，来模拟"模型的输出不合格"。
    say 用来打印模型的原始输出，方便你自己调试。
    重试耗尽仍然失败时，抛出 OutputParseError。
    """
    ...
