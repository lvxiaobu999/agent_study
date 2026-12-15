"""demo 01：最小的一次大模型调用。

运行：
    uv run python lessons/01-basic/01-llm-basics/demo_01_hello.py
"""

from __future__ import annotations

from openai import OpenAI

from agentkit.config import get_client, get_settings, run_example
from agentkit.models import Message


def hello(client: OpenAI, model: str) -> None:
    # 第 1 步：准备消息。模型没有记忆，每次都要把完整对话发给它。
    messages: list[Message] = [
        {"role": "system", "content": "你是一个简洁的技术助手，回答不超过 50 字。"},
        {"role": "user", "content": "用一句话解释什么是 Token？"},
    ]

    # 第 2 步：发请求。这一行会阻塞，直到模型把整段回答生成完。
    response = client.chat.completions.create(model=model, messages=messages)

    # 第 3 步：取结果。choices 是一个列表，平时只会有一个选项。
    choice = response.choices[0]
    usage = response.usage

    print("模型回复：")
    print(choice.message.content)
    print()
    print(f"结束原因 finish_reason = {choice.finish_reason}")
    print(f"Token 用量：输入 {usage.prompt_tokens} + 输出 {usage.completion_tokens} = {usage.total_tokens}")


def main() -> None:
    # 第 0 步：读配置、建客户端。base_url + api_key 决定"连哪一家厂商"。
    settings = get_settings()
    print(f"连接 {settings.base_url}，模型 {settings.model}\n")
    hello(get_client(settings), settings.model)


if __name__ == "__main__":
    run_example(main)
