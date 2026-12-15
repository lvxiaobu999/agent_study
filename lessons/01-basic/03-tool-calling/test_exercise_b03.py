"""作业 B03 的自测。

运行：
    uv run pytest lessons/01-basic/03-tool-calling -q
"""

from __future__ import annotations

import json
from datetime import date
from typing import Annotated

import pytest
from agentkit.models import ToolCall

from exercise_b03 import Tool, ToolRegistry, tool_schema


def get_weather(city: str, unit: Annotated[str, "温度单位"] = "摄氏度") -> dict[str, str]:
    """查询某个城市当前的天气。

    这一行是补充说明，不应该出现在 description 里。
    """

    return {"city": city, "天气": "晴"}


def add(a: float, b: float) -> float:
    """两数相加。"""

    return a + b


def count_items(items: list[str]) -> int:
    """统计条数。"""

    return len(items)


def uses_unsupported_type(data: dict) -> None:
    """用了不支持的类型。"""


def no_doc() -> str:
    return "x"


def today() -> date:
    """返回今天的日期。"""

    return date(2026, 1, 1)


def boom() -> None:
    """连接数据库。"""

    raise RuntimeError("数据库连不上")


# ---------- tool_schema ----------


def test_schema_has_name_and_first_docstring_line() -> None:
    schema = tool_schema(get_weather)
    assert schema["name"] == "get_weather"
    assert schema["description"] == "查询某个城市当前的天气。"


def test_schema_parameters_types_descriptions_and_required() -> None:
    schema = tool_schema(get_weather)
    assert schema["parameters"] == {
        "type": "object",
        "properties": {
            "city": {"type": "string"},
            "unit": {"type": "string", "description": "温度单位"},
        },
        "required": ["city"],
    }


def test_schema_handles_numbers_arrays_and_ignores_return_type() -> None:
    add_schema = tool_schema(add)
    assert add_schema["parameters"]["properties"] == {"a": {"type": "number"}, "b": {"type": "number"}}
    assert add_schema["parameters"]["required"] == ["a", "b"]
    count_schema = tool_schema(count_items)
    assert count_schema["parameters"]["properties"] == {
        "items": {"type": "array", "items": {"type": "string"}}
    }
    assert count_schema["parameters"]["required"] == ["items"]


def test_schema_without_docstring_has_empty_description() -> None:
    assert tool_schema(no_doc)["description"] == ""


def test_schema_rejects_unsupported_types() -> None:
    with pytest.raises(TypeError):
        tool_schema(uses_unsupported_type)


# ---------- register / get / to_openai_tools ----------


def test_register_as_a_bare_decorator() -> None:
    registry = ToolRegistry()

    @registry.register
    def ping() -> str:
        """测试连通性。"""

        return "pong"

    assert isinstance(registry.get("ping"), Tool)
    assert registry.get("ping").func is ping
    assert len(registry) == 1


def test_register_as_a_decorator_with_arguments() -> None:
    registry = ToolRegistry()

    @registry.register(name="weather", description="查天气。")
    def get_weather(city: str) -> str:
        return "晴"

    tool = registry.get("weather")
    assert (tool.name, tool.description) == ("weather", "查天气。")
    assert tool.parameters["required"] == ["city"]


def test_register_by_calling_it_directly_and_returning_the_function() -> None:
    registry = ToolRegistry()
    assert registry.register(add) is add
    assert registry.get("add").description == "两数相加。"


def test_register_requires_a_description() -> None:
    with pytest.raises(ValueError, match="description"):
        ToolRegistry().register(no_doc)
    registry = ToolRegistry()
    registry.register(no_doc, description="手动补上的说明")
    assert registry.get("no_doc").description == "手动补上的说明"


def test_register_rejects_duplicate_names() -> None:
    registry = ToolRegistry()
    registry.register(add)
    with pytest.raises(ValueError, match="add"):
        registry.register(add)


def test_get_unknown_tool_raises_key_error() -> None:
    with pytest.raises(KeyError):
        ToolRegistry().get("nope")


def test_to_openai_tools_format_and_order() -> None:
    registry = ToolRegistry()
    registry.register(get_weather)
    registry.register(add)
    tools = registry.to_openai_tools()
    assert [tool["function"]["name"] for tool in tools] == ["get_weather", "add"]
    assert all(tool["type"] == "function" for tool in tools)
    assert set(tools[0]["function"]) == {"name", "description", "parameters"}


# ---------- execute / call ----------


def test_execute_success_returns_json() -> None:
    registry = ToolRegistry()
    registry.register(add)
    registry.register(get_weather)
    assert json.loads(registry.execute("add", '{"a": 2, "b": 3}')) == 5
    assert json.loads(registry.execute("get_weather", '{"city": "北京"}')) == {"city": "北京", "天气": "晴"}


def test_execute_unknown_tool() -> None:
    result = ToolRegistry().execute("nope", "{}")
    assert result.startswith("错误") and "nope" in result


def test_execute_invalid_json_arguments() -> None:
    registry = ToolRegistry()
    registry.register(add)
    result = registry.execute("add", "{a: 1}")
    assert result.startswith("错误")


def test_execute_argument_mismatch() -> None:
    registry = ToolRegistry()
    registry.register(add)
    assert registry.execute("add", '{"a": 1}').startswith("错误")
    assert registry.execute("add", '{"a": 1, "b": 2, "c": 3}').startswith("错误")


def test_execute_reports_errors_raised_inside_the_tool() -> None:
    registry = ToolRegistry()
    registry.register(boom)
    result = registry.execute("boom", "{}")
    assert result.startswith("错误") and "数据库连不上" in result and "RuntimeError" in result


def test_execute_serializes_unusual_return_values() -> None:
    registry = ToolRegistry()
    registry.register(today)
    assert json.loads(registry.execute("today", "{}")) == "2026-01-01"


def test_call_runs_a_tool_call() -> None:
    registry = ToolRegistry()
    registry.register(add)
    call = ToolCall(id="call_1", name="add", arguments='{"a": 20, "b": 22}')
    assert json.loads(registry.call(call)) == 42
