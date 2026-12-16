# B03 · Tool Calling：让模型学会"动手"

> 难度 ★★☆ ｜ 预计 6 小时 ｜ 第 1 周
> 学完你能做到：让模型调用你写的 Python 函数，并亲手实现一个容错的工具注册表。这是 Agent 最核心的零件。

每个 demo 文件的开头都有一段【关键知识点】：这个 demo 用到的对象有哪些属性、各自是做什么的。先读它，再读代码。代码里的 `[1]` `[2]` 注释，对应的就是那段里的编号。

## 1. 为什么需要工具

第 1 课说过：模型只会生成文本。它算不准大数乘法，不知道今天天气，更没法帮你读文件、调接口。

但 Agent 必须能"动手"。解决办法叫 Function Calling（也叫 Tool Calling）：**你把函数的说明书给模型，模型在需要时说"请帮我调用这个函数，参数是这些"，你的程序去执行，再把结果告诉它。**

类比：模型像一位很会分析、但手脚被绑住的顾问。它说"帮我查一下北京天气"，你去查，念给它听，它再组织成回答。真正动手的永远是你的程序。

## 2. 一次完整的工具调用回合

这是本课最重要的图，请对照 `demo_02_tool_call_roundtrip.py` 读懂每一步：

```text
你 → 模型     messages + tools（工具说明书）
模型 → 你     tool_calls: [{ id: "call_1", function: { name: "get_weather",
                                               arguments: "{\"city\": \"北京\"}" } }]
你            解析 arguments（它是一个 JSON 字符串），执行 get_weather(city="北京")
你 → 模型     messages 追加：
                assistant 消息（带着上面的 tool_calls）
                tool 消息（tool_call_id="call_1"，content 是结果的 JSON 字符串）
模型 → 你     "北京今天晴，气温 25。"
```

六个步骤里，第 3 步是你的程序在干活，其余都是模型在"说话"。记住这个事实：**模型从不执行函数，它只输出"想调用什么"**。`arguments` 是字符串而不是字典，就是因为模型本质上只是在生成文本。

demo 02 的关键知识点（细节见该文件顶部的【关键知识点】）：

**第 1 步多发了两个参数。** `tools` 是工具说明书列表。`tool_choice` 是调用策略，有四个取值：

| 取值 | 含义 |
| --- | --- |
| `"auto"` | 由模型自己决定用不用工具。最常用，`agentkit` 默认用它 |
| `"none"` | 不许调用工具 |
| `"required"` | 必须调用工具 |
| `{"type": "function", "function": {"name": "get_weather"}}` | 指定调用这一个 |

**第 2 步的 `response` 还是第 1 课那种对象，只是内容变了：**

```python
response.choices[0].finish_reason          # "tool_calls"，不再是 "stop"
response.choices[0].message.content         # None，没有正文
response.choices[0].message.tool_calls      # 一个列表，每个元素：
#     .id                   这次调用的编号，回传结果时要带上
#     .type                 固定是 "function"
#     .function.name        "get_weather"
#     .function.arguments   '{"city": "北京"}'   注意：是 JSON 字符串，不是字典
```

**`agentkit` 把上面这些整理成一个 `Turn` 对象。** `OpenAIChatModel.complete()` 返回的 `turn` 有三个属性：`turn.content`（正文，字符串）、`turn.tool_calls`（`ToolCall` 列表，每个有 `.id`、`.name`、`.arguments`）、`turn.wants_tools`（模型是否请求了工具）。

**模型一次可以请求多个工具**（并行调用）。你要逐个执行、逐个回传。

## 3. 怎么向模型描述一个工具

一份工具说明书有三个要素：

| 要素          | 作用                                     | 写法要点                                                   |
| ------------- | ---------------------------------------- | ---------------------------------------------------------- |
| `name`        | 模型要调用的函数名                        | 有语义的英文名，如 `get_weather`                           |
| `description` | 模型靠它判断"什么时候该用这个工具"       | 写清楚适用场景，不只是写"它是什么"                         |
| `parameters`  | 参数的 JSON Schema                        | 每个参数带上 `description`；必填的放进 `required`          |

`description` 的质量，直接决定模型会不会选对工具、传对参数。对比一下：

- 差：`"获取天气"`
- 好：`"查询某个城市当前的天气。用户问到天气、气温、要不要带伞时调用。"`

写它的心态，和你给公共函数写 JSDoc 一致：写给一个聪明但完全不了解上下文的调用方看。

demo 01 的关键知识点（细节见该文件顶部的【关键知识点】）：

模型看不到你的函数和它的 docstring，只看这份说明书。说明书和真实函数是两份东西，靠 `name` 对应。

`parameters` 是一份 JSON Schema，用到的主要是这几个键：

