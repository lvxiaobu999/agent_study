# B01 · 第一次调用大模型：消息、Token 与流式输出

> 难度 ★☆☆ ｜ 预计 4 小时 ｜ 第 1 周
> 学完你能做到：用 Python 调用任何一家的大模型 API，写出一个带记忆、能流式输出的命令行聊天助手。

## 0. 开始之前

环境只需要准备好一次，步骤见 [docs/setup.md](../../../docs/setup.md)。准备好的标志是这一行能跑通：

```bash
uv run python lessons/01-basic/01-llm-basics/demo_01_hello.py
```

本课你只需要读 `src/agentkit/config.py`（不到 100 行），它负责读 `.env`、创建客户端，以及出错时打印一行看得懂的提示。

## 1. 先建立正确的心智模型

在写应用的人眼里，大模型只需要是一个函数：

```text
回复文本 = 模型(消息列表)
```

关于这个函数，有三条事实。后面所有的代码，都是这三条事实的结果。

1. **它只会生成文本。** 计算、查数据库、执行命令，它一样也做不了，它只能"说出"自己想做什么。第 3 课的 Tool Calling 就是从这里来的。
2. **它没有记忆。** 每次调用，都要把到目前为止的完整对话发过去。"记忆"是你自己的程序维护的。这和 HTTP 无状态、状态放在 cookie 或服务端是一回事。
3. **它的输出带有随机性。** 同样的输入可能得到不同的输出。所以输出需要校验（第 2 课），行为需要评估（后面的评估课）。

一个贴切的类比：一个按字收费、偶尔一本正经地胡说的远程接口。

## 2. 消息：模型世界的"组件"

`messages` 是一个数组，每条消息有 `role` 和 `content`：

| role    | 谁产生的   | 作用                                                 |
| ------- | ---------- | ---------------------------------------------------- |
| system  | 你（开发者） | 设定身份、规则、输出格式，相当于整个对话的配置         |
| user    | 用户       | 用户说的话                                           |
| assistant | 模型     | 模型之前说过的话                                     |
| tool    | 你的程序   | 工具的执行结果（第 3 课才会用到）                     |

三条经验：

- `system` 消息像组件的 props，放在第 0 条，整个对话期间不变。
- `assistant` 消息要你亲手 `append`。模型不会替你记它说过什么。
- 多轮对话就是维护一个越来越长的 `messages` 数组，和你维护 React 的 state 没有区别。

## 3. Token：模型的计量单位

- **Token 是什么**：模型处理文本的最小单位，可能是半个词、一个词或一个字。粗略地说，1 个汉字约 1 到 2 个 token，英文约 4 个字符 1 个 token。各家模型不一样，以接口返回的 `usage` 为准。
- **为什么要在意**：计费按 token 算；而且"你发出去的内容 + 模型回复的内容"有一个总长度上限，叫上下文窗口，超了会报错或被截断。第 5 课专门处理这件事。
- **两个常用参数**：
  - `temperature`：随机性，常取 0 到 1。越低越稳定，写代码、做抽取用低一点；头脑风暴用高一点。
  - `max_tokens`：回复的长度上限。回复被截断时，`finish_reason` 是 `length` 而不是 `stop`。

## 4. 动手：三次调用

每个 demo 文件的开头都有一段【关键知识点】：这个 demo 用到的对象有哪些属性、各自是做什么的。先读它，再读代码。代码里的 `[1]` `[2]` 注释，对应的就是那段里的编号。

### 4.1 最小调用：`demo_01_hello.py`

```python
client = OpenAI(api_key=..., base_url=...)
response = client.chat.completions.create(model="...", messages=[...])
print(response.choices[0].message.content)
```

`base_url` 加 `api_key` 决定连哪一家厂商。智谱、DeepSeek、通义千问、OpenAI 都兼容这一套接口，换厂商不用改代码。

下面两张表，入门阶段随时回来查。

**`create()` 的常用请求参数**

| 参数 | 必填 | 作用 | 入门阶段怎么填 |
| --- | --- | --- | --- |
| `model` | 是 | 模型名，以厂商官网为准 | 例如 `glm-4.7-flash` |
| `messages` | 是 | 到目前为止的完整对话 | 见第 2 节 |
| `temperature` | 否 | 随机性，越小越稳定 | 0 到 1 |
| `max_tokens` | 否 | 回复的长度上限（按 token 计） | 不填，或给一个上限 |
| `stream` | 否 | 流式返回 | `True`，见 4.3 |
| `tools`、`tool_choice` | 否 | 工具说明书、调用策略 | 第 3 课 |
| `response_format` | 否 | 要求输出 JSON 等格式 | 第 2 课 |

其余参数（`top_p`、`n`、`seed`、`logprobs` 等）入门用不到。

**`response` 的属性**

`response` 是一个 `ChatCompletion` 对象。按使用频率排列：

