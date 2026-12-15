"""作业 B02 的自测。

运行：
    uv run pytest lessons/01-basic/02-prompt-and-structured-output -q
"""

from __future__ import annotations

import json

import pytest
from agentkit.testing import ScriptedModel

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


def test_extract_succeeds_on_the_first_try() -> None:
    model = ScriptedModel([valid_json()])
    result = extract(model, TEXT)
    assert result.summary == VALID["summary"]
    assert model.call_count == 1
    assert "\n".join(str(m["content"]) for m in model.calls[0]).find(TEXT) >= 0


def test_extract_retries_and_tells_the_model_what_went_wrong() -> None:
    model = ScriptedModel(["这不是JSON，只是一段话。", valid_json()])
    result = extract(model, TEXT, max_retries=2)
    assert result.confidence == pytest.approx(0.86)
    assert model.call_count == 2
    first_call, second_call = model.calls
    # 原来的提示词原样保留，后面追加：模型上一次的坏输出，再追加一条让它改正的消息
    follow_up = second_call[len(first_call) :]
    assert second_call[: len(first_call)] == first_call
    assert follow_up[0] == {"role": "assistant", "content": "这不是JSON，只是一段话。"}
    assert follow_up[1]["role"] == "user"
    assert "json" in str(follow_up[1]["content"]).lower()


def test_extract_gives_up_after_max_retries() -> None:
    model = ScriptedModel(["坏输出一", "坏输出二", "坏输出三"])
    with pytest.raises(OutputParseError):
        extract(model, TEXT, max_retries=2)
    assert model.call_count == 3
