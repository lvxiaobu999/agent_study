"""作业 B01：带记忆的聊天助手。

把 TODO 的地方补全，然后运行自测：

    uv run pytest lessons/01-basic/01-llm-basics -q

全部通过，作业就算完成。要求见同目录的 exercise.md。
"""

from __future__ import annotations

from typing import Any

from agentkit.models import Message


class ChatSession:
    """一个有记忆的聊天会话。

    model 只需要提供 chat(messages) -> str 方法，所以既可以是真模型，
    也可以是测试里的 ScriptedModel。
    """

    def __init__(self, model: Any, system_prompt: str, max_messages: int = 12) -> None:
        self.model = model
        self.max_messages = max_messages
        # 第 0 条永远是 system 消息
        self._messages: list[Message] = [{"role": "system", "content": system_prompt}]

    @property
    def messages(self) -> list[Message]:
        """当前的历史消息，第 0 条是 system。"""
        return self._messages

    def ask(self, user_text: str) -> str:
        """用户说一句话，返回助手的回复，并把这一问一答记进历史。"""
        # TODO 1：把用户消息追加进历史
        ...
        # TODO 2：把完整历史交给模型，拿到回复
        reply = ""
        # TODO 3：把模型的回复也追加进历史
        ...
        # TODO 4：裁剪历史，然后返回回复
        ...
        return reply

    def _trim(self) -> None:
        """历史太长时裁剪。

        规则：
        1. system 消息永远保留，并且永远排在第 0 条。
        2. 其余消息只保留最近 self.max_messages 条。
        3. 裁剪后，system 之后的第一条必须是 user 消息；
           如果排在前面的 assistant 消息对应的提问已经被裁掉了，把它也去掉。
        """
        # TODO 5
        ...
