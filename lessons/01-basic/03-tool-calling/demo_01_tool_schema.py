"""demo 01：工具是什么，怎么向模型描述一个工具。

【关键知识点】先读这一段，再往下看代码
======================================

工具（Tool）就是你程序里的一个普通函数。但模型看不到你的代码，
它只能看到一份"说明书"（一个字典）。说明书的格式是固定的：

[1] 一份工具说明书的结构

    {
        "type": "function",          固定写 "function"
        "function": {
            "name": "get_weather",   模型调用时用的名字，要和真实函数名一致
            "description": "查询某个城市当前的天气。用户问到天气、气温、要不要带伞时调用。",
                                     模型靠它判断"什么时候该用这个工具"
            "parameters": {          参数的 JSON Schema，见 [2]
                "type": "object",
                "properties": {
                    "city": {"type": "string", "description": "城市名，例如：北京"},
                    "unit": {"type": "string", "enum": ["摄氏度", "华氏度"], "description": "温度单位"},
                },
                "required": ["city"],   没出现在这里的参数都是选填
            },
        },
    }

[2] parameters 里用到的 JSON Schema 关键字

    "type"          数据类型：string / number / integer / boolean / array / object
    "description"   写给模型看的参数说明。模型据此决定每个参数填什么值
    "enum"          只能从给定的几个值里选
    "required"      必填参数名的列表
    "items"         当 type 是 array 时，用它描述数组元素
    "default"       默认值

[3] description 是工具说明书的灵魂

    模型不执行你的函数，也读不到函数的 docstring，它只看这份说明书。
    name 决定它"能不能叫对名字"，description 决定它"知不知道什么时候该用"，
    每个参数的 description 决定它"参数填得对不对"。写得越具体，调用越准。

[4] 两种写说明书的方法：手写，或者用 Pydantic 模型自动生成

    手写（HAND_WRITTEN）：直观，但参数一多，就容易和真实函数的签名对不上。
    自动生成（tool_from_pydantic）：定义一个参数模型 WeatherArgs，
    调用 WeatherArgs.model_json_schema() 就得到 parameters 那一部分。
    改了参数模型，说明书自动跟着变，不会不同步。
    两种写法产出的内容等价，自动生成的版本会多几个 title 字段，不影响模型理解。

[5] 说明书和真实函数是两份东西

    说明书只是描述，真正执行的是你的 Python 函数，两者之间靠 name 对应。
    把"函数 + 说明书"绑在一起管理，就是本课作业 ToolRegistry 要做的事。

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


# [1][4] 写法一：手写 JSON Schema。直观，但参数一多就容易和函数本身对不上。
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


# [4] 写法二：参数用一个 Pydantic 模型描述，Schema 自动生成。
# 这个类不写 docstring：Pydantic 会把它写进 Schema 的 description，模型会看到。
class WeatherArgs(BaseModel):
    city: str = Field(description="城市名，例如：北京")
    unit: Literal["摄氏度", "华氏度"] = Field("摄氏度", description="温度单位")


def tool_from_pydantic(name: str, description: str, args_model: type[BaseModel]) -> dict[str, Any]:
    """用 Pydantic 模型生成一份工具说明书：参数部分由 args_model 的 JSON Schema 自动生成。
    对应文件顶部的 [4]。

    参数：
        name        工具名，要和真正执行的函数同名
        description 一句说明，是写给模型看的：模型靠它决定要不要调用这个工具
        args_model  描述参数的 Pydantic 模型，每个字段就是一个参数

    返回：
        OpenAI 格式的工具说明，形如
        {"type": "function", "function": {"name", "description", "parameters"}}。
        它和 HAND_WRITTEN 等价，但不会和参数模型对不上。
    """
    # parameters 这一部分，就是参数模型的 JSON Schema
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": args_model.model_json_schema(),
        },
    }


def generated_schema() -> dict[str, Any]:
    """生成 get_weather 的工具说明（写法二），供 main 打印出来和 HAND_WRITTEN 对比。"""
    return tool_from_pydantic("get_weather", "查询某个城市当前的天气。", WeatherArgs)


def main() -> None:
    """入口：打印手写的和自动生成的两份工具说明，让读者对比。"""
    print("一个工具在模型眼里是这样的一份说明：\n")
    print(json.dumps(HAND_WRITTEN, ensure_ascii=False, indent=2))
    print("\n参数部分用 Pydantic 模型生成，结果等价：\n")
    print(json.dumps(generated_schema(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
