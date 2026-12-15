"""demo 02：一次完整的工具调用回合。

运行：
    uv run python lessons/01-basic/03-tool-calling/demo_02_tool_call_roundtrip.py
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from agentkit.config import get_client, get_settings, run_example
from agentkit.models import ChatModel, Message, OpenAIChatModel, assistant_message


def get_weather(city: str) -> dict[str, str]:
    """查询某个城市当前的天气。"""
    fake = {"北京": {"天气": "晴", "气温": "25"}, "上海": {"天气": "小雨", "气温": "18"}}
    return {"city": city, **fake.get(city, {"天气": "未知", "气温": "未知"})}


def add(a: float, b: float) -> float:
    """计算两个数相加的结果。"""
    return a + b


# 程序里真正能执行的函数，按名字索引
TOOL_FUNCTIONS: dict[str, Callable[..., Any]] = {"get_weather": get_weather, "add": add}

# 发给模型的"工具说明书"
TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "查询某个城市当前的天气。用户问到天气、气温时调用。",
            "parameters": {
                "type": "object",
                "properties": {"city": {"type": "string", "description": "城市名，例如：北京"}},
                "required": ["city"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "add",
            "description": "计算两个数相加。",
            "parameters": {
                "type": "object",
                "properties": {"a": {"type": "number"}, "b": {"type": "number"}},
                "required": ["a", "b"],
            },
        },
    },
]


def run_tool_roundtrip(model: ChatModel, question: str, say: Callable[..., Any] = print) -> str:
    messages: list[Message] = [{"role": "user", "content": question}]

    # 第 1 轮：把工具说明书一起发过去。模型自己决定调不调用、调用哪个、参数是什么。
    turn = model.complete(messages, tools=TOOL_SCHEMAS)
    if not turn.wants_tools:
        say(f"模型没有调用工具，直接回答：{turn.content}")
        return turn.content

    for call in turn.tool_calls:
        say(f"[模型请求调用工具] {call.name}({call.arguments})")

    # 模型的"调用请求"本身也是历史的一部分，必须放回去。
    messages.append(assistant_message(turn))

    # 你的程序真正执行工具。结果用 role="tool" 的消息回传，tool_call_id 说明这是哪次调用的结果。
    for call in turn.tool_calls:
        arguments = json.loads(call.arguments)
        result = TOOL_FUNCTIONS[call.name](**arguments)
        say(f"[程序执行结果] {result}")
        messages.append(
            {
                "role": "tool",
                "tool_call_id": call.id,
                "content": json.dumps(result, ensure_ascii=False),
            }
        )

    # 第 2 轮：模型看到了工具结果，给出最终回答。
    final = model.complete(messages)
    say(f"[最终回答] {final.content}")
    return final.content


def main() -> None:
    settings = get_settings()
    model = OpenAIChatModel(get_client(settings), settings.model)
    print("=== 问题一：需要调用工具 ===")
    run_tool_roundtrip(model, "北京今天天气怎么样？")
    print("\n=== 问题二：不需要调用工具 ===")
    run_tool_roundtrip(model, "用一句话介绍你自己")


if __name__ == "__main__":
    run_example(main)
