"""作业 B01 的自测。

运行：
    uv run pytest lessons/01-basic/01-llm-basics -q
"""

from __future__ import annotations

from agentkit.config import get_client, get_settings
from agentkit.testing import ScriptedModel

from exercise_b01 import ChatSession

SYSTEM = "你是一个简洁的助手"


def new_session(max_messages: int = 12, replies: tuple[str, ...] = ("回复一", "回复二", "回复三")):
    # model = ScriptedModel(list(replies))
    clien = get_client()
    settings = get_settings()
    model = settings.model
    return ChatSession(clien, model, SYSTEM, max_messages=max_messages), model


def test_system_prompt_is_always_the_first_message() -> None:
    session, _ = new_session()
    session.ask("你好")
    assert session.messages[0] == {"role": "system", "content": SYSTEM}


def test_sends_the_history_so_far_to_the_model() -> None:
    session, model = new_session()
    session.ask("第一问")
    session.ask("第二问")
    assert model.calls[0] == [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": "第一问"},
    ]
    assert model.calls[1] == [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": "第一问"},
        {"role": "assistant", "content": "回复一"},
        {"role": "user", "content": "第二问"},
    ]


def test_reply_is_returned_and_recorded() -> None:
    session, _ = new_session()
    assert session.ask("第一问") == "回复一"
    assert session.messages == [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": "第一问"},
        {"role": "assistant", "content": "回复一"},
    ]


def test_trim_keeps_only_the_most_recent_messages() -> None:
    session, _ = new_session(max_messages=4)
    for question in ("第一问", "第二问", "第三问"):
        session.ask(question)
    assert session.messages == [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": "第二问"},
        {"role": "assistant", "content": "回复二"},
        {"role": "user", "content": "第三问"},
        {"role": "assistant", "content": "回复三"},
    ]


def test_history_never_starts_with_an_assistant_message() -> None:
    session, _ = new_session(max_messages=3)
    session.ask("第一问")
    session.ask("第二问")
    # 最近的 3 条本来是 [回复一, 第二问, 回复二]，开头的"回复一"对应的提问已经被裁掉了
    assert session.messages == [
        {"role": "system", "content": SYSTEM},
        {"role": "user", "content": "第二问"},
        {"role": "assistant", "content": "回复二"},
    ]
