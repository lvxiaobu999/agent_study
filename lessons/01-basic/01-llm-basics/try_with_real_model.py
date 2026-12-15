"""用真实模型和你写的 ChatSession 聊两句（做完作业再运行）。

运行：
    uv run python lessons/01-basic/01-llm-basics/try_with_real_model.py
"""

from __future__ import annotations

from agentkit.config import run_example
from agentkit.models import OpenAIChatModel

from exercise_b01 import ChatSession

EXIT_WORDS = {"exit", "quit", "q"}


def main() -> None:
    session = ChatSession(
        OpenAIChatModel.from_env(), "你是一个简洁的助手，回答不超过 50 字。", max_messages=6
    )
    print("输入 exit 退出。历史最多保留 6 条消息，多聊几轮，观察它什么时候开始忘记。\n")
    while True:
        user_text = input("你> ").strip()
        if user_text.lower() in EXIT_WORDS:
            return
        if not user_text:
            continue
        print(f"助手> {session.ask(user_text)}")
        print(f"      [历史里现在有 {len(session.messages)} 条消息]\n")


if __name__ == "__main__":
    run_example(main)
