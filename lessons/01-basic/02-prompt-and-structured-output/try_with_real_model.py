"""用真实模型跑一遍你写的信息抽取器（做完作业再运行）。

运行：
    uv run python lessons/01-basic/02-prompt-and-structured-output/try_with_real_model.py
"""

from __future__ import annotations

from agentkit.config import run_example
from agentkit.models import OpenAIChatModel

from exercise_b02 import extract

DEFAULT_TEXT = "物流很快，第二天就到了，但包装有点简陋，盒子压瘪了一点，东西倒是没坏。"


def main() -> None:
    text = input(f"粘贴一段用户反馈（直接回车用默认文本）> ").strip() or DEFAULT_TEXT
    result = extract(OpenAIChatModel.from_env(), text)
    print("\n抽取结果：")
    print(result.model_dump_json(indent=2, ensure_ascii=False))


if __name__ == "__main__":
    run_example(main)
