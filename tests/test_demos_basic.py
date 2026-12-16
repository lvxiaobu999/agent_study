"""基础阶段示例代码的离线冒烟测试：用假的 HTTP 服务顶替真实模型，确认示例的逻辑是对的。

这是仓库自己的回归测试，不需要 API Key。作业的自测在各课目录下，那些才直接连真实模型。

运行：
    uv run pytest tests/test_demos_basic.py -q
"""

from __future__ import annotations

import json
import sys

import pytest
from agentkit.config import Settings
from agentkit.models import OpenAIChatModel

from conftest import LESSONS, load_module


def settings_for(mock) -> Settings:
    return Settings(api_key="mock-key", base_url=str(mock.client.base_url).rstrip("/"), model=mock.model)

B01 = LESSONS / "01-basic" / "01-llm-basics"
B02 = LESSONS / "01-basic" / "02-prompt-and-structured-output"
B03 = LESSONS / "01-basic" / "03-tool-calling"


def quiet(*_: object, **__: object) -> None:
    pass


# ---------- B01 ----------


def test_b01_demo_01_hello_prints_reply_and_usage(mock_llm, capsys) -> None:
    demo = load_module(B01 / "demo_01_hello.py")
    demo.hello(mock_llm(["Token 是模型处理文本的最小单位。"]).client, "mock-model")
    out = capsys.readouterr().out
    assert "Token 是模型处理文本的最小单位。" in out
    assert "finish_reason = stop" in out
    assert "输入 20 + 输出 10 = 30" in out
    # 文件末尾把整个 response 打印出来，让初学者看到全部字段
    assert '"object": "chat.completion"' in out
    assert '"prompt_tokens": 20' in out
    assert '"finish_reason": "stop"' in out


def test_b01_demo_02_chat_loop_carries_the_history(mock_llm) -> None:
    demo = load_module(B01 / "demo_02_history.py")
    mock = mock_llm(["第一次回复", "第二次回复", "用不到了"])
    answers = iter(["我叫小明", "我叫什么", "exit"])
    said: list[str] = []
    collect = lambda *parts: said.append(" ".join(str(part) for part in parts))  # noqa: E731
    history = demo.chat_loop(mock.client, "mock-model", ask=lambda prompt: next(answers), say=collect)
    assert any("本轮输入 20 tokens" in line for line in said)
    system = {"role": "system", "content": demo.SYSTEM_PROMPT}
    assert history == [
        system,
        {"role": "user", "content": "我叫小明"},
        {"role": "assistant", "content": "第一次回复"},
        {"role": "user", "content": "我叫什么"},
        {"role": "assistant", "content": "第二次回复"},
    ]
    # 第二次请求里带着第一次的一问一答
    assert mock.sent_messages[1] == history[:4]


def test_b01_demo_03_stream_collects_the_pieces(mock_llm) -> None:
    demo = load_module(B01 / "demo_03_stream.py")
    mock = mock_llm(["这是流式回复的内容"])
    pieces: list[str] = []
    messages = [{"role": "user", "content": "hi"}]
    full = demo.stream_reply(mock.client, "mock-model", messages, pieces.append)
    assert full == "这是流式回复的内容"
    assert "".join(pieces) == full
    assert len(pieces) > 1
    assert mock.requests[0]["stream"] is True


def test_b01_demo_03_exposes_the_raw_chunks(mock_llm) -> None:
    demo = load_module(B01 / "demo_03_stream.py")
    mock = mock_llm(["你好，世界"])
    chunks: list[object] = []
    demo.stream_reply(mock.client, "mock-model", [{"role": "user", "content": "hi"}], quiet, on_chunk=chunks.append)
    assert len(chunks) == 4
    assert chunks[0].choices[0].delta.role == "assistant"
    assert all(chunk.choices[0].finish_reason is None for chunk in chunks[:-1])
    assert chunks[-1].choices[0].finish_reason == "stop"
    assert chunks[-1].usage.total_tokens == 30


