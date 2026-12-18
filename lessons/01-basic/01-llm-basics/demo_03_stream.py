"""demo 03：流式输出——让回答一个字一个字地出现。

【关键知识点】先读这一段，再往下看代码
======================================

[1] stream=True 会改变 create() 的返回值类型

    不传 stream   返回 ChatCompletion，里面有完整的回复（demo 01）
    stream=True   返回一个"流"（Stream[ChatCompletionChunk]），要用 for 循环一块
                  一块地取。不写 for 循环，就什么都收不到

[2] 每一块 chunk 的属性（类型：ChatCompletionChunk）

    chunk.choices[0].delta.content      这一块"新增"的文字。重点：它是增量，不是
                                        累计的全文，要自己拼起来。类型是 str | None，
                                        很多块里是 None
    chunk.choices[0].finish_reason      通常只有最后一块有值（"stop"），中间的块都是 None
    chunk.choices[0].delta.role         通常只有第一块有值（"assistant"），之后都是 None
    chunk.choices                       列表。末尾可能有一个空块（choices == []），要跳过
    chunk.choices[0].delta.reasoning_content
                                        不是所有厂商都有（DeepSeek 有）：推理模型的"思考过程"。
                                        和 content 一样是增量，入门阶段忽略，不要拼进回复
    chunk.usage                         token 用量。流式请求不一定带，或者只在最后
                                        一块里才有，各家厂商不一样，用之前判空
    chunk.id / created / model / object 同 demo 01。object 固定是 "chat.completion.chunk"

    和非流式对比：非流式读的是 choices[0].message（一条完整消息），
    流式读的是 choices[0].delta（这一块新增的部分）。只有这一个词的差别。

[3] 真实的一串数据块长这样（假设回答分三块到达）

    第 1 块  delta = {"role": "assistant", "content": ""}
    第 2 块  delta = {"content": "Token"}
    第 3 块  delta = {"content": "是模型处理文本的"}
    第 4 块  delta = {"content": "最小单位"}
    第 5 块  delta 里没有内容，finish_reason = "stop"
    把所有 delta.content 拼起来，就是完整回复。
    带思考过程的模型会在这之前先推送很多块 delta.reasoning_content，
    循环里的 if piece 会把它们跳过（见 [2]）。

[4] 循环里的两行防御性代码，各自对应一个真实的坑

    if not chunk.choices: continue    空块：choices 是 []，不判断会 IndexError
    if piece:                         content 是 None 或 "" 时不应该拼进结果

[5] emit(piece) 和 flush=True：为什么文字能"立刻"出现

    print(..., end="", flush=True) 强制把缓冲区刷到终端。不写 flush，文字会攒到
    程序结束才一次性出现，流式就白做了。
    本示例用 emit 回调把"怎么显示"交给调用方：命令行里是 print，
    Web 后端里就是往 SSE 连接里写（中等阶段 M02）。

运行：
    uv run python lessons/01-basic/01-llm-basics/demo_03_stream.py "用 150 字介绍 Vue 的响应式原理"
    加 --raw 运行，可以看到每一块原始数据长什么样
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from typing import Any

from openai import OpenAI
from openai.types.chat import ChatCompletionChunk

from agentkit.config import get_client, get_settings, run_example
from agentkit.models import Message

DEFAULT_QUESTION = "用 150 字介绍 Vue 的响应式原理"
RAW_FLAG = "--raw"


def stream_reply(
    client: OpenAI,
    model: str,
    messages: list[Message],
    emit: Callable[[str], Any],
    on_chunk: Callable[[ChatCompletionChunk], Any] | None = None,
) -> str:
    """流式请求一次：每收到一小段文字就调用一次 emit(piece)，最后返回拼好的完整回复。

    参数：
        client   OpenAI 客户端
        model    模型名
        messages 到目前为止的完整对话
        emit     收到一小段文字时怎么显示，例如 print(piece, end="", flush=True)。
                 观察模式下传一个什么都不做的函数
        on_chunk 可选的观察口：每收到一块原始数据就调用一次，用来看 chunk 的结构

    返回：
        把所有 delta.content 拼起来的完整回复。思考过程（delta.reasoning_content）不在里面。
    """
    # [1] 加了 stream=True，create() 返回的不再是一个 ChatCompletion，而是一个要用 for 循环取的"流"
    stream = client.chat.completions.create(model=model, messages=messages, stream=True)
    pieces: list[str] = []
    for chunk in stream:
        if on_chunk is not None:
            on_chunk(chunk)
        # [4] 流的末尾可能有只携带用量信息的空块，choices 是空的，要跳过
        if not chunk.choices:
            continue
        # [2] delta.content 是这一块"新增"的文字，不是累计的全文
        piece = chunk.choices[0].delta.content
        if piece:
            pieces.append(piece)
            # [5] emit 把"怎么显示"交给调用方：命令行里就是 print(..., end="", flush=True)
            emit(piece)
    return "".join(pieces)


def count_chunks(chunks: list[ChatCompletionChunk], field: str) -> int:
    """数一数 chunks 里有多少块在指定字段上带了内容。

    参数：
        chunks  收到的原始数据块列表
        field   要看的字段名："content"（正文）或 "reasoning_content"（思考过程）

    只统计 choices 非空、并且 delta 上这个字段非空的块，所以第 1 块（只有 role）
    和最后一块（只有 finish_reason）不会被算进去。
    """
    return sum(1 for chunk in chunks if chunk.choices and getattr(chunk.choices[0].delta, field, None))


def main() -> None:
    """入口：解析命令行参数，决定是逐字输出，还是用 --raw 只看原始数据块。"""
    # sys.argv 是命令行参数列表：argv[0] 是脚本路径，argv[1:] 才是用户传进来的内容
    # 命令行里带 --raw 就进入观察模式（只打印原始数据块，不逐字输出）
    show_raw = RAW_FLAG in sys.argv[1:]
    # 把 --raw 以外的参数用空格拼成问题，所以不加引号、按词分开传也能拼回一句话
    # 没传任何问题（或只传了 --raw）时 join 的结果是空串，靠 or 兜底成默认问题
    question = " ".join(arg for arg in sys.argv[1:] if arg != RAW_FLAG) or DEFAULT_QUESTION
    settings = get_settings()
    messages: list[Message] = [{"role": "user", "content": question}]
    client = get_client(settings)

    print(f"你> {question}")
    if show_raw:
        # 观察模式：不逐字打印，只看每一块原始数据长什么样
        chunks: list[ChatCompletionChunk] = []
        full_reply = stream_reply(client, settings.model, messages, lambda piece: None, on_chunk=chunks.append)
        for number, chunk in enumerate(chunks[:5], start=1):
            print(f"\n第 {number} 块：{chunk.model_dump_json(indent=2)}")
        if len(chunks) > 6:
            print(f"\n……中间还有 {len(chunks) - 6} 块，结构类似，省略不打印……")
        if len(chunks) > 5:
            print(f"\n最后一块（第 {len(chunks)} 块）：{chunks[-1].model_dump_json(indent=2)}")
        # 带思考过程的模型会先推送很多块思考内容，之后才是正文。分开数一数，两种块就分清了
        content_chunks = count_chunks(chunks, "content")
        reasoning_chunks = count_chunks(chunks, "reasoning_content")
        print(
            f"\n本次共收到 {len(chunks)} 块：{content_chunks} 块带正文（delta.content），"
            f"{reasoning_chunks} 块带思考过程（delta.reasoning_content）。"
            f"\n把每块的 delta.content 拼起来，就是完整回复：\n{full_reply}"
        )
        return

    print("助手> ", end="", flush=True)
    full_reply = stream_reply(
        client, settings.model, messages, lambda piece: print(piece, end="", flush=True)
    )
    print(f"\n\n[完整回复共 {len(full_reply)} 字符]")


if __name__ == "__main__":
    run_example(main)
