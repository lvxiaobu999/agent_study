"""demo 02：Pydantic 基础——给模型的输出加一层"类型校验"。

【关键知识点】先读这一段，再往下看代码
======================================

Pydantic 的 BaseModel 相当于 TypeScript 的 interface 加上 Zod 的校验：
声明一次，既能生成"给模型看的格式说明"（JSON Schema），又能校验"模型给回来的数据"。

[1] 声明：类型注解就是校验规则

    class BugReport(BaseModel):
        title: str                              必填，字符串
        severity: Literal["低", "中", "高"]      只能是这三个值之一
        reproduce_steps: list[str]              字符串数组
        suspected_component: str                必填

    规则：没有默认值的字段是必填，有默认值的字段是选填。
    Field(description="...") 给字段写一句说明。它会出现在 JSON Schema 的
    description 里，模型就是靠这些说明理解每个字段该填什么。

[2] Python 类型 和 JSON Schema 的对应关系（demo 03 和第 3 课都要用）

    str                  {"type": "string"}
    int                  {"type": "integer"}
    float                {"type": "number"}
    bool                 {"type": "boolean"}
    list[str]            {"type": "array", "items": {"type": "string"}}
    dict[str, int]       {"type": "object", "additionalProperties": {"type": "integer"}}
    Literal["a", "b"]    {"type": "string", "enum": ["a", "b"]}
    str | None           {"anyOf": [{"type": "string"}, {"type": "null"}]}
    另一个 BaseModel     {"$ref": "#/$defs/那个模型名"}，它的定义放在顶层的 $defs 里

[3] 四个方法，以及它们各自的返回值

    BugReport.model_json_schema()   返回 dict。顶层有这几个键：
                                       type         固定是 "object"
                                       properties   每个字段的 schema
                                       required     必填字段名的列表
                                       title        模型名、字段名
                                       description  说明文字（如果写了）
    BugReport.model_validate(字典)   返回 BugReport 实例。之后可以 report.title 取值，
                                     IDE 会自动补全。数据不合规时抛 ValidationError
    report.model_dump()              返回 dict
    report.model_dump_json()         返回 JSON 字符串。默认是紧凑格式（没有空格和换行），
                                     加 indent=2 就会格式化；demo 03 的最后用了这种写法

[4] ValidationError：它告诉你"哪里错了、为什么"

    exc.errors() 返回一个列表，每个元素是一个字典：
        loc    出错的位置，元组。嵌套字段是多段，例如 ("reproduce_steps", 0)
               表示数组第 0 个元素出错
        msg    人能读的说明，例如 "Input should be a valid list"
        type   错误的类别，例如 missing（缺字段）、literal_error（不在枚举里）、list_type
        input  传进来的原始值
        url    pydantic 文档链接
    demo 03 会把 msg 拼成一句话发回给模型，让它自己改。

[5] Pydantic 默认是"宽松模式"，会帮你做类型转换

    int 字段收到 "23" 会自动转成 23，bool 字段收到 "true" 会转成 True。
    这通常是好事（模型输出的数字经常带着引号）。如果你要严格类型，
    在模型里加一行 model_config = ConfigDict(strict=True)。

运行：
    uv run python lessons/01-basic/02-prompt-and-structured-output/demo_02_pydantic.py
"""

from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel, Field, ValidationError


class BugReport(BaseModel):
    """一条结构化的 Bug 报告。字段的类型注解就是校验规则。"""

    # [1] 类型注解就是校验规则。description 会进入 JSON Schema，是写给模型看的
    title: str = Field(description="一句话概括问题")
    severity: Literal["低", "中", "高"]
    reproduce_steps: list[str]
    suspected_component: str


GOOD_INPUT = {
    "title": "Safari 上点击登录无响应",
    "severity": "中",
    "reproduce_steps": ["iPhone 15 打开登录页", "Safari 中点击登录按钮"],
    "suspected_component": "LoginForm",
}

BAD_INPUT = {
    "title": "Safari 上点击登录无响应",
    "severity": "严重",
    "reproduce_steps": "点登录没反应",
}


def describe_error(exc: ValidationError) -> list[str]:
    """把 Pydantic 的报错整理成人能读的几行，每一行是"字段: 说明"。

    参数：
        exc  model_validate 校验失败时抛出的 ValidationError

    返回：
        字符串列表，例如 ["severity: Input should be '低', '中' or '高'",
        "suspected_component: Field required"]。
        demo 03 用同样的写法，在重试时告诉模型哪里错了。
    """
    # [4] 每一项有 loc（位置）、msg（说明）、type（类别）、input（原始值）
    return [f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}" for error in exc.errors()]


def main() -> None:
    """入口：依次演示生成 JSON Schema、校验合法输入、拦截非法输入。"""
    print("1) JSON Schema：模型和程序之间的合同，规定输出长什么样")
    # [3] 返回一个 dict：type / properties / required / title / description
    print(json.dumps(BugReport.model_json_schema(), ensure_ascii=False, indent=2))

    print("\n2) 合法输入：字典变成对象，字段带类型提示")
    # [3] 返回 BugReport 实例，不合规会抛 ValidationError
    report = BugReport.model_validate(GOOD_INPUT)
    print(f"   {report.title}，严重程度 {report.severity}")
    print(f"   再转回 JSON：{report.model_dump_json()}")

    print("\n3) 非法输入：被拦下来，并告诉你哪里不对")
    try:
        BugReport.model_validate(BAD_INPUT)
    except ValidationError as exc:
        for line in describe_error(exc):
            print(f"   - {line}")


if __name__ == "__main__":
    main()
