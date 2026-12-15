"""demo 03：流式输出——让回答一个字一个字地出现。

运行：
    uv run python lessons/01-basic/01-llm-basics/demo_03_stream.py "用 150 字介绍 Vue 的响应式原理"
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from typing import Any

from openai import OpenAI

from agentkit.config import get_client, get_settings, run_example
from agentkit.models import Message

DEFAULT_QUESTION = "用 150 字介绍 Vue 的响应式原理"


def stream_reply(
    client: OpenAI,
    model: str,
    messages: list[Message],
    emit: Callable[[str], Any],
) -> str:
    """流式请求一次：每收到一小段文字就调用 emit(piece)，最后返回拼好的完整回复。"""
    stream = client.chat.completions.create(model=model, messages=messages, stream=True)
    pieces: list[str] = []
    for chunk in stream:
        # 流的末尾可能有只携带用量信息的空块，choices 是空的，要跳过
        if not chunk.choices:
            continue
        piece = chunk.choices[0].delta.content
        if piece:
            pieces.append(piece)
            emit(piece)
    return "".join(pieces)


def main() -> None:
    question = " ".join(sys.argv[1:]) or DEFAULT_QUESTION
    settings = get_settings()
    messages: list[Message] = [{"role": "user", "content": question}]

    print(f"你> {question}")
    print("助手> ", end="", flush=True)
    full_reply = stream_reply(
        get_client(settings), settings.model, messages, lambda piece: print(piece, end="", flush=True)
    )
    print(f"\n\n[完整回复共 {len(full_reply)} 字符]")


if __name__ == "__main__":
    run_example(main)
