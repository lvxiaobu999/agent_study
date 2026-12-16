"""agentkit 自身的离线测试：配置读取、模型封装、测试辅助（记录器和假模型）。

真实模型用 MockLLM 顶替，所以不需要 API Key。作业的自测在各课目录下，那才是直接连真实模型的。
"""

from __future__ import annotations

import pytest

import agentkit.config as config
from agentkit.config import Settings, get_client, get_settings
from agentkit.models import OpenAIChatModel, ToolCall, Turn, assistant_message
from agentkit.testing import RecordingClient, ScriptedModel


def no_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """让测试不受你本机 .env 的影响。"""
    monkeypatch.setattr(config, "load_env", lambda: None)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)


def test_missing_key_gives_clear_error(monkeypatch: pytest.MonkeyPatch) -> None:
    no_env(monkeypatch)
    with pytest.raises(RuntimeError, match="LLM_API_KEY"):
        get_settings()


def test_placeholder_key_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    no_env(monkeypatch)
    monkeypatch.setenv("LLM_API_KEY", "把这里换成你的key")
    with pytest.raises(RuntimeError, match="占位"):
        get_settings()


def test_defaults_when_only_key_is_set(monkeypatch: pytest.MonkeyPatch) -> None:
    no_env(monkeypatch)
    monkeypatch.setenv("LLM_API_KEY", "sk-test")
    settings = get_settings()
    assert settings == Settings(api_key="sk-test", base_url=config.DEFAULT_BASE_URL, model=config.DEFAULT_MODEL)


def test_env_overrides_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    no_env(monkeypatch)
    monkeypatch.setenv("LLM_API_KEY", " sk-test ")
    monkeypatch.setenv("LLM_BASE_URL", "https://api.deepseek.com")
    monkeypatch.setenv("LLM_MODEL", "deepseek-flash")
    assert get_settings() == Settings(
        api_key="sk-test", base_url="https://api.deepseek.com", model="deepseek-flash"
    )


def test_client_uses_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    client = get_client(Settings(api_key="k", base_url="https://example.test/v1", model="m"), max_retries=0)
    assert str(client.base_url) == "https://example.test/v1/"
    assert client.max_retries == 0


def test_scripted_model_returns_replies_in_order_and_records_calls() -> None:
    model = ScriptedModel(["第一条", "第二条"])
    messages = [{"role": "user", "content": "你好"}]
    assert model.chat(messages) == "第一条"
    assert model.chat(messages) == "第二条"
    assert model.calls == [messages, messages]
    assert model.call_count == 2


def test_scripted_model_records_a_copy_not_a_reference() -> None:
    model = ScriptedModel(["ok"])
    messages = [{"role": "user", "content": "你好"}]
    model.chat(messages)
    messages.append({"role": "assistant", "content": "被改动了"})
    assert model.calls[0] == [{"role": "user", "content": "你好"}]


def test_scripted_model_can_play_tool_calls() -> None:
    turn = Turn(tool_calls=[ToolCall(id="call_1", name="add", arguments='{"a": 1}')])
    model = ScriptedModel([turn])
    tools = [{"type": "function", "function": {"name": "add"}}]
    assert model.complete([], tools).wants_tools is True
    assert model.tools_seen == [tools]


def test_scripted_model_tells_you_when_calls_exceed_the_script() -> None:
    model = ScriptedModel(["只有一条"])
    model.chat([])
    with pytest.raises(AssertionError, match="用完"):
        model.chat([])


def test_recording_client_passes_requests_through_and_records_them(mock_llm) -> None:
    mock = mock_llm(["你好，我是mock模型"])
    client = RecordingClient(mock.client)
    response = client.chat.completions.create(model="mock-model", messages=[{"role": "user", "content": "hi"}])
    assert response.choices[0].message.content == "你好，我是mock模型"
    assert client.requests == [{"model": "mock-model", "messages": [{"role": "user", "content": "hi"}]}]
    assert client.sent_messages == [[{"role": "user", "content": "hi"}]]
    assert len(mock.requests) == 1


