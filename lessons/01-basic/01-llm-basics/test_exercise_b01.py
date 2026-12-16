"""作业 B01 的自测：直接连 .env 里配置的真实模型。

运行：
    uv run pytest lessons/01-basic/01-llm-basics -q

真实模型的措辞无法预测，所以这里不断言"模型说了什么"，只断言两件事：
你的代码发给模型的 messages，和你的代码存进历史的内容。
为了看见前者，测试用 RecordingClient 包住真实客户端（相当于前端的 jest.spyOn）：
行为完全不变，只是把每次请求记下来。
"""

from __future__ import annotations

from agentkit.config import get_client, get_settings
from agentkit.models import Message
from agentkit.testing import RecordingClient

from exercise_b01 import ChatSession

# 让模型原样复述用户的话：回复短（省 token），测试失败时打印出来的历史也一眼看得懂
SYSTEM = "你是一个回声机：原样重复用户说的这句话，不要加任何其他内容。"
SYSTEM_MESSAGE: Message = {"role": "system", "content": SYSTEM}


def new_session(max_messages: int = 12) -> tuple[ChatSession, RecordingClient]:
    """一个连着真实模型的会话，外加那个记下了每次请求的客户端。"""
    client = RecordingClient(get_client())
    session = ChatSession(client, get_settings().model, SYSTEM, max_messages=max_messages)
    return session, client


def user(text: str) -> Message:
    return {"role": "user", "content": text}


def assistant(text: str) -> Message:
    return {"role": "assistant", "content": text}


def test_system_prompt_is_always_the_first_message() -> None:
    session, _ = new_session()
    session.ask("你好")
    assert session.messages[0] == SYSTEM_MESSAGE


def test_sends_the_history_so_far_to_the_model() -> None:
    session, client = new_session()
    first_reply = session.ask("第一问")
    session.ask("第二问")
    # RecordingClient 记下了每次发给模型的 messages：第 2 次必须带着第 1 次的一问一答
    assert client.sent_messages[0] == [SYSTEM_MESSAGE, user("第一问")]
    assert client.sent_messages[1] == [SYSTEM_MESSAGE, user("第一问"), assistant(first_reply), user("第二问")]


def test_reply_is_returned_and_recorded() -> None:
    session, _ = new_session()
    reply = session.ask("第一问")
    assert isinstance(reply, str) and reply
    assert session.messages == [SYSTEM_MESSAGE, user("第一问"), assistant(reply)]


def test_trim_keeps_only_the_most_recent_messages() -> None:
    session, _ = new_session(max_messages=4)
    replies = [session.ask(question) for question in ("第一问", "第二问", "第三问")]
    assert session.messages == [
        SYSTEM_MESSAGE,
        user("第二问"),
        assistant(replies[1]),
        user("第三问"),
        assistant(replies[2]),
    ]


def test_history_never_starts_with_an_assistant_message() -> None:
    session, _ = new_session(max_messages=3)
    session.ask("第一问")
    second_reply = session.ask("第二问")
    # 最近的 3 条本来是 [第一句回复, 第二问, 第二句回复]，开头那句回复对应的提问已经被裁掉了
    assert session.messages == [SYSTEM_MESSAGE, user("第二问"), assistant(second_reply)]
