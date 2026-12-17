"""作业 B02：信息抽取器——把一段文字变成可靠的结构化数据。

把 TODO 的地方补全，然后运行自测（会直接调用真实模型）：

    uv run pytest lessons/01-basic/02-prompt-and-structured-output -q

全部通过，作业就算完成。要求见同目录的 exercise.md。
"""

from __future__ import annotations

from collections.abc import Callable
import json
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
    schema = json.dumps(ExtractResult.model_json_schema(), ensure_ascii=False)

    messages = [
        {"role": "system", "content": "你是一个信息抽取助手。只输出一个 JSON 对象，不要输出任何解释、不要用 Markdown 代码块。"},
        {"role": "user", "content": f"请从下面的文本中抽取信息，并严格按照以下 JSON Schema 输出：{schema}\n\n文本：{text}"}
    ]

    return messages


def json_object_in(text: str) -> dict[str, Any]:
    """从一段文字里取出第一个 JSON 对象，兼容模型用 ```json 代码块包起来的情况。"""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end < start:
        raise ValueError("输出里找不到 JSON 对象")
    return json.loads(text[start : end + 1])

def parse_extraction(reply: str) -> ExtractResult:
    """TODO 2：把模型的回复解析成 ExtractResult，失败时抛出 OutputParseError。

    要能处理三种情况：纯 JSON、被 ```json 代码块包着的 JSON、JSON 前后带了解释性文字。
    """
    try:
        # 提取 JSON 对象
        json_str = json_object_in(reply)
        # 解析为 ExtractResult
        result = ExtractResult.model_validate(json_str)
        return result
    except (ValueError, ValidationError) as exc:
        raise OutputParseError(f"解析失败：{exc}") from exc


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
    messages = build_extraction_prompt(text)
    for attempt in range(1, max_retries + 2):
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0,
            response_format={"type": "json_object"},
        )

        reply = response.choices[0].message.content or ""
        say(f"----- 第 {attempt} 次输出 -----\n{reply}")

        try:
            result = parse_extraction(reply)
            return result
        except OutputParseError as exc:
            say(f"解析失败{attempt}：{exc}，把问题告诉模型，让它重来一次\n")
            messages.append({"role": "assistant", "content": reply})
            messages.append(
                {"role": "user", "content": f"上面的输出不符合要求：{exc}。请修正后重新输出，只输出 JSON 对象。"}
            )
