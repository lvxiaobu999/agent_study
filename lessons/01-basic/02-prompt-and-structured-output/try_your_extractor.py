"""用真实模型跑一遍你写的信息抽取器：粘贴任何一段文字，看它抽得准不准（做完作业再运行）。

运行：
    uv run python lessons/01-basic/02-prompt-and-structured-output/try_your_extractor.py
"""

from __future__ import annotations

from agentkit.config import get_client, get_settings, run_example

from exercise_b02 import extract

DEFAULT_TEXT = "物流很快，第二天就到了，但包装有点简陋，盒子压瘪了一点，东西倒是没坏。"


def main() -> None:
    """入口：读一段用户反馈，用你写的 extract 抽取信息并打印结果。"""
    settings = get_settings()
    print(f"连接 {settings.base_url}，模型 {settings.model}")
    text = input("粘贴一段用户反馈（直接回车用默认文本）> ").strip() or DEFAULT_TEXT
    print()
    result = extract(get_client(settings), settings.model, text)
    print("\n抽取结果：")
    print(result.model_dump_json(indent=2, ensure_ascii=False))


if __name__ == "__main__":
    run_example(main)
