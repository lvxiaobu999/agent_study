"""demo 01：最小的一次大模型调用。

【关键知识点】先读这一段，再往下看代码
======================================

整个示例的核心只有这一行：

    response = client.chat.completions.create(model=model, messages=messages)

[1] 这一行是谁在做什么

    client          你创建的客户端，base_url + api_key 决定连哪一家厂商
    .chat           SDK 里"聊天"这组能力的入口
    .completions    "给一段对话，让模型接着往下写"。调用大模型，调的就是它
    .create(...)    真正发请求：POST {base_url}/chat/completions。
                    这一行会阻塞，等模型把整段回答生成完，才返回 response

[2] create() 的常用请求参数（入门阶段记住前两个就够）

    model           必填。模型名，例如 glm-4.7-flash，以厂商官网为准
    messages        必填。到目前为止的完整对话，一个列表。模型没有记忆，每次
                    都要发全。每条消息形如 {"role": "user", "content": "..."}
    temperature     选填。随机性，常取 0 到 1，越小越稳定
    max_tokens      选填。回复的长度上限（按 token 计），到了会被截断
    stream          选填。True 表示流式返回，返回值的类型也会跟着变（demo 03）
    tools           选填。工具说明书列表，让模型可以请求调用工具（第 3 课）
    tool_choice     选填。配合 tools 用，"auto" 表示让模型自己决定用不用工具
    response_format 选填。要求模型输出 JSON 等格式（第 2 课）
    其余参数（top_p、n、seed、logprobs 等）入门用不到，见到不用慌

[3] 返回值 response 的属性（本课重点）

    response 是一个 ChatCompletion 对象，用 . 就能读它的属性。
    它的字段很多，按使用频率分成三档：

    -- 每次都会用 ------------------------------------------------------

    response.choices[0].message.content   回复正文，字符串。
                                          类型是 str | None，模型想调用工具时是 None
    response.choices[0].finish_reason     模型为什么停下来，必须检查：
                                          "stop"            正常说完了
                                          "length"          撞到 max_tokens，回答被截断
                                          "tool_calls"      模型想调用工具，等你执行（第 3 课）
                                          "content_filter"  被内容审核拦截
                                          "function_call"   旧版工具调用，可以忽略
                                          各家厂商还可能有自己的值，以厂商文档为准。
                                          所以判断"正常说完"要写 == "stop"
    response.usage.prompt_tokens          输入消耗的 token，messages 越长它越大
    response.usage.completion_tokens      输出消耗的 token
    response.usage.total_tokens           两者之和。计费看这里

    -- 偶尔会用 --------------------------------------------------------

    response.model                        实际回答的模型名
    response.choices[0].message.role      固定是 "assistant"
    response.choices[0].message.tool_calls 模型想调用的工具列表，没有就是 None（第 3 课）
    response.choices[0].message.reasoning_content
                                          不是所有厂商都有（DeepSeek 有）：推理模型的"思考过程"。
                                          正文永远读 content，这个字段入门阶段不用管
    response.usage.completion_tokens_details  更细的拆分，例如 reasoning_tokens（思考花掉的 token，
                                          已经计入 completion_tokens，也就是说思考也按输出计费）
    response.usage.prompt_tokens_details      更细的拆分，例如 cached_tokens
    response.choices[0].index             第几个候选，配合请求参数 n 用，平时是 0

    -- 知道有它就行 ----------------------------------------------------

    response.id            这次请求的编号，找厂商排查问题时报给它
    response.created       响应生成的时间，Unix 时间戳（秒）
    response.object        固定是 "chat.completion"，用来标记对象类型
    response.choices[0].message.refusal   模型拒答时的说明，平时是 None
    response.system_fingerprint / service_tier / metadata / moderation   进阶功能
    另外 logprobs、annotations、audio、function_call 这几个字段入门阶段恒为 null，
    在下面的打印结果里见到，直接忽略

    三个使用上的提醒：
    - 标成 Optional 的属性可能是 None。比如模型要调用工具时 content 就是 None，
      所以取正文时习惯写 content or ""。
    - 非流式请求一般都会返回 usage；流式请求则不一定带（demo 03）。
    - 不同厂商可能多返回几个自己的字段（例如 request_id），SDK 会原样保留。

[4] 以后遇到不认识的对象，怎么自己查出它有哪些属性

    a. 在 IDE 里输入 response. 等自动补全。SDK 带了完整的类型标注
    b. 把它整个打印出来：print(response.model_dump_json(indent=2))。
       本文件末尾就是这么做的，运行时能看到全部字段
    c. 按住 Ctrl 点击类型名（如 ChatCompletion），直接读 SDK 里的类型定义
    d. 查文档：OpenAI 的 API Reference，或你所用的厂商的接口文档

运行：
    uv run python lessons/01-basic/01-llm-basics/demo_01_hello.py
"""

from __future__ import annotations

from openai import OpenAI

from agentkit.config import get_client, get_settings, run_example
from agentkit.models import Message


def hello(client: OpenAI, model: str) -> None:
    """做一次最小的模型调用，并把结果打印出来。

    参数：
        client  OpenAI 客户端，见 agentkit.config.get_client
        model   模型名

    没有返回值：这个示例的重点是把 response 整个打印出来给你看（见文件顶部的 [3] [4]）。
    """
    # [2] 准备消息。模型没有记忆，每次都要把完整对话发给它。
    messages: list[Message] = [
        {"role": "system", "content": "你是一个简洁的技术助手，回答不超过 50 字。"},
        {"role": "user", "content": "用一句话解释什么是 Token？"},
    ]

    # [1] 发请求。这一行会阻塞，直到模型把整段回答生成完。
    response = client.chat.completions.create(model=model, messages=messages)

    # [3] 取结果。choices 是一个列表，平时只会有一个选项。
    choice = response.choices[0]
    usage = response.usage

    print("模型回复：")
    print(choice.message.content)
    print()
    print(f"结束原因 finish_reason = {choice.finish_reason}")
    print(f"Token 用量：输入 {usage.prompt_tokens} + 输出 {usage.completion_tokens} = {usage.total_tokens}")

    # [4] 以后遇到不认识的对象，就这样把它整个打印出来看。
    print("\n完整的 response 长这样（值为 null 的字段，入门阶段都可以忽略）：")
    print(response.model_dump_json(indent=2))


def main() -> None:
    """入口：读配置、创建客户端，然后做一次最小调用。"""
    # 第 0 步：读配置、建客户端。base_url + api_key 决定"连哪一家厂商"。
    settings = get_settings()
    print(f"连接 {settings.base_url}，模型 {settings.model}\n")
    hello(get_client(settings), settings.model)


if __name__ == "__main__":
    run_example(main)
