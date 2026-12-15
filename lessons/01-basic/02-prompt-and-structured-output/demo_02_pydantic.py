"""demo 02：Pydantic 基础——给模型的输出加一层"类型校验"。

这个示例不调用模型，不需要 API Key。
运行：
    uv run python lessons/01-basic/02-prompt-and-structured-output/demo_02_pydantic.py
"""

from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel, Field, ValidationError


class BugReport(BaseModel):
    """一条结构化的 Bug 报告。字段的类型注解就是校验规则。"""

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
    """把 Pydantic 的报错整理成人能读的几行。"""
    return [f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}" for error in exc.errors()]


def main() -> None:
    print("1) JSON Schema：模型和程序之间的合同，规定输出长什么样")
    print(json.dumps(BugReport.model_json_schema(), ensure_ascii=False, indent=2))

    print("\n2) 合法输入：字典变成对象，字段带类型提示")
    report = BugReport.model_validate(GOOD_INPUT)
    print(f"   {report.title}，严重程度 {report.severity}")

    print("\n3) 非法输入：被拦下来，并告诉你哪里不对")
    try:
        BugReport.model_validate(BAD_INPUT)
    except ValidationError as exc:
        for line in describe_error(exc):
            print(f"   - {line}")


if __name__ == "__main__":
    main()
