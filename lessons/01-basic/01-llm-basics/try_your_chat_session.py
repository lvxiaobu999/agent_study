"""和真实模型自由聊几句，用上你写的 ChatSession（做完作业再运行）。

自测只检查"发给模型的历史对不对"。这个脚本让你自己来聊：先告诉它一个数字，
多聊几轮，等最早的消息被裁剪掉之后，再看它还记不记得。

运行：
    uv run python lessons/01-basic/01-llm-basics/try_your_chat_session.py
"""

from __future__ import annotations

from agentkit.config import get_client, get_settings, run_example

from exercise_b01 import ChatSession

EXIT_WORDS = {"exit", "quit", "q"}


def main() -> None:
    """入口：建一个最多保留 6 条消息的会话，在命令行里一问一答地聊。"""
    settings = get_settings()
    print(f"连接 {settings.base_url}，模型 {settings.model}")
    session = ChatSession(
        get_client(settings), settings.model, "你是一个简洁的助手，回答不超过 50 字。", max_messages=6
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
