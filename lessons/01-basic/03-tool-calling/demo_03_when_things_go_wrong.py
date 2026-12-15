"""demo 03：当模型"说错"的时候——为什么执行工具的代码永远不能崩溃。

这个示例不调用模型，不需要 API Key。
运行：
    uv run python lessons/01-basic/03-tool-calling/demo_03_when_things_go_wrong.py
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from agentkit.models import ToolCall


def get_weather(city: str) -> dict[str, str]:
    return {"city": city, "天气": "晴"}


def query_db(sql: str) -> dict[str, str]:
    raise RuntimeError("数据库连不上")


TOOLS: dict[str, Callable[..., Any]] = {"get_weather": get_weather, "query_db": query_db}

BAD_CALLS: list[ToolCall] = [
    ToolCall(id="c1", name="get_wether", arguments='{"city": "北京"}'),  # 工具名拼错
    ToolCall(id="c2", name="get_weather", arguments="{city: 北京}"),  # 不是合法 JSON
    ToolCall(id="c3", name="get_weather", arguments="{}"),  # 缺少必填参数
    ToolCall(id="c4", name="query_db", arguments='{"sql": "select 1"}'),  # 工具自己报错
]


def call_naively(call: ToolCall, tools: dict[str, Callable[..., Any]]) -> str:
    """不兜底的版本：任何一处出错都会让整个程序崩溃。"""
    function = tools[call.name]
    result = function(**json.loads(call.arguments))
    return json.dumps(result, ensure_ascii=False)


def call_safely(call: ToolCall, tools: dict[str, Callable[..., Any]]) -> str:
    """工程上正确的版本：把每一种失败都变成一段文字，回传给模型，让它有机会自己纠正。"""
    if call.name not in tools:
        return f"错误：没有名为 {call.name} 的工具。可用的工具：{', '.join(tools)}"
    try:
        arguments = json.loads(call.arguments or "{}")
    except json.JSONDecodeError as exc:
        return f"错误：arguments 不是合法 JSON（{exc.msg}）。原始内容：{call.arguments}"
    try:
        result = tools[call.name](**arguments)
    except Exception as exc:  # noqa: BLE001  工具内部什么都可能出错，这里必须兜底
        return f"错误：工具 {call.name} 执行失败（{type(exc).__name__}: {exc}）"
    return json.dumps(result, ensure_ascii=False, default=str)


def main() -> None:
    for call in BAD_CALLS:
        print(f"模型请求：{call.name}({call.arguments})")
        try:
            print(f"  不兜底：{call_naively(call, TOOLS)}")
        except Exception as exc:  # noqa: BLE001
            print(f"  不兜底：程序崩溃，抛出 {type(exc).__name__}: {exc}")
        print(f"  兜底后：{call_safely(call, TOOLS)}")
        print()


if __name__ == "__main__":
    main()
