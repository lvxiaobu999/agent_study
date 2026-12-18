"""demo 03：当模型"说错"的时候——为什么执行工具的代码永远不能崩溃。

【关键知识点】先读这一段，再往下看代码
======================================

[1] ToolCall：模型发出的一次工具调用请求，有三个属性

    call.id          这次调用的编号。回传结果时，放进 tool 消息的 tool_call_id
    call.name        模型想调用的工具名。可能是不存在的名字（幻觉）
    call.arguments   参数，JSON 字符串。可能不是合法 JSON，也可能缺必填项

    这三个值全部来自模型，全部不可信。

[2] 四种常见的"说错"，以及不兜底时各会抛什么异常

    工具名拼错                  -> KeyError
    arguments 不是合法 JSON     -> json.JSONDecodeError（ValueError 的子类）
    缺必填参数、多传了参数      -> TypeError
    工具自己报错                -> 任意异常，例如 RuntimeError

[3] call_safely 的结构：先校验，再执行，每一类失败都返回一段文字

    1. 工具名存在吗？        不存在 -> 返回 "错误：没有名为 ... 的工具"
    2. arguments 能解析吗？  用 try 包住 json.loads，失败 -> 返回 "错误：arguments 不是合法 JSON"
    3. 函数能执行成功吗？    用 try 包住执行，失败 -> 返回 "错误：工具 ... 执行失败"
    4. 成功 -> 返回结果的 JSON 字符串
    无论走哪条路，函数都返回字符串，绝不抛异常。

[4] 为什么把错误变成文字，而不是抛异常

    工具的结果要作为 tool 消息回传给模型（见 demo 02）。错误也是一种结果：
    模型看到"错误：没有名为 get_wether 的工具。可用的工具：get_weather, query_db"，
    下一次通常就能改对。这就是 Agent 的"自我修复"，它来自你的工程兜底，不是来自模型。
    反过来，如果这里抛异常，整个 Agent 就直接崩了。

[5] 几个细节

    json.loads(call.arguments or "{}")   模型可能给出空串，当成"没有参数"处理
    type(exc).__name__                   把异常类名也告诉模型，信息更全
    json.dumps(result, default=str)      结果里有日期等不能转 JSON 的对象时，转成字符串兜底
    except Exception                     这里必须捕获所有异常。工具内部什么都可能出错，
                                         而你承诺的是"永远不崩"（注意不是 BaseException）

运行：
    uv run python lessons/01-basic/03-tool-calling/demo_03_when_things_go_wrong.py
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from agentkit.models import ToolCall


def get_weather(city: str) -> dict[str, str]:
    """假工具：不管什么城市都返回晴天。用来演示正常执行。"""
    return {"city": city, "天气": "晴"}


def query_db(sql: str) -> dict[str, str]:
    """假工具：一调用就抛异常。用来演示"工具自己报错"时该怎么兜底。"""
    raise RuntimeError("数据库连不上")


TOOLS: dict[str, Callable[..., Any]] = {"get_weather": get_weather, "query_db": query_db}

# [1][2] 四种"说错"：工具名拼错 / arguments 不是合法 JSON / 缺必填参数 / 工具自己报错
BAD_CALLS: list[ToolCall] = [
    ToolCall(id="c1", name="get_wether", arguments='{"city": "北京"}'),  # 工具名拼错
    ToolCall(id="c2", name="get_weather", arguments="{city: 北京}"),  # 不是合法 JSON
    ToolCall(id="c3", name="get_weather", arguments="{}"),  # 缺少必填参数
    ToolCall(id="c4", name="query_db", arguments='{"sql": "select 1"}'),  # 工具自己报错
]


def call_naively(call: ToolCall, tools: dict[str, Callable[..., Any]]) -> str:
    """不兜底的版本：任何一处出错都会让整个程序崩溃。

    参数：
        call   模型发出的一次工具调用请求
        tools  工具名到函数的映射

    返回：
        执行结果的 JSON 字符串。但只要有一处出错就抛异常：工具名不存在抛 KeyError，
        arguments 不是合法 JSON 抛 JSONDecodeError，参数对不上抛 TypeError，
        工具内部报错就把那个异常原样抛出来。
    """
    function = tools[call.name]  # 工具名不存在 -> KeyError
    result = function(**json.loads(call.arguments))  # JSON 解析失败 -> JSONDecodeError；参数不对 -> TypeError
    return json.dumps(result, ensure_ascii=False)


def call_safely(call: ToolCall, tools: dict[str, Callable[..., Any]]) -> str:
    """工程上正确的版本：把每一种失败都变成一段文字，回传给模型，让它有机会自己纠正。

    参数和返回值同 call_naively。区别是它永远不会抛异常：
    成功时返回结果的 JSON 字符串；失败时返回一段以"错误"开头的文字。

    第 3 课的作业，要你把这里的三个关卡写进 ToolRegistry.execute。
    """
    # [3] 第 1 关：工具名存在吗
    if call.name not in tools:
        return f"错误：没有名为 {call.name} 的工具。可用的工具：{', '.join(tools)}"
    # [3] 第 2 关：arguments 能解析吗
    try:
        arguments = json.loads(call.arguments or "{}")
    except json.JSONDecodeError as exc:
        return f"错误：arguments 不是合法 JSON（{exc.msg}）。原始内容：{call.arguments}"
    # [3] 第 3 关：函数能执行成功吗
    try:
        result = tools[call.name](**arguments)
    except Exception as exc:  # noqa: BLE001  工具内部什么都可能出错，这里必须兜底
        return f"错误：工具 {call.name} 执行失败（{type(exc).__name__}: {exc}）"
    return json.dumps(result, ensure_ascii=False, default=str)


def main() -> None:
    """入口：对四种"说错"的调用请求，分别用不兜底和兜底的写法各执行一遍。"""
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
