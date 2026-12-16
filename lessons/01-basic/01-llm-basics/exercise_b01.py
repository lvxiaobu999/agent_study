"""作业 B01：带记忆的聊天助手。

把 TODO 的地方补全，然后运行自测：

    uv run pytest lessons/01-basic/01-llm-basics -q

全部通过，作业就算完成。要求见同目录的 exercise.md。
"""

from __future__ import annotations

from typing import Any

from openai import OpenAI

from agentkit.models import Message


class ChatSession:
    """一个有记忆的聊天会话。

    model 只需要提供 chat(messages) -> str 方法，所以既可以是真模型，
    也可以是测试里的 ScriptedModel。
    """

    def __init__(self, client: OpenAI, model: Any, system_prompt: str, max_messages: int = 12) -> None:
        self.model = model
        self.client = client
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
        messages: list[Message] = self.messages
        messages.append({"role": "user", "content": user_text})
        # TODO 2：把完整历史交给模型，拿到回复
        response = self.client.chat.completions.create(model=self.model, messages=messages)
        reply = response.choices[0].message.content or ''
        # TODO 3：把模型的回复也追加进历史
        messages.append({'role': 'assistant', 'content': reply})
        self._messages = messages
        # TODO 4：裁剪历史，然后返回回复
        self._trim()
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
        system_message = self.messages[0]
        rest_messages = self.messages[1:]
        # 规则 2：其余消息只保留最近 max_messages 条
        if len(rest_messages) > self.max_messages:
            rest_messages = rest_messages[-self.max_messages:]
        # 规则 3：开头的 assistant 消息，对应的提问已经被裁掉了，把它也去掉
        while rest_messages and rest_messages[0]["role"] == "assistant":
            rest_messages = rest_messages[1:]
        # 规则 1：system 永远排第 0 条
        self._messages = [system_message, *rest_messages]

