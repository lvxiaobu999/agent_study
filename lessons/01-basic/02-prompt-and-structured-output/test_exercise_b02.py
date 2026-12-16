"""作业 B02 的自测：前 7 个只测你自己的代码，后 4 个直接连 .env 里配置的真实模型。

运行：
    uv run pytest lessons/01-basic/02-prompt-and-structured-output -q

真实模型的措辞无法预测，连"第一次输出合不合格"都无法预测。所以后 4 个测试里，前 3 个
（关于重试的三条要求）把解析这一步换成了由测试控制的版本，只断言"发给模型什么、调用了几次"；
最后一个不替换任何东西，检查你的提示词和解析在真实模型上确实能跑通（允许重试）。
为了看见"发给了模型什么"，测试用 RecordingClient 包住真实客户端（相当于前端的 jest.spyOn）。
"""

from __future__ import annotations

import json

import pytest
from agentkit.config import get_client, get_settings
from agentkit.testing import RecordingClient

import exercise_b02
from exercise_b02 import ExtractResult, OutputParseError, build_extraction_prompt, extract, parse_extraction

TEXT = "新版首页加载快了很多，就是暗色模式下按钮看不清。"

VALID = {
    "summary": "新版本性能提升，但暗色模式有显示问题",
    "keywords": ["性能", "暗色模式", "按钮"],
    "sentiment": "正面",
    "confidence": 0.86,
}


def valid_json() -> str:
    return json.dumps(VALID, ensure_ascii=False)


def test_prompt_contains_the_text_the_schema_and_the_json_rule() -> None:
    messages = build_extraction_prompt(TEXT)
    assert isinstance(messages, list) and messages
    assert all(message["role"] in {"system", "user"} for message in messages)
    content = "\n".join(str(message["content"]) for message in messages)
    assert TEXT in content
    assert "json" in content.lower()
    for field in ("summary", "keywords", "sentiment", "confidence"):
        assert field in content


def test_parse_plain_json() -> None:
    result = parse_extraction(valid_json())
    assert isinstance(result, ExtractResult)
    assert result.summary == VALID["summary"]
    assert result.keywords == VALID["keywords"]
    assert result.sentiment == "正面"
    assert result.confidence == pytest.approx(0.86)


def test_parse_json_inside_a_code_fence() -> None:
    reply = f"```json\n{valid_json()}\n```"
    assert parse_extraction(reply).keywords == ["性能", "暗色模式", "按钮"]


def test_parse_json_surrounded_by_explanation() -> None:
    reply = f"好的，抽取结果如下：\n\n{valid_json()}\n\n以上，希望有帮助。"
    assert parse_extraction(reply).sentiment == "正面"


def test_plain_text_is_a_parse_error() -> None:
    with pytest.raises(OutputParseError):
        parse_extraction("抱歉，这段文字我无法理解。")


def test_broken_json_is_a_parse_error() -> None:
    with pytest.raises(OutputParseError):
        parse_extraction('{"summary": "少了右括号", ')


def test_schema_violations_are_parse_errors() -> None:
    bad_cases = [
        {**VALID, "confidence": 1.5},
        {**VALID, "sentiment": "未知"},
        {**VALID, "keywords": "性能"},
        {k: v for k, v in VALID.items() if k != "summary"},
    ]
    for bad in bad_cases:
        with pytest.raises(OutputParseError):
            parse_extraction(json.dumps(bad, ensure_ascii=False))


# ---------- extract：下面四个测试会真实调用模型 ----------


def real_model() -> tuple[RecordingClient, str]:
    """一个连着真实模型、并且会记录每次请求的客户端，以及模型名。"""
    return RecordingClient(get_client()), get_settings().model


def accept(reply: str) -> ExtractResult:
    """不解析，直接把模型的回复当成合格的。前三个测试只关心调用了几次、追加了什么消息。"""
    return ExtractResult.model_validate(VALID)


def test_extract_succeeds_on_the_first_try(monkeypatch: pytest.MonkeyPatch) -> None:
    client, model = real_model()
    # 真实模型的第一次输出不一定合格（不合格时会怎样，是下一个测试的事）。所以这里让解析
    # 一拿到回复就算成功，测的才是你的代码：成功时不会多调用模型
    monkeypatch.setattr(exercise_b02, "parse_extraction", accept)
    result = extract(client, model, TEXT)
    assert isinstance(result, ExtractResult)
    assert len(client.requests) == 1
    assert TEXT in "\n".join(str(m["content"]) for m in client.requests[0]["messages"])


def test_extract_retries_and_tells_the_model_what_went_wrong(monkeypatch: pytest.MonkeyPatch) -> None:
    client, model = real_model()
    # 真实模型不会按测试的意思"第一次故意输出错"，所以让解析这一步第一次故意失败：
    # 相当于 jest.spyOn(...).mockRejectedValueOnce(...)。模型仍然真实参与，只是第一次的结果被判为不合格
    replies: list[str] = []

    def fail_once(reply: str) -> ExtractResult:
        replies.append(reply)
        if len(replies) == 1:
            raise OutputParseError("confidence: Input should be less than or equal to 1")
        return accept(reply)

    monkeypatch.setattr(exercise_b02, "parse_extraction", fail_once)
    result = extract(client, model, TEXT, max_retries=2)
    assert isinstance(result, ExtractResult)
    assert len(client.requests) == 2
    first, second = client.sent_messages
    # 原来的提示词原样保留，后面追加：模型上一次的输出，再追加一条让它改正的消息
    follow_up = second[len(first) :]
    assert second[: len(first)] == first
    assert follow_up[0] == {"role": "assistant", "content": replies[0]}
    assert follow_up[1]["role"] == "user"
    assert "json" in str(follow_up[1]["content"]).lower()


def test_extract_gives_up_after_max_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    client, model = real_model()

    def always_fails(reply: str) -> ExtractResult:
        raise OutputParseError("测试里故意把每一次输出都判为不合格")

    monkeypatch.setattr(exercise_b02, "parse_extraction", always_fails)
    with pytest.raises(OutputParseError):
        extract(client, model, TEXT, max_retries=2)
    assert len(client.requests) == 3


def test_extract_works_end_to_end_with_the_real_model() -> None:
    """不用任何替身：你的提示词、你的解析、真实模型。允许重试，最多 3 次调用内拿到合格的结果。"""
    client, model = real_model()
    result = extract(client, model, TEXT)
    assert isinstance(result, ExtractResult)
    # 如果这里失败，先看上面打印的模型输出：连续三次都不合格，多半是提示词没把结构说清楚
    assert 1 <= len(client.requests) <= 3
