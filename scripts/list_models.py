"""列出你的 API Key 可用的模型，确认 .env 里的 LLM_MODEL 没写错。

运行：
    uv run python scripts/list_models.py
"""

from __future__ import annotations

from agentkit.config import get_client, get_settings, run_example


def list_model_ids() -> list[str] | None:
    """返回可用模型的 ID 列表；厂商不支持"列出模型"接口时返回 None。"""
    settings = get_settings()
    client = get_client(settings, max_retries=0, timeout=20.0)
    print(f"LLM_BASE_URL = {settings.base_url}")
    print(f"LLM_MODEL    = {settings.model}")
    print()
    try:
        page = client.models.list()
    except Exception as exc:  # noqa: BLE001  不同厂商的报错类型不一样，这里只需要告诉用户结果
        print(f"这家厂商不支持列出模型（{type(exc).__name__}）。请到控制台或官网的模型列表里确认模型名。")
        return None
    return sorted(model.id for model in page.data)


def main() -> None:
    ids = list_model_ids()
    if ids is None:
        return
    current = get_settings().model
    print(f"可用模型（共 {len(ids)} 个）：")
    for model_id in ids:
        marker = "  <-- 你当前使用的模型" if model_id == current else ""
        print(f"  {model_id}{marker}")
    if current not in ids:
        print(f"\n注意：列表里没有 {current}，请把 .env 里的 LLM_MODEL 改成上面列出的某一个。")


if __name__ == "__main__":
    run_example(main)
