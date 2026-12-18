"""用真实模型试一试你自己写的 ToolRegistry（做完作业再运行）。

运行：
    uv run python lessons/01-basic/03-tool-calling/try_your_registry.py
"""

from __future__ import annotations

import json
from typing import Annotated

from agentkit.config import get_settings, run_example
from agentkit.models import ChatModel, Message, OpenAIChatModel, assistant_message

from exercise_b03 import ToolRegistry

registry = ToolRegistry()


@registry.register
def add(a: float, b: float) -> float:
    """计算两个数相加。"""

    return a + b


@registry.register
def get_weather(city: Annotated[str, "城市名，例如：北京"] = "北京") -> dict[str, str]:
    """查询某个城市当前的天气。用户问到天气、气温时调用。"""

    return {"city": city, "天气": "晴", "气温": "25"}


def run(model: ChatModel, question: str, tools: ToolRegistry) -> str:
    """用真实模型和你写的注册表，走完一次工具调用回合，并把每一步打印出来。

    参数：
        model    真实模型
        question 用户的问题
        tools    你在作业里写的 ToolRegistry

    返回：
        模型的最终回答。模型没有调用工具时，就是它的直接回答。
    """
    print("发给模型的工具清单：")
    for tool in tools.to_openai_tools():
        print(json.dumps(tool, ensure_ascii=False))
    print()

    messages: list[Message] = [{"role": "user", "content": question}]
    turn = model.complete(messages, tools=tools.to_openai_tools())
    if not turn.wants_tools:
        print(f"模型没有调用工具，直接回答：{turn.content}")
        return turn.content

    print("模型的调用请求：")
    for call in turn.tool_calls:
        print(f"  {call.name}({call.arguments})")

    messages.append(assistant_message(turn))
    for call in turn.tool_calls:
        result = tools.call(call)
        print(f"  执行结果：{result}")
        messages.append({"role": "tool", "tool_call_id": call.id, "content": result})

    final = model.complete(messages)
    print(f"\n最终回答：{final.content}")
    return final.content


def main() -> None:
    """入口：打印连接信息，读入问题，然后走一遍工具调用回合。"""
    settings = get_settings()
    print(f"连接 {settings.base_url}，模型 {settings.model}")
    question = input("问点什么（例如：北京天气怎么样？再帮我算 1287 加 343）> ").strip()
    run(OpenAIChatModel.from_env(), question, registry)


if __name__ == "__main__":
    run_example(main)