def test_b01_demo_03_raw_mode_prints_each_chunk(mock_llm, monkeypatch, capsys) -> None:
    demo = load_module(B01 / "demo_03_stream.py")
    mock = mock_llm(["你好，世界"])
    monkeypatch.setattr(demo, "get_client", lambda settings: mock.client)
    monkeypatch.setattr(demo, "get_settings", lambda: settings_for(mock))
    monkeypatch.setattr(sys, "argv", ["demo_03_stream.py", "--raw", "打个招呼"])
    demo.main()
    out = capsys.readouterr().out
    assert mock.requests[0]["messages"] == [{"role": "user", "content": "打个招呼"}]
    assert "本次共收到 4 块" in out
    assert "第 1 块" in out and '"role": "assistant"' in out
    assert '"finish_reason": "stop"' in out
    assert "完整回复：\n你好，世界" in out


def test_b01_demo_03_keeps_reasoning_out_of_the_reply(mock_llm, monkeypatch, capsys) -> None:
    # 带思考过程的模型（例如 DeepSeek）会先推送 reasoning_content：raw 模式分开计数，思考内容不混进正文
    demo = load_module(B01 / "demo_03_stream.py")
    mock = mock_llm([{"content": "你好，世界", "reasoning_content": "用户打了个招呼，我该问好"}])
    monkeypatch.setattr(demo, "get_client", lambda settings: mock.client)
    monkeypatch.setattr(demo, "get_settings", lambda: settings_for(mock))
    monkeypatch.setattr(sys, "argv", ["demo_03_stream.py", "--raw", "打个招呼"])
    demo.main()
    out = capsys.readouterr().out
    assert "本次共收到 5 块：2 块带正文（delta.content），1 块带思考过程（delta.reasoning_content）" in out
    assert "完整回复：\n你好，世界" in out
    assert "问好" not in out.split("完整回复：")[1]


# ---------- B02 ----------


def test_b02_demo_01_sends_both_prompts_with_the_feedback(mock_llm) -> None:
    demo = load_module(B02 / "demo_01_prompt_anatomy.py")
    mock = mock_llm(["弱的结果", "强的结果"])
    assert demo.compare(mock.client, "mock-model", say=quiet) == ("弱的结果", "强的结果")
    weak_request, strong_request = mock.sent_messages
    assert demo.WEAK_PROMPT in weak_request[0]["content"]
    assert demo.STRONG_PROMPT in strong_request[0]["content"]
    assert demo.FEEDBACK in weak_request[0]["content"] and demo.FEEDBACK in strong_request[0]["content"]
    assert mock.requests[0]["temperature"] == 0.2


def test_b02_demo_02_pydantic_validates_and_reports(mock_llm, capsys) -> None:
    demo = load_module(B02 / "demo_02_pydantic.py")
    demo.main()
    out = capsys.readouterr().out
    assert '"severity"' in out
    assert "Safari 上点击登录无响应，严重程度 中" in out
    # model_dump_json() 输出的是紧凑 JSON（冒号后面没有空格）
    assert '"suspected_component":"LoginForm"' in out
    assert "severity: Input should be" in out
    assert "reproduce_steps: Input should be a valid list" in out


def test_b02_demo_03_accepts_a_good_first_answer(mock_llm) -> None:
    demo = load_module(B02 / "demo_03_structured_output.py")
    reply = json.dumps(
        {
            "title": "提交订单失败",
            "severity": "中",
            "reproduce_steps": ["点击提交订单"],
            "suspected_component": "OrderPage",
        },
        ensure_ascii=False,
    )
    mock = mock_llm([reply])
    report = demo.extract_bug_report(mock.client, "mock-model", say=quiet)
    assert report.title == "提交订单失败"
    assert report.severity == "中"
    assert mock.requests[0]["response_format"] == {"type": "json_object"}
    assert mock.requests[0]["temperature"] == 0


