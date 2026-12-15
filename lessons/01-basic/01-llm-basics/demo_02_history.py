"""demo 02：多轮对话——"记忆"是你自己维护的。

运行：
    uv run python lessons/01-basic/01-llm-basics/demo_02_history.py
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from openai import OpenAI

from agentkit.config import get_client, get_settings, run_example
from agentkit.models import Message

SYSTEM_PROMPT = "你是一个简洁的技术助手，回答不超过 80 字。"
EXIT_WORDS = {"exit", "quit", "q"}


def chat_loop(
    client: OpenAI,
    model: str,
    ask: Callable[[str], str] = input,
    say: Callable[..., Any] = print,
) -> list[Message]:
    """运行一个多轮对话，返回结束时的完整历史。"""
    messages: list[Message] = [{"role": "system", "content": SYSTEM_PROMPT}]
    say("输入 exit 退出。先告诉它一个数字，再问它'我刚才说的数字是多少'，看看它记不记得。")
    while True:
        user_text = ask("你> ").strip()
        if user_text.lower() in EXIT_WORDS:
            return messages
        if not user_text:
            continue

        # 1. 用户说的话进历史
        messages.append({"role": "user", "content": user_text})

        # 2. 把"到目前为止的完整历史"发给模型。模型自己什么都不记得。
        response = client.chat.completions.create(model=model, messages=messages)
        reply = response.choices[0].message.content or ""

        # 3. 模型的回复也要进历史。
        #    做个实验：注释掉下面这一行再运行，它就会"失忆"。
        messages.append({"role": "assistant", "content": reply})

        say(f"助手> {reply}")
        say(f"      [历史里现在有 {len(messages)} 条消息]")
        say()


def main() -> None:
    settings = get_settings()
    chat_loop(get_client(settings), settings.model)


if __name__ == "__main__":
    run_example(main)
