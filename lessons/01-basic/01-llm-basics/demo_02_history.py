"""demo 02：多轮对话——"记忆"是你自己维护的。

【关键知识点】先读这一段，再往下看代码
======================================

[1] 模型没有记忆，"历史"就是你自己维护的 messages 列表

    每一轮对话都做同样的三件事：

        messages.append({"role": "user", "content": 用户说的话})      # 第 1 步
        response = client.chat.completions.create(model, messages)     # 第 2 步
        messages.append({"role": "assistant", "content": 模型的回复})  # 第 3 步

    所以 messages 会这样增长：
        [system]
        [system, user, assistant]
        [system, user, assistant, user, assistant]
        ...
    第 2 步每次发的都是"到目前为止的全部历史"。模型每次都从头读一遍，
    它并不记得上一轮发生过什么。

[2] 为什么第 3 步要你自己 append，不能指望模型

    create() 不保存任何东西。它的返回值 response 只是一次性的结果对象，
    不把它放进 messages，下一轮模型就看不到自己说过的话（见代码里的失忆实验）。

[3] reply = response.choices[0].message.content or ""

    content 的类型是 str | None（模型想调用工具时是 None），
    而 assistant 消息的 content 必须是字符串，所以用 or "" 把 None 变成空串。
    为什么不直接把 response.choices[0].message 放进 messages？它不是字典，
    转成字典时会带上一堆值为 null 的字段，部分厂商会拒绝。自己写最干净。

[4] 历史越来越长，是要付代价的

    每一轮都发全部历史，所以 response.usage.prompt_tokens 会一轮比一轮大：
    花钱越来越多，最后撞上上下文窗口的上限，直接报错。
    这就是作业要你"自动裁剪历史"的原因。

[5] 本课用到的三种 role（第 3 课还有第四种：tool）

    role="system"     开发者写的，设定身份和规则。放在第 0 条，全程不变
    role="user"       用户说的话
    role="assistant"  模型说过的话，由你亲手放进去

运行：
    uv run python lessons/01-basic/01-llm-basics/demo_02_history.py
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from openai import OpenAI

from agentkit.config import get_client, get_settings, run_example
from agentkit.models import Message

SYSTEM_PROMPT = "你是一个简洁的技术助手，回答不超过 80 字。"
EXIT_WORDS = {"exit", "quit", "q"}


def chat_loop(
    client: OpenAI,
    model: str,
    ask: Callable[[str], str] = input,
    say: Callable[..., Any] = print,
) -> list[Message]:
    """运行一个多轮对话：反复"读用户的话、发给模型、打印回复"，直到用户输入 exit（或 quit、q）。

    参数：
            client  OpenAI 客户端
            model   模型名
            ask     怎么读取用户输入，默认是 input。测试时换成一个假函数，就不用人真的打字
            say     怎么输出，默认是 print。测试时换成收集到列表里的函数

    返回：
            结束时的完整历史（messages 列表），第 0 条是 system 消息。
    """
    messages: list[Message] = [{"role": "system", "content": SYSTEM_PROMPT}]
    say("输入 exit 退出。先告诉它一个数字，再问它'我刚才说的数字是多少'，看看它记不记得。")
    while True:
        user_text = ask("你> ").strip()
        if user_text.lower() in EXIT_WORDS:
            return messages
        if not user_text:
            continue

        # [1] 第 1 步：用户说的话进历史
        messages.append({"role": "user", "content": user_text})

        # [1] 第 2 步：把"到目前为止的完整历史"发给模型。模型自己什么都不记得。
        response = client.chat.completions.create(model=model, messages=messages)

        # [3] content 可能是 None，用 or "" 兜住
        reply = response.choices[0].message.content or ""

        # [2] 第 3 步：模型的回复也要进历史。
        #    做个实验：注释掉下面这一行再运行，它就会"失忆"。
        messages.append({"role": "assistant", "content": reply})

        say(f"助手> {reply}")
        # [4] 留意这个数字：用真实模型聊得越久，它涨得越快
        say(f"      [历史里现在有 {len(messages)} 条消息，本轮输入 {response.usage.prompt_tokens} tokens]")
        say()


def main() -> None:
    """入口：读配置、创建客户端，开始多轮对话。"""
    settings = get_settings()
    chat_loop(get_client(settings), settings.model)


if __name__ == "__main__":
    run_example(main)