| 属性 | 类型 | 是什么 | 什么时候用 |
| --- | --- | --- | --- |
| `choices[0].message.content` | `str \| None` | 回复正文 | 几乎总是 |
| `choices[0].finish_reason` | `str` | 模型为什么停下来 | 判断回答是否完整、是否要调用工具 |
| `usage.prompt_tokens`、`usage.completion_tokens`、`usage.total_tokens` | `int` | 输入、输出、合计的 token 数 | 算钱，防止超出上下文窗口 |
| `choices[0].message.tool_calls` | `list \| None` | 模型想调用的工具 | 第 3 课 |
| `choices[0].message.reasoning_content` | `str \| None` | 推理模型的"思考过程"。个别厂商才有，DeepSeek 有 | 不用。正文只读 `content` |
| `model` | `str` | 实际回答的模型名 | 记日志 |
| `id` | `str` | 这次请求的编号 | 找厂商排查问题时 |
| `created` | `int` | 响应生成时间，Unix 时间戳（秒） | 记日志 |
| `choices[0].message.role` | `str` | 固定是 `assistant` | 很少 |
| `usage.completion_tokens_details.reasoning_tokens` | `int \| None` | 思考花掉的 token，已经计入 `completion_tokens`（思考也按输出计费） | 需要精细统计时 |
| `usage.*_tokens_details` | 对象 | 更细的拆分，如 `reasoning_tokens`、`cached_tokens` | 需要精细统计时 |
| `choices[0].index` | `int` | 第几个候选，平时是 0 | 很少 |
| `object`、`system_fingerprint`、`service_tier`、`metadata`、`moderation`、`logprobs` 等 | | 进阶字段，入门阶段恒为 `null` 或固定值 | 不用 |

`finish_reason` 的取值，以及各自该怎么处理：

| 值 | 含义 | 你该做什么 |
| --- | --- | --- |
| `stop` | 正常说完了 | 直接用 |
| `length` | 撞到 `max_tokens` 上限，回答被截断了 | 调高上限或缩短输入。不能把这段回答当成完整的 |
| `tool_calls` | 模型想调用工具 | 执行工具，把结果回传（第 3 课） |
| `content_filter` | 被内容审核拦截 | 给用户一句兜底提示 |
| 其他 | 各家厂商自己的值。例如智谱有 `sensitive`（触发敏感词过滤）、`network_error`；DeepSeek 有 `insufficient_system_resource`、`aborted` | 一律按"没有正常结束"处理 |

所以判断"回答是否完整"要写 `finish_reason == "stop"`，不要写 `finish_reason != "length"`。

**遇到不认识的对象，怎么自己查出它有哪些属性**。这个方法比记住上面两张表更重要：

1. 在 IDE 里输入 `response.`，看自动补全。SDK 带了完整的类型标注。
2. 把它整个打印出来：`print(response.model_dump_json(indent=2))`。`demo_01_hello.py` 的末尾就是这么做的，运行后能看到全部字段。值为 `null` 的先忽略。不同厂商可能多返回几个自己的字段（例如 `request_id`），SDK 会原样保留。
3. 按住 Ctrl 点击类型名（如 `ChatCompletion`），直接读 SDK 里的类型定义。
4. 查文档：OpenAI 的 API Reference，或者你所用的厂商的接口文档。

### 4.2 多轮对话：`demo_02_history.py`

核心循环只有三步：用户的话进历史，把完整历史发给模型，模型的回复也进历史。

```python
messages.append({"role": "user", "content": user_text})
response = client.chat.completions.create(model=model, messages=messages)
messages.append({"role": "assistant", "content": reply})
```

关键知识点：

- `messages` 列表就是全部的"记忆"。每一轮它都会更长：`[system]`、`[system, user, assistant]`、`[system, user, assistant, user, assistant]`……
- 模型的回复必须由你亲手 `append`。`create()` 不保存任何东西，返回的 `response` 只是一次性的结果对象。
- `message.content` 的类型是 `str | None`，所以取值时写 `content or ""`。
- 历史越长，`usage.prompt_tokens` 越大。demo 每轮都会打印这个数字，用真实模型聊上五六轮，看它怎么涨。这就是作业里"裁剪历史"的动机。

**做一个实验**：把第 3 步那一行注释掉再运行。先告诉模型一个数字，再问它"我刚才说的数字是多少"。它会答不上来。这个实验能让你彻底记住"模型没有记忆"。

### 4.3 流式输出：`demo_03_stream.py`

非流式请求要等模型把整段话生成完才返回，用户要对着空白屏幕等好几秒。流式请求加上 `stream=True`，模型每生成一小段就推过来一块（chunk）：

```python
stream = client.chat.completions.create(model=model, messages=messages, stream=True)
for chunk in stream:
    if not chunk.choices:        # 末尾可能有只带用量信息的空块
        continue
    piece = chunk.choices[0].delta.content
    if piece:
        print(piece, end="", flush=True)
```

