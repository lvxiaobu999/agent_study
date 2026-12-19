"""作业 B03：工具注册表——Agent 的"工具箱"。

把 TODO 的地方补全，然后运行自测（最后一个测试会真实调用模型）：

    uv run pytest lessons/01-basic/03-tool-calling -q

全部通过，作业就算完成。要求见同目录的 exercise.md。
"""

from __future__ import annotations

import inspect
import json
import typing
from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated, Any, get_args, get_origin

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


def _first_doc_line(func: Callable[..., Any]) -> str:
    """docstring 的第一行；没有 docstring 就是空字符串。

    inspect.getdoc 会顺手清掉 docstring 里的缩进，所以第一行不会带着前导空格。
    """
    lines = (inspect.getdoc(func) or "").splitlines()
    return lines[0].strip() if lines else ""


def tool_schema(func: Callable[..., Any]) -> dict[str, Any]:
    """从一个普通函数生成工具说明：模型看到它，才知道有这个工具、该怎么调用。

    参数：
        func  一个普通的 Python 函数。函数名、docstring 的第一行、参数的类型注解，
              就是生成说明需要的全部信息，不用再手写一遍

    返回：
        {"name": 函数名,
         "description": docstring 的第一行（没有就是空字符串）,
         "parameters": {"type": "object",
                        "properties": {参数名: {"type": ..., "description": ...}},
                        "required": [没有默认值的参数名]}}

        参数写成 Annotated[str, "说明"] 时，"说明"会放进该参数的 description。
        返回值的注解不是参数，会被忽略。

    抛出：
        TypeError  某个参数的类型不在 _TYPE_TO_SCHEMA 里（比如 dict），或者没有类型注解

    两个容易踩的坑，这里都处理了：
    - 文件开头写了 from __future__ import annotations 时，func.__annotations__ 里存的是
      字符串（"str"）而不是类型（str）。要用 typing.get_type_hints() 把它们还原成类型
    - _TYPE_TO_SCHEMA[...] 取出的是表里那个字典本身。要复制一份再往里加 description，
      否则会把共享的表改掉，后面的工具也会受影响
    """
    type_hints = typing.get_type_hints(func, include_extras=True)
    properties: dict[str, Any] = {}
    required: list[str] = []

    # 按签名遍历，而不是按注解遍历：返回值不是参数，签名的顺序就是参数的顺序
    for arg_name, parameter in inspect.signature(func).parameters.items():
        arg_type = type_hints.get(arg_name, parameter.annotation)
        arg_description = None
        # Annotated[str, "说明"]：第一个元素是真正的类型，后面的是写给模型看的说明
        if get_origin(arg_type) is Annotated:
            arg_type, *notes = get_args(arg_type)
            arg_description = str(notes[0]) if notes else None
        if arg_type is inspect.Parameter.empty:
            raise TypeError(f"工具 {func.__name__} 的参数 {arg_name} 没有类型注解")
        if arg_type not in _TYPE_TO_SCHEMA:
            raise TypeError(f"工具 {func.__name__} 的参数 {arg_name} 用了不支持的类型：{arg_type!r}")

        arg_schema = dict(_TYPE_TO_SCHEMA[arg_type])
        if arg_description:
            arg_schema["description"] = arg_description
        properties[arg_name] = arg_schema
        # 没有默认值的参数是必填的。inspect.Parameter.empty 的意思就是"没有默认值"
        if parameter.default is inspect.Parameter.empty:
            required.append(arg_name)

    return {
        "name": func.__name__,
        "description": _first_doc_line(func),
        "parameters": {"type": "object", "properties": properties, "required": required},
    }