| 键 | 作用 |
| --- | --- |
| `type` | 数据类型：`string`、`number`、`integer`、`boolean`、`array`、`object` |
| `description` | 写给模型看的参数说明。模型据此决定每个参数填什么 |
| `enum` | 只能从给定的几个值里选 |
| `required` | 必填参数名的列表。不在这里面的参数都是选填 |
| `items` | 当 `type` 是 `array` 时，用它描述数组元素 |
| `default` | 默认值 |

说明书可以手写，也可以定义一个参数模型（继承 `BaseModel`），用 `WeatherArgs.model_json_schema()` 自动生成 `parameters`。后者改了参数自动同步，推荐。类型和 Schema 的对应表见第 2 课。

运行 `demo_01_tool_schema.py`（不需要 API Key）看一份完整的说明书，以及用 Pydantic 模型自动生成参数部分的写法。

## 4. 当模型"说错"的时候

模型是概率性的，它会犯错：工具名拼错、参数不是合法 JSON、漏掉必填参数、工具内部报错。

运行 `demo_03_when_things_go_wrong.py`（不需要 API Key）。四种错误，不兜底的写法全部崩溃。正确的做法是：**执行工具的函数永远不抛异常，而是把错误变成一段文字，当作工具结果回传给模型**。模型看到"错误：没有名为 get_wether 的工具"，下一次通常就能改对。这就是 Agent 的"自我修复"能力，而它来自你的工程兜底，不是来自模型。

demo 03 的关键知识点（细节见该文件顶部的【关键知识点】）：

模型给回来的 `ToolCall` 有三个属性：`call.id` 是这次调用的编号，回传结果时要放进 `tool` 消息的 `tool_call_id`；`call.name` 是想调用的工具名；`call.arguments` 是参数，一个 JSON 字符串。后两个完全由模型生成，不可信：

| 出错的情况 | 出在哪个属性 | 不兜底时会抛 |
| --- | --- | --- |
| 工具名不存在 | `call.name` | `KeyError` |
| 参数不是合法 JSON | `call.arguments` | `json.JSONDecodeError` |
| 缺必填参数，或多传了参数 | `call.arguments` | `TypeError` |
| 工具自己内部报错 | 和属性无关，是函数内部的问题 | 任意异常，例如 `RuntimeError` |

`call_safely` 的结构是三道关：工具名存在吗、`arguments` 能解析吗、函数能执行成功吗。每一关的失败都变成一段文字返回。无论走哪条路，它都返回字符串，绝不抛异常。

## 5. 两条必须遵守的格式规则

消息的顺序和格式有硬性要求，错了厂商会直接返回 400 错误：

1. 带着 `tool_calls` 的 assistant 消息后面，必须紧跟每一条 `tool` 消息，`tool_call_id` 要一一对应。不能只发结果不发请求，也不能在它们中间插入别的消息。
2. `tool` 消息的 `content` 必须是**字符串**，所以结果要 `json.dumps(...)`。直接放字典会报错。

还有一个隐蔽的坑：把模型的回复放回历史时，不要用 `message.model_dump()`，它会带上一堆值为 `null` 的字段，部分厂商会拒绝。`agentkit.models.assistant_message()` 就是为了这件事写的。

## 6. 常见问题排查

| 现象                         | 多半是什么原因                                                 | 怎么办                                                       |
| ---------------------------- | -------------------------------------------------------------- | ------------------------------------------------------------ |
| 模型不调用工具，直接瞎编     | 工具 `description` 没写清楚适用场景                            | 改成"做什么 + 什么时候调用"的句式                            |
| 模型调用了不存在的工具       | 模型幻觉                                                       | 执行层兜底，把错误回传（见第 4 节）                          |
| 参数缺字段或类型不对         | `parameters` 里的 `required`、类型写得不清楚                   | 给每个参数写 `description`，必填项放进 `required`            |
| 一次返回了多个 `tool_calls`  | 并行工具调用，模型想同时查几样东西                             | 逐个执行，逐个回传（第 4 课的循环会统一处理）                |
| 厂商返回 400，提到 tool 消息 | `tool` 消息和 `tool_calls` 没对上，或 `content` 不是字符串     | 检查第 5 节的两条规则                                        |

## 7. 作业

见 [exercise.md](exercise.md)：实现 `tool_schema()` 和 `ToolRegistry`，一个"登记工具、自动生成说明书、安全执行"的工具箱。第 4 课写 Agent 循环时，会直接用上你写的这个注册表。

## 8. 完成标准

- [ ] 三个 demo 跑通，并能不看资料画出第 2 节的六步回合
- [ ] `uv run pytest lessons/01-basic/03-tool-calling -q` 的 20 个测试全部通过（最后一个直接连真实模型）
- [ ] 你能解释：为什么执行工具的代码不能抛异常，而要把错误当成结果返回
- [ ] 你能说出 `message.tool_calls` 里每一项的 `.id`、`.function.name`、`.function.arguments` 各是什么，以及 `arguments` 为什么是字符串

到这里，Agent 的三个零件都齐了：模型调用、结构化输出、工具调用。下一课 [B04 · Agent 循环](../README.md)把它们拼成一个真正的 Agent。
