"""列出你的 API Key 可用的模型，确认 .env 里的 LLM_MODEL 没写错。

【关键知识点】
[1] client.models.list() 调用的是 GET {base_url}/models，返回一个"分页对象"（Page[Model]）
      page.data             模型列表，每一项是一个 Model 对象
      model.id              模型名。要写进 LLM_MODEL 的就是它
      model.created         创建时间，Unix 时间戳（秒）
      model.owned_by        归属方，例如组织名
      model.object          固定是 "model"
    它和第 1 课的 chat.completions.create() 一样：发一个 HTTP 请求，返回一个带类型的对象。
    不同的是，不是所有厂商都支持"列出模型"这个接口，所以调用要包在 try 里。

[2] 列表可能很长（几十上百个），而且不一定每个都能用于对话。
    认不准时，对照厂商官网的模型列表或控制台。

运行：
    uv run python scripts/list_models.py
"""

from __future__ import annotations

from agentkit.config import get_client, get_settings, run_example


def list_model_ids() -> list[str] | None:
    """列出你的 Key 可用的模型，返回按名字排序的模型 ID 列表。

    用法（在仓库根目录）：
        uv run python scripts/list_models.py

    返回：
        模型 ID 的列表。厂商不支持"列出模型"接口时返回 None，并打印一句说明。
        拿不准模型名时用它查：.env 里的 LLM_MODEL 应该是列表里的某一个。
    """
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
    """入口：打印可用模型并标出你当前配置的那一个；它不在列表里时给出提醒。"""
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
