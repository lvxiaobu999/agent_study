"""离线的假大模型服务：不需要 API Key，也不花一分钱，就能把示例代码完整跑一遍。

它在 HTTP 层模仿 OpenAI 兼容接口：收到请求后，按剧本返回普通响应或 SSE 流式响应。
只在测试里使用，学习时不需要读懂它。
"""

from __future__ import annotations

import json
from typing import Any

import httpx2
from openai import OpenAI

BASE_URL = "http://mock-llm.invalid/v1"

# 剧本里的一项：字符串表示纯文本回复；字典表示工具调用（可以附带 content），
# 也可以用 reasoning_content 模拟带思考过程的模型（例如 DeepSeek）。
ScriptItem = str | dict[str, Any]


def _usage(prompt: int, completion: int) -> dict[str, int]:
    return {"prompt_tokens": prompt, "completion_tokens": completion, "total_tokens": prompt + completion}


def _sse(events: list[dict[str, Any]]) -> bytes:
    body = "".join(f"data: {json.dumps(event, ensure_ascii=False)}\n\n" for event in events)
    return (body + "data: [DONE]\n\n").encode("utf-8")


class MockLLM:
    """按剧本依次回复的假服务。剧本用完后，会一直重复最后一项。"""

    def __init__(
        self,
        script: list[ScriptItem],
        model: str = "mock-model",
        models: list[str] | None = None,
        supports_models: bool = True,
    ) -> None:
        self.model = model
        self.requests: list[dict[str, Any]] = []
        self._script = script
        # "列出模型"接口返回的模型列表；supports_models=False 模拟不支持该接口的厂商
        self._models = [model] if models is None else models
        self._supports_models = supports_models
        self._http = httpx2.Client(transport=httpx2.MockTransport(self._handle))
        self.client = OpenAI(api_key="mock-key", base_url=BASE_URL, http_client=self._http, max_retries=0)

    @property
    def sent_messages(self) -> list[list[dict[str, Any]]]:
        """每次请求里发送的 messages。"""
        return [request["messages"] for request in self.requests]

    def _handle(self, request: httpx2.Request) -> httpx2.Response:
        if request.url.path.endswith("/models"):
            if not self._supports_models:
                return httpx2.Response(404, json={"error": {"message": "not found", "type": "invalid_request_error"}})
            return httpx2.Response(
                200,
                json={"object": "list", "data": [{"id": model_id, "object": "model"} for model_id in self._models]},
            )
        body = json.loads(request.content)
        self.requests.append(body)
        item = self._script[min(len(self.requests), len(self._script)) - 1]
        if body.get("stream"):
            return httpx2.Response(
                200,
                headers={"content-type": "text/event-stream"},
                content=_sse(self._stream_events(item)),
            )
        return httpx2.Response(200, json=self._completion(item))

    def _message(self, item: ScriptItem) -> tuple[dict[str, Any], str]:
        if isinstance(item, str):
            return {"role": "assistant", "content": item}, "stop"
        calls = []
        for index, call in enumerate(item.get("tool_calls") or []):
            arguments = call["arguments"]
            calls.append(
                {
                    "id": f"call_{index}",
                    "type": "function",
                    "function": {
                        "name": call["name"],
                        "arguments": arguments if isinstance(arguments, str) else json.dumps(arguments, ensure_ascii=False),
                    },
                }
            )
        message: dict[str, Any] = {"role": "assistant", "content": item.get("content"), "tool_calls": calls}
        if item.get("reasoning_content"):
            message["reasoning_content"] = item["reasoning_content"]
        return message, "tool_calls" if calls else "stop"

    def _completion(self, item: ScriptItem) -> dict[str, Any]:
        message, finish_reason = self._message(item)
        return {
            "id": "chatcmpl-mock",
            "object": "chat.completion",
            "created": 0,
            "model": self.model,
            "choices": [{"index": 0, "message": message, "finish_reason": finish_reason}],
            "usage": _usage(20, 10),
        }

    def _stream_events(self, item: ScriptItem) -> list[dict[str, Any]]:
        def chunk(delta: dict[str, Any], finish_reason: str | None = None, **extra: Any) -> dict[str, Any]:
            return {
                "id": "chatcmpl-mock",
                "object": "chat.completion.chunk",
                "created": 0,
                "model": self.model,
                "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
                **extra,
            }

        message, finish_reason = self._message(item)
        events = [chunk({"role": "assistant", "content": ""})]
        # 带思考过程的模型：先推送思考内容，之后才开始推送正文
        if message.get("reasoning_content"):
            events.append(chunk({"reasoning_content": message["reasoning_content"]}))
        content = message.get("content")
        if content:
            middle = max(1, len(content) // 2)
            events.append(chunk({"content": content[:middle]}))
            events.append(chunk({"content": content[middle:]}))
        for index, call in enumerate(message.get("tool_calls") or []):
            events.append(
                chunk(
                    {
                        "tool_calls": [
                            {
                                "index": index,
                                "id": call["id"],
                                "type": "function",
                                "function": {"name": call["function"]["name"], "arguments": ""},
                            }
                        ]
                    }
                )
            )
            events.append(
                chunk({"tool_calls": [{"index": index, "function": {"arguments": call["function"]["arguments"]}}]})
            )
        events.append(chunk({}, finish_reason, usage=_usage(20, 10)))
        return events