def test_recording_client_records_a_snapshot_not_a_reference(mock_llm) -> None:
    mock = mock_llm(["好的"])
    client = RecordingClient(mock.client)
    messages = [{"role": "user", "content": "你好"}]
    client.chat.completions.create(model="mock-model", messages=messages)
    messages.append({"role": "assistant", "content": "被改动了"})
    assert client.sent_messages == [[{"role": "user", "content": "你好"}]]


def test_recording_client_works_with_streams_too(mock_llm) -> None:
    mock = mock_llm(["流式回复"])
    client = RecordingClient(mock.client)
    stream = client.chat.completions.create(model="mock-model", messages=[{"role": "user", "content": "hi"}], stream=True)
    assert "".join(chunk.choices[0].delta.content or "" for chunk in stream if chunk.choices) == "流式回复"
    assert client.requests[0]["stream"] is True


def test_recording_client_leaves_everything_else_to_the_real_client(mock_llm) -> None:
    mock = mock_llm(["好的"])
    client = RecordingClient(mock.client)
    assert client.base_url == mock.client.base_url
    assert [model.id for model in client.models.list().data] == ["mock-model"]


def test_openai_model_chat(mock_llm) -> None:
    mock = mock_llm(["你好，我是mock模型"])
    model = OpenAIChatModel(mock.client, "mock-model")
    assert model.chat([{"role": "user", "content": "hi"}]) == "你好，我是mock模型"
    assert mock.requests[0]["model"] == "mock-model"


def test_openai_model_sends_tools_only_when_given(mock_llm) -> None:
    mock = mock_llm(["好的"])
    model = OpenAIChatModel(mock.client, "mock-model")
    model.complete([{"role": "user", "content": "hi"}])
    model.complete([{"role": "user", "content": "hi"}], [{"type": "function", "function": {"name": "add"}}])
    assert "tools" not in mock.requests[0]
    assert mock.requests[1]["tool_choice"] == "auto"


def test_openai_model_parses_tool_calls(mock_llm) -> None:
    mock = mock_llm([{"tool_calls": [{"name": "add", "arguments": {"a": 1, "b": 2}}]}])
    turn = OpenAIChatModel(mock.client, "mock-model").complete([{"role": "user", "content": "1+2"}])
    assert turn.wants_tools
    assert [(call.id, call.name, call.arguments) for call in turn.tool_calls] == [
        ("call_0", "add", '{"a": 1, "b": 2}')
    ]


def test_assistant_message_has_no_null_fields() -> None:
    assert assistant_message(Turn(content="你好")) == {"role": "assistant", "content": "你好"}
    message = assistant_message(Turn(tool_calls=[ToolCall(id="c1", name="add", arguments="{}")]))
    assert message == {
        "role": "assistant",
        "content": "",
        "tool_calls": [{"id": "c1", "type": "function", "function": {"name": "add", "arguments": "{}"}}],
    }


def test_run_example_reports_config_problems_in_one_line(capsys) -> None:
    def broken() -> None:
        raise RuntimeError("没有找到 LLM_API_KEY")

    with pytest.raises(SystemExit) as exit_info:
        config.run_example(broken)
    assert exit_info.value.code == 1
    err = capsys.readouterr().err
    assert "[配置问题] 没有找到 LLM_API_KEY" in err
    assert "Traceback" not in err


def test_run_example_reports_api_errors_without_a_traceback(capsys) -> None:
    import httpx2
    import openai

    def rejected() -> None:
        transport = httpx2.MockTransport(
            lambda request: httpx2.Response(
                401, json={"error": {"message": "Invalid API key", "type": "authentication_error"}}
            )
        )
        client = openai.OpenAI(
            api_key="bad", base_url="https://example.test/v1", http_client=httpx2.Client(transport=transport)
        )
        client.chat.completions.create(model="m", messages=[{"role": "user", "content": "hi"}])

    with pytest.raises(SystemExit) as exit_info:
        config.run_example(rejected)
    assert exit_info.value.code == 1
    err = capsys.readouterr().err
    assert "[调用模型失败] AuthenticationError" in err and "Invalid API key" in err
    assert "Traceback" not in err
