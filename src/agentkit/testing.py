"""测试替身：类比前端测试里的 mock 函数——预设返回值，并记录每次收到的参数。"""

from __future__ import annotations

import copy
from collections.abc import Sequence
from typing import Any

from agentkit.models import Message, Turn


class ScriptedModel:
    """按剧本依次返回预设回复的假模型。

    用法::

        model = ScriptedModel(["第一条回复", "第二条回复"])
        model.chat([{"role": "user", "content": "你好"}])   # 返回 "第一条回复"
        model.calls                                        # 每次调用收到的 messages
    """

    def __init__(self, replies: Sequence[str | Turn]) -> None:
        self._replies: list[Turn] = [Turn(content=r) if isinstance(r, str) else r for r in replies]
        self.calls: list[list[Message]] = []
        self.tools_seen: list[list[dict[str, Any]] | None] = []

    def complete(self, messages: list[Message], tools: list[dict[str, Any]] | None = None) -> Turn:
        self.calls.append(copy.deepcopy(list(messages)))
        self.tools_seen.append(copy.deepcopy(tools))
        if not self._replies:
            raise AssertionError("ScriptedModel 的预设回复已经用完：模型被调用的次数比你预期的多。")
        return copy.deepcopy(self._replies.pop(0))

    def chat(self, messages: list[Message]) -> str:
        return self.complete(messages).content

    @property
    def call_count(self) -> int:
        return len(self.calls)
