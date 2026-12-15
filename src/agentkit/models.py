"""模型的统一入口：真实模型和测试替身实现同一套接口。

为什么要包一层？把"依赖"（模型）作为参数传进来，测试时才能换成假的，
道理和前端里把 fetch 抽成可替换的 client 一样。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from openai import OpenAI

from agentkit.config import get_client, get_settings

# 一条消息就是一个字典，例如 {"role": "user", "content": "你好"}
Message = dict[str, Any]


@dataclass
class ToolCall:
    """模型发出的一次工具调用请求。arguments 是模型给出的原始 JSON 字符串。"""

    id: str
    name: str
    arguments: str = ""


@dataclass
class Turn:
    """模型的一轮回复：要么是纯文本，要么是若干个工具调用请求。"""

    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)

    @property
    def wants_tools(self) -> bool:
        return bool(self.tool_calls)


class ChatModel(Protocol):
    """所有模型（真的、假的）都要满足的接口。"""

    def complete(self, messages: list[Message], tools: list[dict[str, Any]] | None = None) -> Turn:
        """返回模型的一轮回复。传入 tools 时，模型可能请求调用工具。"""
        ...

    def chat(self, messages: list[Message]) -> str:
        """只要文本回复的简便写法。"""
        ...


class OpenAIChatModel:
    """通过 OpenAI 兼容接口调用真实模型。"""

    def __init__(self, client: OpenAI, model: str) -> None:
        self.client = client
        self.model = model

    @classmethod
    def from_env(cls) -> OpenAIChatModel:
        settings = get_settings()
        return cls(get_client(settings), settings.model)

    def complete(self, messages: list[Message], tools: list[dict[str, Any]] | None = None) -> Turn:
        extra: dict[str, Any] = {}
        if tools:
            extra = {"tools": tools, "tool_choice": "auto"}
        response = self.client.chat.completions.create(model=self.model, messages=messages, **extra)
        message = response.choices[0].message
        tool_calls = [
            ToolCall(id=call.id, name=call.function.name, arguments=call.function.arguments or "")
            for call in (message.tool_calls or [])
        ]
        return Turn(content=message.content or "", tool_calls=tool_calls)

    def chat(self, messages: list[Message]) -> str:
        return self.complete(messages).content


def assistant_message(turn: Turn) -> Message:
    """把模型的一轮回复转成可以放回历史的 assistant 消息。

    不要直接用 message.model_dump()：它会带上一堆值为 null 的字段，部分厂商会拒绝。
    """
    message: Message = {"role": "assistant", "content": turn.content}
    if turn.tool_calls:
        message["tool_calls"] = [
            {
                "id": call.id,
                "type": "function",
                "function": {"name": call.name, "arguments": call.arguments},
            }
            for call in turn.tool_calls
        ]
    return message
