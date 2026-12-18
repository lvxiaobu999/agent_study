r"""demo 02：一次完整的工具调用回合。

【关键知识点】先读这一段，再往下看代码
======================================

一次工具调用 = 两次模型请求，中间夹着一次函数执行。请对照下面的步骤读代码。

[0] 发请求时多传了工具说明书

    model.complete(messages, tools=TOOL_SCHEMAS)
    内部等于 client.chat.completions.create(model=..., messages=..., tools=TOOL_SCHEMAS, tool_choice="auto")

    tools        说明书列表，格式见 demo 01。不传，模型就不知道有工具可用
    tool_choice  "auto"      由模型自己决定用不用工具（最常用）
                 "none"      不许调用工具
                 "required"  必须调用工具
                 {"type": "function", "function": {"name": "get_weather"}}   指定调用这一个

[1] 第一次请求的返回值：模型"想调用工具"时长什么样

    原始 response（SDK 返回的 ChatCompletion）里，关键部分是这样：

    {
      "choices": [{
        "finish_reason": "tool_calls",          不再是 "stop"
        "message": {
          "role": "assistant",
          "content": null,                      没有正文
          "tool_calls": [{
            "id": "call_abc123",                这次调用的编号，回传结果时要带上
            "type": "function",
            "function": {
              "name": "get_weather",
              "arguments": "{\"city\": \"北京\"}"
            }
          }]
        }
      }],
      "usage": {"prompt_tokens": 95, "completion_tokens": 12, "total_tokens": 107}
    }

    特别注意 arguments：它是一个 JSON 字符串，不是字典。模型本质上只是在生成文本，
    你要自己 json.loads(call.arguments) 才能拿到 {"city": "北京"}。

    agentkit.models.OpenAIChatModel.complete() 把上面的内容整理成一个 Turn 对象：
        turn.content      正文，这里是空串
        turn.tool_calls   ToolCall 列表。每个 ToolCall 有三个属性：
                             .id         对应上面的 id
                             .name       对应 function.name
                             .arguments  对应 function.arguments，仍然是 JSON 字符串
        turn.wants_tools  True 表示模型请求了工具

[2] 把"调用请求"原样放回历史

    messages.append(assistant_message(turn))
    生成的消息形如 {"role": "assistant", "content": "", "tool_calls": [...]}。
    模型必须看到自己"刚才说要调用什么"，才能理解后面的结果是谁的结果。

[3] 执行函数，结果用 role="tool" 的消息回传

    {"role": "tool", "tool_call_id": "call_abc123", "content": "{\"city\": \"北京\", ...}"}
     role          固定是 "tool"
     tool_call_id  对应 [1] 里的 id，一一配对
     content       结果的 JSON 字符串。必须是字符串，不能直接放字典

    模型请求了几个工具，就必须回传几条 tool 消息，顺序一一对应。

[4] 第二次请求：不再传 tools，模型根据结果作答

    final = model.complete(messages)
    这次 finish_reason 是 "stop"，final.content 是给用户的最终回答。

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

# 发给模型的"工具说明书"，格式见 demo 01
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
    """完整走一遍工具调用的回合：模型请求调用工具，程序执行并把结果回传，模型给出最终回答。

    参数：
        model    模型，ChatModel 接口。传真实模型或测试用的假模型都可以
        question 用户的问题
        say      怎么输出过程，默认是 print。测试时换成收集到列表里的函数

    返回：
        模型的最终回答。模型如果判断不需要工具，就直接返回它的回答，这时只调用了一次模型。

    这就是 README 第 2 节"六步回合"的代码形式，每一步对应代码里的 [0] 到 [4]。
    第 4 课的 Agent 循环，就是把这个函数放进一个可以循环多轮的 while 里。
    """
    messages: list[Message] = [{"role": "user", "content": question}]

    # [0] 第 1 轮：把工具说明书一起发过去。模型自己决定调不调用、调用哪个、参数是什么。
    turn = model.complete(messages, tools=TOOL_SCHEMAS)
    if not turn.wants_tools:
        say(f"模型没有调用工具，直接回答：{turn.content}")
        return turn.content

    # [1] 每个 ToolCall 有 .id / .name / .arguments，其中 arguments 是 JSON 字符串
    for call in turn.tool_calls:
        say(f"[模型请求调用工具] {call.name}({call.arguments})")

    # [2] 模型的"调用请求"本身也是历史的一部分，必须原样放回去。
    messages.append(assistant_message(turn))

    # [3] 你的程序真正执行工具。结果用 role="tool" 的消息回传，tool_call_id 说明这是哪次调用的结果。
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

    say("[第 2 轮发给模型的历史]")
    say(json.dumps(messages, ensure_ascii=False, indent=2))

    # [4] 第 2 轮：模型看到了工具结果，给出最终回答。这次不需要再传 tools。
    final = model.complete(messages)
    say(f"[最终回答] {final.content}")
    return final.content


def main() -> None:
    """入口：用同一个模型问两个问题，一个需要调用工具，一个不需要。"""
    settings = get_settings()
    model = OpenAIChatModel(get_client(settings), settings.model)
    print("=== 问题一：需要调用工具 ===")
    run_tool_roundtrip(model, "北京今天天气怎么样？")
    print("\n=== 问题二：不需要调用工具 ===")
    run_tool_roundtrip(model, "用一句话介绍你自己")


if __name__ == "__main__":
    run_example(main)
