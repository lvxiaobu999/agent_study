"""demo 01：同一个任务，两种 Prompt，看看差别有多大。

运行：
    uv run python lessons/01-basic/02-prompt-and-structured-output/demo_01_prompt_anatomy.py
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from openai import OpenAI

from agentkit.config import get_client, get_settings, run_example

FEEDBACK = """登录页在 Safari 上点"登录"没反应，控制台报 TypeError。
Chrome 正常。我是 iPhone 15，系统 18.2，App 版本 3.2.1。"""

WEAK_PROMPT = "分析一下这个用户反馈。"

STRONG_PROMPT = """你是前端团队的 Bug 分诊助手。请根据用户反馈判断问题。

要求：
1. 只根据反馈里的信息判断，不要臆测。
2. 信息不足的地方明确写"信息不足"。
3. 按下面的格式输出：

问题概括：<一句话>
可能原因：<1 到 3 条>
严重程度：<低 / 中 / 高>，理由：<一句话>
还需要向用户确认：<列表，没有就写"无">"""


def analyze(client: OpenAI, model: str, prompt: str, feedback: str = FEEDBACK) -> str:
    """用给定的 Prompt 分析反馈，返回模型的原始回复。"""
    messages = [
        {"role": "user", "content": f"{prompt}\n\n用户反馈：\n<feedback>\n{feedback}\n</feedback>"},
    ]
    response = client.chat.completions.create(model=model, messages=messages, temperature=0.2)
    return response.choices[0].message.content or ""


def compare(client: OpenAI, model: str, say: Callable[..., Any] = print) -> tuple[str, str]:
    weak = analyze(client, model, WEAK_PROMPT)
    strong = analyze(client, model, STRONG_PROMPT)
    say(f"===== 弱 Prompt：{WEAK_PROMPT} =====\n{weak}\n")
    say(f"===== 强 Prompt =====\n{STRONG_PROMPT}\n\n----- 结果 -----\n{strong}")
    return weak, strong


def main() -> None:
    settings = get_settings()
    compare(get_client(settings), settings.model)


if __name__ == "__main__":
    run_example(main)
