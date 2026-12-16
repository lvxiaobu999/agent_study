"""测试辅助：真实模型的"记录器"，以及按剧本回复的假模型。

这个课程里，作业的自测直接连真实模型。模型的措辞无法预测，所以测试该断言的是
"你的代码发给模型什么、存了什么"，而不是"模型说了什么"。RecordingClient 就是为此准备的：
它包在真实客户端外面，不改变任何行为，只把每次请求记下来。相当于前端的 jest.spyOn()。

只有当你需要精确编排模型每一步说什么时（例如"模型连续三次输出不合格"这种真实模型
不会稳定复现的情况），才需要 ScriptedModel 这样的假模型。它相当于 jest.fn() 加预设返回值。
"""

from __future__ import annotations

import copy
from collections.abc import Sequence
from typing import Any

from openai import OpenAI

from agentkit.models import Message, Turn


class RecordingClient:
    """包在真实客户端外面的一层记录器：行为和真客户端完全一样，只是把每次请求记下来。

    用法::

        client = RecordingClient(get_client())
        ... 你的代码照常调用 client.chat.completions.create(...) ...
        client.requests          每次 create() 收到的关键字参数，例如 client.requests[0]["model"]
        client.sent_messages     每次请求里发送的 messages

    记下来的是调用那一刻的副本：你的代码之后继续往 messages 里 append，不会影响记录。
    """

    def __init__(self, client: OpenAI) -> None:
        self._client = client
        self.requests: list[dict[str, Any]] = []
        # 只拦截 chat.completions.create 这一个调用
        self.chat = _RecordingChat(client.chat.completions, self.requests)

    @property
    def sent_messages(self) -> list[list[Message]]:
        """每次请求里发送的 messages。"""
        return [request["messages"] for request in self.requests]

    def __getattr__(self, name: str) -> Any:
        # 其余属性（base_url、models 等）原样转给真客户端
        return getattr(self._client, name)


class _RecordingChat:
    """对应 client.chat，你的代码只会用到它的 completions。"""

    def __init__(self, completions: Any, requests: list[dict[str, Any]]) -> None:
        self.completions = _RecordingCompletions(completions, requests)


class _RecordingCompletions:
    """对应 client.chat.completions：create() 先记录，再原样转给真客户端。"""

    def __init__(self, completions: Any, requests: list[dict[str, Any]]) -> None:
        self._completions = completions
        self._requests = requests

    def create(self, *args: Any, **kwargs: Any) -> Any:
        self._requests.append(copy.deepcopy(kwargs))
        return self._completions.create(*args, **kwargs)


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
