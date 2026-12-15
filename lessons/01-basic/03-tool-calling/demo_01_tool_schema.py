"""demo 01：工具是什么，怎么向模型描述一个工具。

这个示例不调用模型，不需要 API Key。
运行：
    uv run python lessons/01-basic/03-tool-calling/demo_01_tool_schema.py
"""

from __future__ import annotations

import json
from typing import Any, Literal

from pydantic import BaseModel, Field


def get_weather(city: str, unit: str = "摄氏度") -> dict[str, str]:
    """查询某个城市当前的天气。用户问到天气、气温、要不要带伞时调用。"""
    fake = {"北京": {"天气": "晴", "气温": "25"}, "上海": {"天气": "小雨", "气温": "18"}}
    weather = fake.get(city, {"天气": "未知", "气温": "未知"})
    return {"city": city, "unit": unit, **weather}


# 写法一：手写 JSON Schema。直观，但参数一多就容易和函数本身对不上。
HAND_WRITTEN: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "get_weather",
        "description": "查询某个城市当前的天气。用户问到天气、气温、要不要带伞时调用。",
        "parameters": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "城市名，例如：北京"},
                "unit": {"type": "string", "enum": ["摄氏度", "华氏度"], "description": "温度单位"},
            },
            "required": ["city"],
        },
    },
}


# 写法二：参数用一个 Pydantic 模型描述，Schema 自动生成。
class WeatherArgs(BaseModel):
    city: str = Field(description="城市名，例如：北京")
    unit: Literal["摄氏度", "华氏度"] = Field("摄氏度", description="温度单位")


def tool_from_pydantic(name: str, description: str, args_model: type[BaseModel]) -> dict[str, Any]:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": args_model.model_json_schema(),
        },
    }


def generated_schema() -> dict[str, Any]:
    return tool_from_pydantic("get_weather", "查询某个城市当前的天气。", WeatherArgs)


def main() -> None:
    print("一个工具在模型眼里是这样的一份说明：\n")
    print(json.dumps(HAND_WRITTEN, ensure_ascii=False, indent=2))
    print("\n参数部分用 Pydantic 模型生成，结果等价：\n")
    print(json.dumps(generated_schema(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
