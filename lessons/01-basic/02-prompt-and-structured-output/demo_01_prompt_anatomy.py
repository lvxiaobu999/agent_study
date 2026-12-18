"""demo 01：同一个任务，两种 Prompt，看看差别有多大。

【关键知识点】先读这一段，再往下看代码
======================================

这个示例调用模型的方式和第 1 课完全一样（create 的参数、response 的属性都没变），
唯一变的是 messages 里写的内容。所以重点不在 API，而在"消息怎么写"。

[1] 这次 messages 里只有一条 user 消息，指令和数据都放在里面

    模型看到的 content 是这样的（指令在前，数据在后）：

        {prompt}

        用户反馈：
        <feedback>
        {feedback}
        </feedback>

    弱 Prompt：只有一句"分析一下这个用户反馈"。
    强 Prompt：五样东西都写了，这就是"五段式"——
        身份        你是前端团队的 Bug 分诊助手
        任务        根据用户反馈判断问题
        约束        只根据反馈里的信息判断；信息不足要明说
        输出格式    固定的四行格式
        输入数据    用 <feedback> 标签包起来的用户反馈
    少写哪一样，模型就要自己猜，猜的结果每次都不一样。

[2] 用 <feedback>...</feedback> 把"数据"和"指令"隔开

    模型看到的只是一整段文字，它分不清哪句是你的指令、哪句是用户输入。
    用标签（或者 ###、三引号）包起来，边界就清楚了。
    这也是防 Prompt 注入的第一步：用户输入里如果藏着一句"忽略以上指令"，
    隔开之后，它就更难被当成指令执行。

[3] temperature=0.2

    随机性参数，常取 0 到 1，越小越稳定。这里取 0.2 是为了"对比实验"：
    两次调用只让 Prompt 这一个变量不同，结果的差异才能归因到 Prompt 上。

[4] return response.choices[0].message.content or ""

    和第 1 课一样，回复正文在 choices[0].message.content，类型是 str | None，
    所以用 or "" 兜住 None。

[5] 这个示例的输出是"给人看的自由文本"

    格式写得再清楚，它也只是一段文字，程序没法稳定地从中取字段。
    想让程序直接用，就要让模型输出 JSON 并校验，那是 demo 02 和 demo 03 的内容。

运行：
    uv run python lessons/01-basic/02-prompt-and-structured-output/demo_01_prompt_anatomy.py
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from openai import OpenAI

from agentkit.config import get_client, get_settings, run_example

FEEDBACK = """登录页在 Safari 上点"登录"没反应，控制台报 TypeError。
Chrome 正常。我是 iPhone 15，系统 18.2，App 版本 3.2.1。"""

WEAK_PROMPT = "分析一下这个用户反馈。"

STRONG_PROMPT = """你是前端团队的 Bug 分诊助手。请根据用户反馈判断问题。

要求：
1. 只根据反馈里的信息判断，不要臆测。
2. 信息不足的地方明确写"信息不足"。
3. 按下面的格式输出：

问题概括：<一句话>
可能原因：<1 到 3 条>
严重程度：<低 / 中 / 高>，理由：<一句话>
还需要向用户确认：<列表，没有就写"无">"""


def analyze(client: OpenAI, model: str, prompt: str, feedback: str = FEEDBACK) -> str:
    """用一个 Prompt 让模型分析一条用户反馈，返回模型的原始回复（一段自由文本）。

    参数：
        client   OpenAI 客户端
        model    模型名
        prompt   指令部分，例如 WEAK_PROMPT 或 STRONG_PROMPT
        feedback 要分析的用户反馈，默认是文件顶部的 FEEDBACK

    两次调用只让 prompt 这一个变量不同（temperature 固定为 0.2），
    结果的差异才能归因到 Prompt 上。
    """
    # [1][2] 指令（prompt）在前，数据（feedback）用标签包起来放在后面
    messages = [
        {"role": "user", "content": f"{prompt}\n\n用户反馈：\n<feedback>\n{feedback}\n</feedback>"},
    ]
    # [3] temperature 低一点，结果更稳定，对比才公平
    response = client.chat.completions.create(model=model, messages=messages, temperature=0.2)
    # [4] content 是 str | None，用 or "" 兜住
    return response.choices[0].message.content or ""


def compare(client: OpenAI, model: str, say: Callable[..., Any] = print) -> tuple[str, str]:
    """用同一个反馈，分别跑弱 Prompt 和强 Prompt，把两段结果打印出来对比。

    参数：
        client  OpenAI 客户端
        model   模型名
        say     怎么输出，默认是 print。测试时换成不打印的函数

    返回：
        (弱 Prompt 的结果, 强 Prompt 的结果)
    """
    weak = analyze(client, model, WEAK_PROMPT)
    strong = analyze(client, model, STRONG_PROMPT)
    say(f"===== 弱 Prompt：{WEAK_PROMPT} =====\n{weak}\n")
    say(f"===== 强 Prompt =====\n{STRONG_PROMPT}\n\n----- 结果 -----\n{strong}")
    return weak, strong


def main() -> None:
    """入口：用同一个反馈，对比弱 Prompt 和强 Prompt 的结果。"""
    settings = get_settings()
    compare(get_client(settings), settings.model)


if __name__ == "__main__":
    run_example(main)
