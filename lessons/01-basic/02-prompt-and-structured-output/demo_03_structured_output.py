"""demo 03：结构化输出——让模型的输出变成程序能直接用的数据。

【关键知识点】先读这一段，再往下看代码
======================================

目标：拿到一个校验过的 BugReport 对象，而不是一段文字。
一共四步，代码里用 [1] 到 [4] 标出。

[1] 在提示词里写清楚要什么：system 定规则，user 给数据和 JSON Schema

    system   "只输出一个 JSON 对象，不要输出任何解释、不要用 Markdown 代码块。"
    user     用 <feedback> 包起来的用户反馈 + BugReport.model_json_schema() 生成的格式说明
    把 Schema 放进提示词，模型就知道有哪些字段、哪些必填、每个字段是什么意思。

[2] 请求时多传一个参数：response_format={"type": "json_object"}

    它是什么：告诉模型"这次请输出合法的 JSON"。
    它保证什么：输出是一个能被 json.loads 解析的 JSON。
    它不保证什么：字段名、类型、必填项符合你的 Schema。所以第 [3] 步不能省。
    三个取值：
        {"type": "text"}          默认，普通文本
        {"type": "json_object"}   输出合法 JSON。提示词里必须出现 "JSON" 这个词，
                                  否则有的厂商会报错
        {"type": "json_schema", "json_schema": {...}}
                                  严格按 Schema 输出，但各厂商支持程度不一，本课程不用
    同时传 temperature=0：抽取任务要的是稳定，不要发挥。

[3] 解析并校验：json_object_in(reply)，然后 BugReport.model_validate(...)

    为什么要 json_object_in：模型经常不守规矩，会用 ```json ... ``` 把 JSON 包起来，
    直接 json.loads(整段回复) 会失败。这个函数从第一个 { 截到最后一个 }，把 JSON 取出来。
    校验通过：返回 BugReport 实例，函数结束。
    校验失败：抛 ValidationError（或者 ValueError，表示连 JSON 都不是），进入第 [4] 步。

[4] 失败就带着错误信息重试：把"坏输出 + 哪里不对"追加进历史，让模型重来

    messages 追加两条：
        {"role": "assistant", "content": 模型的坏输出}
        {"role": "user", "content": "上面的输出不符合要求：{问题}。请修正后重新输出，只输出 JSON 对象。"}
    下一轮请求，模型同时看到了自己错在哪里，通常一次就能改对。
    最多重试 max_retries 次（循环范围是 1 到 max_retries + 1，第一次不算重试），
    还不行就抛 RuntimeError。

    这一步是整门课最重要的模式之一：不指望模型一次就对，而是设计成"错了能自己纠正"。
    第 4 课的 Agent 循环，就是它的放大版。

运行：
    uv run python lessons/01-basic/02-prompt-and-structured-output/demo_03_structured_output.py
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any, Literal

from openai import OpenAI
from pydantic import BaseModel, Field, ValidationError

from agentkit.config import get_client, get_settings, run_example
from agentkit.models import Message

FEEDBACK = """点"提交订单"之后页面一直转圈，等了快一分钟弹出"网络异常"。
用的安卓小米 14，App 是昨天刚更新的 5.0 版本。订单页其他按钮都正常。"""


# 要抽取的结构。类的 docstring 故意不写：Pydantic 会把它写进 JSON Schema 的 description，
# 而这个 Schema 是要原样放进提示词的。字段的说明用 Field(description=...) 写，那是给模型看的。
class BugReport(BaseModel):
    title: str = Field(description="一句话概括问题")
    severity: Literal["低", "中", "高"]
    reproduce_steps: list[str]
    suspected_component: str


SYSTEM_PROMPT = "你是 Bug 分诊助手。只输出一个 JSON 对象，不要输出任何解释、不要用 Markdown 代码块。"


def build_messages(feedback: str) -> list[Message]:
    """构造这次请求的 messages：system 定规则，user 给出 JSON Schema 和用户反馈。
    对应文件顶部的 [1]。

    参数：
        feedback  要分析的用户反馈

    返回：
        两条消息的列表，可以直接交给 create()。重试时也是往这个列表里追加消息。
    """
    # [1] 把 JSON Schema 整个放进提示词，模型就知道要输出哪些字段
    schema = json.dumps(BugReport.model_json_schema(), ensure_ascii=False)
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": (
                f"用户反馈：\n<feedback>\n{feedback}\n</feedback>\n\n"
                f"请按下面的 JSON Schema 提取为一个对象：\n{schema}"
            ),
        },
    ]


def json_object_in(text: str) -> dict[str, Any]:
    """从一段文字里取出第一个 JSON 对象，兼容模型用 ```json 代码块包起来的情况。"""
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end < start:
        raise ValueError("输出里找不到 JSON 对象")
    return json.loads(text[start : end + 1])


def extract_bug_report(
    client: OpenAI,
    model: str,
    feedback: str = FEEDBACK,
    max_retries: int = 2,
    say: Callable[..., Any] = print,
) -> BugReport:
    """从一条用户反馈里抽出一个校验过的 BugReport；校验失败，就带着错误信息让模型重做。

    这就是文件顶部讲的四步：构造提示词、请求、校验、失败重试。

    参数：
        client      OpenAI 客户端
        model       模型名
        feedback    要分析的用户反馈
        max_retries 最多重试几次。总共最多调用模型 max_retries + 1 次（第一次不算重试）
        say         怎么输出过程，默认是 print。测试时换成收集到列表里的函数

    返回：
        校验通过的 BugReport 实例。

    抛出：
        RuntimeError  重试 max_retries 次之后，仍然拿不到合格的输出
    """
    messages = build_messages(feedback)
    for attempt in range(1, max_retries + 2):
        # [2] response_format 只保证"是合法 JSON"，不保证内容符合我们的结构
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0,
            response_format={"type": "json_object"},
        )
        reply = response.choices[0].message.content or ""
        say(f"----- 第 {attempt} 次输出 -----\n{reply}")

        # [3] 真正的关口：用 Pydantic 校验
        try:
            report = BugReport.model_validate(json_object_in(reply))
        except (ValueError, ValidationError) as exc:
            print(f"校验失败：{exc}\n")
            problem = exc.errors()[0]["msg"] if isinstance(exc, ValidationError) else str(exc)
            say(f"校验失败：{problem}，把问题告诉模型，让它重来一次\n")
            # [4] 坏输出 + 错误说明，一起追加进历史
            messages.append({"role": "assistant", "content": reply})
            messages.append(
                {"role": "user", "content": f"上面的输出不符合要求：{problem}。请修正后重新输出，只输出 JSON 对象。"}
            )
            continue

        say(f"校验通过：{report.model_dump_json()}\n")
        return report
    raise RuntimeError(f"重试 {max_retries} 次后仍然拿不到合法输出")


def main() -> None:
    """入口：抽取一条 Bug 报告，并打印最终结果。"""
    settings = get_settings()
    report = extract_bug_report(get_client(settings), settings.model)
    print("最终结果：")
    print(report.model_dump_json(indent=2, ensure_ascii=False))


if __name__ == "__main__":
    run_example(main)
