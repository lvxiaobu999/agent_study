"""scripts/ 目录下的辅助脚本。"""

from __future__ import annotations

from agentkit.config import Settings

from conftest import ROOT, load_module


def settings_for(mock) -> Settings:
    return Settings(api_key="mock-key", base_url=str(mock.client.base_url).rstrip("/"), model=mock.model)


def test_list_models_shows_ids_and_marks_the_current_one(mock_llm, monkeypatch, capsys) -> None:
    script = load_module(ROOT / "scripts" / "list_models.py")
    mock = mock_llm(["unused"], models=["mock-pro", "mock-model", "mock-flash"])
    monkeypatch.setattr(script, "get_client", lambda *args, **kwargs: mock.client)
    monkeypatch.setattr(script, "get_settings", lambda: settings_for(mock))
    script.main()
    out = capsys.readouterr().out
    assert "共 3 个" in out
    assert "mock-model  <-- 你当前使用的模型" in out
    assert "注意" not in out


def test_list_models_warns_when_the_configured_model_is_not_listed(mock_llm, monkeypatch, capsys) -> None:
    script = load_module(ROOT / "scripts" / "list_models.py")
    mock = mock_llm(["unused"], model="typo-model", models=["mock-model"])
    monkeypatch.setattr(script, "get_client", lambda *args, **kwargs: mock.client)
    monkeypatch.setattr(script, "get_settings", lambda: settings_for(mock))
    script.main()
    out = capsys.readouterr().out
    assert "注意：列表里没有 typo-model" in out


def test_list_models_explains_when_the_provider_cannot_list_models(mock_llm, monkeypatch, capsys) -> None:
    script = load_module(ROOT / "scripts" / "list_models.py")
    mock = mock_llm(["unused"], supports_models=False)
    monkeypatch.setattr(script, "get_client", lambda *args, **kwargs: mock.client)
    monkeypatch.setattr(script, "get_settings", lambda: settings_for(mock))
    assert script.list_model_ids() is None
    out = capsys.readouterr().out
    assert "不支持列出模型" in out and "NotFoundError" in out
