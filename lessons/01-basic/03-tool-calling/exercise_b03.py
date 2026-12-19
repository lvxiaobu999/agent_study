"""作业 B03：工具注册表——Agent 的"工具箱"。

把 TODO 的地方补全，然后运行自测（最后一个测试会真实调用模型）：

    uv run pytest lessons/01-basic/03-tool-calling -q

全部通过，作业就算完成。要求见同目录的 exercise.md。
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import functools
import json
from typing import Any

from agentkit.models import ToolCall


@dataclass
class Tool:
    """一个可以被模型调用的工具：名字、说明、参数 Schema、真正执行的函数。"""

    name: str
    description: str
    parameters: dict[str, Any]
    func: Callable[..., Any]


# Python 类型 -> JSON Schema 里的类型。作业只需要支持这几种。
_TYPE_TO_SCHEMA: dict[type, dict[str, Any]] = {
    str: {"type": "string"},
    int: {"type": "integer"},
    float: {"type": "number"},
    bool: {"type": "boolean"},
    list[str]: {"type": "array", "items": {"type": "string"}},
    list[int]: {"type": "array", "items": {"type": "integer"}},
}


def tool_schema(func: Callable[..., Any]) -> dict[str, Any]:
    """TODO 1：从函数本身生成工具说明。

    返回 {"name": ..., "description": ..., "parameters": ...}，规则：

    - name：函数名。
    - description：docstring 的第一行；没有 docstring 就是空字符串。
    - parameters：{"type": "object", "properties": {...}, "required": [...]}
      - 每个参数的类型由类型注解决定，查 _TYPE_TO_SCHEMA。
      - 参数写成 Annotated[str, "说明"] 时，把"说明"放进该参数的 description；
        没写 Annotated 的参数只有 type。
      - 有默认值的参数不进 required；没有默认值的必须进 required，顺序和签名一致。
      - 遇到 _TYPE_TO_SCHEMA 里没有的类型（比如 dict），抛 TypeError。
      - 返回值注解不是参数，要忽略。
    """
    func_name = func.__name__
    func_description = func.__doc__.strip().splitlines()[0] if func.__doc else ""
    function_args = func.__annotations__

    return {
        "name": func_name,
        "description": func_description,
        "parameters": {
            "type": "object",
            "properties": {
                arg_name: _TYPE_TO_SCHEMA[arg_type]
                for arg_name, arg_type in function_args.items()
                if arg_name != "return"
            },
            "required": [
                arg_name
                for arg_name, arg_type in function_args.items()
                if arg_name != "return" and not hasattr(func, "__defaults__") or arg_name not in func.__defaults__
            ],
        },
    }


class ToolRegistry:
    """工具注册表：登记工具、生成给模型看的说明书、安全地执行工具。"""

    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def __len__(self) -> int:
        return len(self._tools)

    def register(self, func: Callable[..., Any] | None = None, *, name: str | None = None, description: str | None = None):
        """TODO 2：登记一个工具，三种用法都要支持：

            @registry.register                                   当装饰器用
            @registry.register(name="weather", description="…")  带参数的装饰器
            registry.register(some_func)                          直接调用

        规则：
        - 工具名默认是函数名，description 默认取 docstring 的第一行，都可以被参数覆盖。
        - 既没有 docstring 又没传 description：抛 ValueError，报错信息里要包含 description 这个词。
        - 名字重复：抛 ValueError，报错信息里要包含重复的工具名。
        - 返回值始终是 func 本身。
        """
        def decorator(tool_func: Callable[..., Any]):
            tool_name = name or tool_func.__name__
            tool_description = description or (tool_func.__doc__.strip().splitlines()[0])
            tool = Tool(
                name=tool_name,
                description=tool_description,
                parameters=tool_schema(tool_func),
                func=tool_func
            )
            self._tools[tool_name] = tool

            return decorator(func)


        

    def get(self, name: str) -> Tool:
        """TODO 3：按名字取工具，找不到时抛 KeyError。"""
        if name not in self._tools:
            raise KeyError(f"没有名为 {name} 的工具。可用的工具：{', '.join(self._tools)}")
        return self._tools[name]

    def to_openai_tools(self) -> list[dict[str, Any]]:
        """TODO 4：生成 OpenAI 格式的工具列表，顺序和注册顺序一致。

        每一项形如 {"type": "function", "function": {"name", "description", "parameters"}}。
        """
        return [{
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters,
            },
        } for tool in self._tools]

    def execute(self, name: str, arguments_json: str) -> str:
        """TODO 5：执行工具并把结果转成 JSON 字符串。

        任何失败都不许抛异常，而是返回一段以"错误"开头的文字（模型看到后有机会自己纠正）：
        - 工具不存在：说明是哪个名字。
        - arguments_json 不是合法 JSON。
        - 参数和函数签名对不上（缺少必填参数、多出未知参数）。
        - 函数内部抛了异常：把异常类型和内容写进去。
        结果里有无法转 JSON 的对象（比如日期）时，用 str() 兜底。
        """

        if name not in self._tools:
            return f"错误：没有名为 {name} 的工具。可用的工具：{', '.join(self._tools)}"

        try:
            arguments = json.loads(arguments_json or "{}")
        except json.JSONDecodeError as exc:
            return f"错误：arguments 不是合法 JSON（{exc.msg}）。原始内容：{arguments_json}"

        try:
            result = self._tools[name].func(**arguments)
        except Exception as exc:
            return f"错误：工具 {name} 执行失败（{type(exc).__name__}: {exc}）"

        return result
        

    def call(self, tool_call: ToolCall) -> str:
        """便捷方法：直接执行模型发来的一个 ToolCall。"""
        return self.execute(tool_call.name, tool_call.arguments)