关键知识点：

- `stream=True` 会改变 `create()` 的返回值：不再是一个 `ChatCompletion`，而是一个要用 `for` 循环去取的流。
- 每一块是一个 `ChatCompletionChunk`，读的是 `choices[0].delta`（这一块新增的部分），不是 `message`。
- 每块里是增量，不是累计的全文，要自己拼起来。

| chunk 的属性 | 说明 |
| --- | --- |
| `choices[0].delta.content` | 这一块新增的文字。可能是 `None` 或空串，所以要先判断 |
| `choices[0].delta.role` | 通常只有第一块有值（`assistant`），之后都是 `None` |
| `choices[0].delta.reasoning_content` | 推理模型的"思考过程"，个别厂商才有（DeepSeek 有）。同样是增量，忽略它，不要拼进回复 |
| `choices[0].finish_reason` | 通常只有最后一块有值（`stop`），中间都是 `None` |
| `choices` | 可能是空列表（末尾只带用量信息的块），不判空会报 `IndexError` |
| `usage` | 流式请求不一定带，或者只在最后一块里才有，各家不一样。用之前判空 |
| `id`、`created`、`model`、`object` | 和 `response` 同名的属性含义相同。`object` 固定是 `chat.completion.chunk` |

想亲眼看这些属性，加 `--raw` 运行，它会打印每一块的原始数据：

```bash
uv run python lessons/01-basic/01-llm-basics/demo_03_stream.py --raw "打个招呼"
```

- `flush=True` 让文字立刻出现在终端上，不然会被缓冲到结束才一次性刷出来。
- 用带思考过程的模型（例如 DeepSeek 的 `deepseek-flash`，问到需要解释的问题时会先思考）时，`助手>` 后面会先停顿一会儿：这段时间到达的是 `delta.reasoning_content` 块，上面这段代码把它们跳过了，所以屏幕上暂时没有字。思考结束，正文才开始逐字出现。

**前端视角**：这背后就是 SSE（Server-Sent Events）。你在前端用 `EventSource` 或 `fetch` 读 `ReadableStream` 接过的一模一样，只不过后面的中等阶段（M02），轮到你在后端生产它。

## 5. 关于厂商

- 基地址（`LLM_BASE_URL`）写到版本号那一级，比如 `https://open.bigmodel.cn/api/paas/v4`，不要再带 `/chat/completions`，SDK 会自己拼上。
- 模型名（`LLM_MODEL`）经常变，以厂商官网或控制台为准。拿不准时运行 `uv run python scripts/list_models.py`。
- SDK 里还有一个更新的 `client.responses` 接口。本课程统一用 `chat.completions`，因为各家兼容接口都支持它。

## 6. 常见报错速查

| 现象                                   | 原因                               | 怎么办                                                   |
| -------------------------------------- | ---------------------------------- | -------------------------------------------------------- |
| `AuthenticationError`（401）           | Key 不对，或 `.env` 里还是占位文字  | 检查 `.env` 里的 `LLM_API_KEY`                            |
| `NotFoundError`，提示 model 不存在     | 模型名写错或已下线                 | 用 `scripts/list_models.py` 查，或看控制台                |
| `NotFoundError`，提示 path 不存在      | `LLM_BASE_URL` 写错                | 对照 `.env.example`，不要多带 `/chat/completions`         |
| `RateLimitError`（429）                | 请求太快，或余额不足               | 稍等重试；看控制台余额                                   |
| 提示 context length exceeded           | 历史太长，超过上下文窗口           | 第 5 课解决；现在先开新会话                              |
| `APIConnectionError`                   | 网络或代理问题                     | 检查网络；确认 `base_url` 是 `https` 开头                 |
| `UnicodeEncodeError`                   | Windows 终端编码不是 UTF-8         | 运行前加 `PYTHONUTF8=1`，详见 setup.md 的"乱码"一节       |

## 7. 作业

见 [exercise.md](exercise.md)：写一个带记忆、会自动裁剪历史的 `ChatSession`。作业的自测直接连真实模型，运行前确认 `.env` 已经配好。

## 8. 完成标准

- [ ] 三个 demo 都用真实模型跑通，并且做过 4.2 的"失忆实验"
- [ ] `uv run pytest lessons/01-basic/01-llm-basics -q` 全部通过
- [ ] 能不看资料说出：为什么多轮对话要自己维护 `messages`
- [ ] 能不看资料说出 `response` 上三个必用的属性：`choices[0].message.content`、`choices[0].finish_reason`、`usage`，以及 `finish_reason == "length"` 意味着什么
- [ ] 用过至少一种方法（自动补全、`model_dump_json()`、Ctrl 点击类型名），自己查出一个陌生对象的属性

下一课 [B02 · Prompt 工程与结构化输出](../02-prompt-and-structured-output/README.md)：让模型的输出变成程序能直接用的数据。
