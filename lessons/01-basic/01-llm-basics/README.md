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

### 4.1 最小调用：`demo_01_hello.py`

```python
client = OpenAI(api_key=..., base_url=...)
response = client.chat.completions.create(model="...", messages=[...])
print(response.choices[0].message.content)
```

读懂三个地方就够了：

- `base_url` 加 `api_key` 决定连哪一家厂商。智谱、DeepSeek、通义千问、OpenAI 都兼容这一套接口，换厂商不用改代码。
- `choices[0].message.content` 是回复正文，`choices[0].finish_reason` 是为什么停下来。
- `response.usage` 是这次用了多少 token。

### 4.2 多轮对话：`demo_02_history.py`

核心循环只有三步：用户的话进历史，把完整历史发给模型，模型的回复也进历史。

```python
messages.append({"role": "user", "content": user_text})
response = client.chat.completions.create(model=model, messages=messages)
messages.append({"role": "assistant", "content": reply})
```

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

两点细节：

- 每块里是增量（`delta`），不是累计的全文，要自己拼起来。
- `flush=True` 让文字立刻出现在终端上，不然会被缓冲到结束才一次性刷出来。

**前端视角**：这背后就是 SSE（Server-Sent Events）。你在前端用 `EventSource` 或 `fetch` 读 `ReadableStream` 接过的一模一样，只不过后面 medium 阶段，轮到你在后端生产它。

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

见 [exercise.md](exercise.md)：写一个带记忆、会自动裁剪历史的 `ChatSession`。

## 8. 完成标准

- [ ] 三个 demo 都用真实模型跑通，并且做过 4.2 的"失忆实验"
- [ ] `uv run pytest lessons/01-basic/01-llm-basics -q` 全部通过
- [ ] 能不看资料说出：为什么多轮对话要自己维护 `messages`

下一课 [B02 · Prompt 工程与结构化输出](../02-prompt-and-structured-output/README.md)：让模型的输出变成程序能直接用的数据。