def test_b02_demo_03_retries_with_feedback_and_accepts_fenced_json(mock_llm) -> None:
    demo = load_module(B02 / "demo_03_structured_output.py")
    good = {
        "title": "提交订单失败",
        "severity": "中",
        "reproduce_steps": ["点击提交订单"],
        "suspected_component": "OrderPage",
    }
    mock = mock_llm(["抱歉，我不知道怎么处理", f"结果如下：\n```json\n{json.dumps(good, ensure_ascii=False)}\n```"])
    logs: list[str] = []
    report = demo.extract_bug_report(mock.client, "mock-model", say=logs.append, max_retries=2)
    assert report.suspected_component == "OrderPage"
    assert len(mock.requests) == 2
    first, second = mock.sent_messages
    # 第二次请求 = 原来的两条消息 + 模型的坏输出 + 一条指出问题的消息
    follow_up = second[len(first) :]
    assert second[: len(first)] == first
    assert follow_up[0] == {"role": "assistant", "content": "抱歉，我不知道怎么处理"}
    assert follow_up[1]["role"] == "user" and "不符合要求" in follow_up[1]["content"]
    assert any("校验失败" in line for line in logs) and any("校验通过" in line for line in logs)


def test_b02_demo_03_gives_up_after_the_retries(mock_llm) -> None:
    demo = load_module(B02 / "demo_03_structured_output.py")
    mock = mock_llm(["还是不对"])
    with pytest.raises(RuntimeError, match="重试"):
        demo.extract_bug_report(mock.client, "mock-model", say=quiet, max_retries=2)
    assert len(mock.requests) == 3


# ---------- B03 ----------


def test_b03_demo_01_shows_hand_written_and_generated_schema(capsys) -> None:
    demo = load_module(B03 / "demo_01_tool_schema.py")
    demo.main()
    out = capsys.readouterr().out
    assert out.count('"name": "get_weather"') == 2
    assert demo.generated_schema()["function"]["parameters"]["required"] == ["city"]


def test_b03_demo_02_runs_a_full_tool_roundtrip(mock_llm) -> None:
    demo = load_module(B03 / "demo_02_tool_call_roundtrip.py")
    mock = mock_llm(
        [{"tool_calls": [{"name": "get_weather", "arguments": {"city": "北京"}}]}, "北京今天晴，气温 25。"]
    )
    logs: list[str] = []
    final = demo.run_tool_roundtrip(OpenAIChatModel(mock.client, "mock-model"), "北京天气", say=logs.append)
    assert final == "北京今天晴，气温 25。"

    first, second = mock.sent_messages
    assert first == [{"role": "user", "content": "北京天气"}]
    assert [tool["function"]["name"] for tool in mock.requests[0]["tools"]] == ["get_weather", "add"]
    assert mock.requests[0]["tool_choice"] == "auto"
    assert second == [
        {"role": "user", "content": "北京天气"},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "id": "call_0",
                    "type": "function",
                    "function": {"name": "get_weather", "arguments": '{"city": "北京"}'},
                }
            ],
        },
        {"role": "tool", "tool_call_id": "call_0", "content": '{"city": "北京", "天气": "晴", "气温": "25"}'},
    ]
    assert "tools" not in mock.requests[1]
    assert any("[模型请求调用工具] get_weather" in line for line in logs)
    assert any("[程序执行结果]" in line for line in logs)
    # 回合中途会把第 2 轮要发的完整历史打印出来，让初学者看到 tool 消息的格式
    history_dump = logs[logs.index("[第 2 轮发给模型的历史]") + 1]
    assert json.loads(history_dump) == second


def test_b03_demo_02_answers_directly_when_no_tool_is_needed(mock_llm) -> None:
    demo = load_module(B03 / "demo_02_tool_call_roundtrip.py")
    mock = mock_llm(["我是一个助手。"])
    final = demo.run_tool_roundtrip(OpenAIChatModel(mock.client, "mock-model"), "介绍你自己", say=quiet)
    assert final == "我是一个助手。"
    assert len(mock.requests) == 1


def test_b03_demo_03_naive_crashes_and_safe_reports(capsys) -> None:
    demo = load_module(B03 / "demo_03_when_things_go_wrong.py")
    demo.main()
    out = capsys.readouterr().out
    assert out.count("程序崩溃") == len(demo.BAD_CALLS)
    assert out.count("兜底后：错误") == len(demo.BAD_CALLS)
    assert "没有名为 get_wether 的工具" in out
    assert "不是合法 JSON" in out
    assert "RuntimeError: 数据库连不上" in out
