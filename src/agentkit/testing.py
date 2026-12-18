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
        """包住一个真实客户端。client 通常就是 get_client() 的返回值。

        包装之后行为和原来完全一样：你的代码照常写 client.chat.completions.create(...)，
        区别只是每次调用都会被记到 self.requests 里。
        """
        self._client = client
        self.requests: list[dict[str, Any]] = []
        # 只拦截 chat.completions.create 这一个调用
        self.chat = _RecordingChat(client.chat.completions, self.requests)

    @property
    def sent_messages(self) -> list[list[Message]]:
        """每次请求里发送的 messages，按调用顺序排成列表。

        sent_messages[0] 是第 1 次请求发的消息，sent_messages[1] 是第 2 次发的……
        等价于 [request["messages"] for request in self.requests]。
        测试里用它断言"第 2 次请求有没有带上第 1 次的一问一答"。
        """
        return [request["messages"] for request in self.requests]

    def __getattr__(self, name: str) -> Any:
        """没有在本类里定义的属性，一律转给里面的真客户端。

        例如 client.base_url、client.models.list()：本类只拦了 chat.completions.create 这一个调用，
        其余属性都靠这个方法原样转给包在里面的真客户端，所以用起来和真客户端没有区别。
        """
        return getattr(self._client, name)


class _RecordingChat:
    """对应 client.chat，你的代码只会用到它的 completions。"""

    def __init__(self, completions: Any, requests: list[dict[str, Any]]) -> None:
        """completions 是真客户端的 client.chat.completions；requests 是共用的记录列表。"""
        self.completions = _RecordingCompletions(completions, requests)


class _RecordingCompletions:
    """对应 client.chat.completions：create() 先记录，再原样转给真客户端。"""

    def __init__(self, completions: Any, requests: list[dict[str, Any]]) -> None:
        """保存真客户端的 completions 和共用的记录列表。"""
        self._completions = completions
        self._requests = requests

    def create(self, *args: Any, **kwargs: Any) -> Any:
        """先记下这次请求，再原样转给真客户端。

        记的是关键字参数在调用那一刻的深拷贝（copy.deepcopy）：你的代码之后继续往 messages
        里 append，不会改变已经记下的内容。返回值就是真客户端的返回值，没有任何改动。
        """
        self._requests.append(copy.deepcopy(kwargs))
        return self._completions.create(*args, **kwargs)


class ScriptedModel:
    """按剧本依次返回预设回复的假模型。它实现了 ChatModel 接口，所以能顶替真模型。

    用法::

        model = ScriptedModel(["第一条回复", "第二条回复"])
        model.chat([{"role": "user", "content": "你好"}])   # 返回 "第一条回复"
        model.calls                                        # 每次调用收到的 messages

    属性：
        calls       一个列表，按调用顺序记下每次收到的 messages
        tools_seen  一个列表，按调用顺序记下每次收到的 tools（没传就是 None）
        call_count  被调用的次数，等价于 len(calls)

    什么时候用：需要精确编排"模型每一步说什么"的时候，例如"模型连续三次输出不合格"。
    真实模型不会稳定复现这种情况，只能用假模型来测。作业的自测直接连真实模型，平时用不到它。
    """

    def __init__(self, replies: Sequence[str | Turn]) -> None:
        """按顺序准备好模型的回复。

        参数：
            replies  依次要返回的回复。每一项可以是一个字符串（当作纯文本回复），
                     也可以是一个 Turn（需要模拟工具调用时用）
        """
        self._replies: list[Turn] = [Turn(content=r) if isinstance(r, str) else r for r in replies]
        self.calls: list[list[Message]] = []
        self.tools_seen: list[list[dict[str, Any]] | None] = []

    def complete(self, messages: list[Message], tools: list[dict[str, Any]] | None = None) -> Turn:
        """返回剧本里的下一条回复，并记下这次收到的 messages 和 tools。

        被调用的次数超过剧本长度时抛 AssertionError：说明被测代码调用模型的次数比你预期的多。
        """
        self.calls.append(copy.deepcopy(list(messages)))
        self.tools_seen.append(copy.deepcopy(tools))
        if not self._replies:
            raise AssertionError("ScriptedModel 的预设回复已经用完：模型被调用的次数比你预期的多。")
        return copy.deepcopy(self._replies.pop(0))

    def chat(self, messages: list[Message]) -> str:
        """只要文字时的简便写法，等价于 complete(messages).content。"""
        return self.complete(messages).content

    @property
    def call_count(self) -> int:
        """到目前为止被调用了几次，等价于 len(self.calls)。"""
        return len(self.calls)