class ToolRegistry:
    """工具注册表：登记工具、生成给模型看的说明书、安全地执行工具。"""

    def __init__(self) -> None:
        """初始化一个空的注册表。

        _tools 是"工具名 -> Tool"的字典。它会记住插入顺序，所以 to_openai_tools()
        生成的清单顺序就是注册顺序。
        """
        self._tools: dict[str, Tool] = {}

    def __len__(self) -> int:
        """已登记的工具数量，让 len(registry) 可以用。"""
        return len(self._tools)

    def register(
        self,
        func: Callable[..., Any] | None = None,
        *,
        name: str | None = None,
        description: str | None = None,
    ) -> Callable[..., Any]:
        """登记一个工具。三种用法都要支持：

            @registry.register                                   当装饰器用
            @registry.register(name="weather", description="…")  带参数的装饰器
            registry.register(some_func)                          直接调用

        参数：
            func         要登记的函数。直接调用时传：registry.register(add)
            name         工具名，默认是函数名
            description  工具说明，默认取 docstring 的第一行

        返回：
            始终是函数本身。所以当装饰器用时，原来的函数名不会被替换掉。

        抛出：
            ValueError  既没有 docstring 又没传 description（报错信息里有 description 这个词）；
                        工具名重复（报错信息里有重复的工具名）

        实现的关键在最后一行：传了 func 就立刻登记并返回它；没传就返回 decorator 本身，
        留给 @ 语法去调用。
        """
        def decorator(tool_func: Callable[..., Any]) -> Callable[..., Any]:
            tool_name = name or tool_func.__name__
            schema = tool_schema(tool_func)
            tool_description = description if description is not None else schema["description"]
            if not tool_description:
                raise ValueError(f"工具 {tool_name} 缺少 description：请给函数写 docstring，或者传 description 参数")
            if tool_name in self._tools:
                raise ValueError(f"工具名重复：{tool_name}")

            tool = Tool(
                name=tool_name,
                description=tool_description,
                parameters=schema["parameters"],
                func=tool_func,
            )
            self._tools[tool_name] = tool
            return tool_func

        return decorator(func) if func is not None else decorator

    def get(self, name: str) -> Tool:
        """按名字取工具。

        参数：
            name  工具名

        返回：
            对应的 Tool 对象。

        抛出：
            KeyError  没有这个名字的工具。报错信息里会列出所有可用的工具名
        """
        if name not in self._tools:
            raise KeyError(f"没有名为 {name} 的工具。可用的工具：{', '.join(self._tools)}")
        return self._tools[name]

    def to_openai_tools(self) -> list[dict[str, Any]]:
        """生成 OpenAI 格式的工具清单，调用模型时作为 create() 的 tools 参数。

        返回：
            一个列表，顺序和注册顺序一致。每一项形如
            {"type": "function", "function": {"name", "description", "parameters"}}。

        注意要遍历 self._tools.values()：直接遍历字典拿到的是键（工具名），不是 Tool 对象。
        """
        return [
            {
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                },
            }
            for tool in self._tools.values()
        ]

    def execute(self, name: str, arguments_json: str) -> str:
        """执行工具并把结果转成 JSON 字符串。

        参数：
            name           工具名
            arguments_json 模型给的参数，是一个 JSON 字符串，例如 '{"city": "北京"}'。
                           空字符串按 "{}" 处理，这样没有参数的工具也能调用

        返回：
            成功：结果的 JSON 字符串。结果里有无法转 JSON 的对象（比如日期）时，用 str() 兜底。
            失败：不抛异常，返回一段以"错误"开头的文字。模型看到后有机会自己纠正。

        四种失败各自会说明什么：
            工具不存在                    是哪个名字，并列出可用的工具
            arguments_json 不是合法 JSON  解析器的报错，以及原始内容
            参数和函数签名对不上          缺了哪个参数、多了哪个参数
            函数内部抛了异常              异常类型和内容

        为什么要先检查签名、再调用：signature.bind 只负责核对参数，不会执行函数。
        这样"参数对不上"和"函数内部报错"就能分开报告，工具内部抛出的 TypeError
        不会被误报成"参数不对"，模型收到的纠正提示才准确。
        """
        tool = self._tools.get(name)
        if tool is None:
            return f"错误：没有名为 {name} 的工具。可用的工具：{', '.join(self._tools)}"

        try:
            arguments = json.loads(arguments_json or "{}")
        except json.JSONDecodeError as exc:
            return f"错误：arguments 不是合法 JSON（{exc.msg}）。原始内容：{arguments_json}"
        if not isinstance(arguments, dict):
            return f"错误：arguments 必须是一个 JSON 对象，收到的是 {type(arguments).__name__}"

        try:
            inspect.signature(tool.func).bind(**arguments)
        except TypeError as exc:
            return f"错误：参数和工具 {name} 的签名对不上（{exc}）"
        except ValueError:
            pass  # 个别内置函数取不到签名，跳过这一关，由下一关兜底

        try:
            result = tool.func(**arguments)
        except Exception as exc:  # noqa: BLE001  工具内部什么都可能出错，这里必须兜底
            return f"错误：工具 {name} 执行失败（{type(exc).__name__}: {exc}）"

        return json.dumps(result, ensure_ascii=False, default=str)

    def call(self, tool_call: ToolCall) -> str:
        """便捷方法：直接执行模型发来的一个 ToolCall。参数和返回值见 execute。"""
        return self.execute(tool_call.name, tool_call.arguments)
