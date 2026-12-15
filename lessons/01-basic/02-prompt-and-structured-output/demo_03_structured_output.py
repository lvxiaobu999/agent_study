"""demo 03：结构化输出——让模型的输出变成程序能直接用的数据。

运行：
    uv run python lessons/01-basic/02-prompt-and-structured-output/demo_03_structured_output.py
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any, Literal

from openai import OpenAI
from pydantic import BaseModel, Field, ValidationError

from agentkit.config import get_client, get_settings, run_example
from agentkit.models import Message

FEEDBACK = """点"提交订单"之后页面一直转圈，等了快一分钟弹出"网络异常"。
用的安卓小米 14，App 是昨天刚更新的 5.0 版本。订单页其他按钮都正常。"""


class BugReport(BaseModel):
    title: str = Field(description="一句话概括问题")
    severity: Literal["低", "中", "高"]
    reproduce_steps: list[str]
    suspected_component: str


SYSTEM_PROMPT = "你是 Bug 分诊助手。只输出一个 JSON 对象，不要输出任何解释、不要用 Markdown 代码块。"


def build_messages(feedback: str) -> list[Message]:
    schema = json.dumps(BugReport.model_json_schema(), ensure_ascii=False)
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"用户反馈：\n<feedback>\n{feedback}\n</feedback>\n\n"
                f"请按下面的 JSON Schema 提取为一个对象：\n{schema}"
            ),
        },
    ]


def json_object_in(text: str) -> dict[str, Any]:
    """从一段文字里取出第一个 JSON 对象，兼容模型用 ```json 代码块包起来的情况。"""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end < start:
        raise ValueError("输出里找不到 JSON 对象")
    return json.loads(text[start : end + 1])


def extract_bug_report(
    client: OpenAI,
    model: str,
    feedback: str = FEEDBACK,
    max_retries: int = 2,
    say: Callable[..., Any] = print,
) -> BugReport:
    messages = build_messages(feedback)
    for attempt in range(1, max_retries + 2):
        # response_format 告诉模型"请输出合法 JSON"，但不保证内容符合我们的结构
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0,
            response_format={"type": "json_object"},
        )
        reply = response.choices[0].message.content or ""
        say(f"----- 第 {attempt} 次输出 -----\n{reply}")

        try:
            report = BugReport.model_validate(json_object_in(reply))
        except (ValueError, ValidationError) as exc:
            problem = exc.errors()[0]["msg"] if isinstance(exc, ValidationError) else str(exc)
            say(f"校验失败：{problem}，把问题告诉模型，让它重来一次\n")
            messages.append({"role": "assistant", "content": reply})
            messages.append(
                {"role": "user", "content": f"上面的输出不符合要求：{problem}。请修正后重新输出，只输出 JSON 对象。"}
            )
            continue

        say(f"校验通过：{report.model_dump_json()}\n")
        return report
    raise RuntimeError(f"重试 {max_retries} 次后仍然拿不到合法输出")


def main() -> None:
    settings = get_settings()
    report = extract_bug_report(get_client(settings), settings.model)
    print("最终结果：")
    print(report.model_dump_json(indent=2, ensure_ascii=False))


if __name__ == "__main__":
    run_example(main)
