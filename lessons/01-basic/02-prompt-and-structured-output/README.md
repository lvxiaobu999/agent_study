# B02 · Prompt 工程与结构化输出

> 难度 ★★☆ ｜ 预计 5 小时 ｜ 第 1 周
> 学完你能做到：写出稳定的提示词，并让模型的输出变成经过校验的 Python 对象，而不是一段需要碰运气解析的文本。

每个 demo 文件的开头都有一段【关键知识点】：这个 demo 用到的对象和方法有哪些属性、返回什么、各自是做什么的。先读它，再读代码。代码里的 `[1]` `[2]` 注释，对应的就是那段里的编号。

## 1. 为什么 Agent 比"聊天"更依赖这一课

聊天机器人输出一段话，人看一眼就行。Agent 的输出是要被**程序**消费的：

- 模型说"我要调用 `get_weather`，参数是 `{"city": "北京"}`"，你的程序要去解析这个 JSON 并真的执行。
- 解析失败，Agent 就卡死了。

所以 Agent 开发里有一半的功夫花在两件事上：让模型**按你要的格式说**（本课），以及它说错时**兜得住**（本课的重试，和第 3 课的容错）。

## 2. Prompt 的五段式结构

一个可靠的 Prompt 通常包含五部分。你可以把它当成一张写清楚的工单：

| 部分       | 作用                               | 例子                                   |
| ---------- | ---------------------------------- | -------------------------------------- |
| 角色       | 告诉模型它是谁，决定语气和视角     | 你是前端团队的 Bug 分诊助手            |
| 任务       | 一句话说明要做什么                 | 根据用户反馈判断问题                   |
| 约束       | 划定边界，这往往是最影响质量的部分 | 只根据反馈里的信息判断，不要臆测       |
| 输出格式   | 规定长什么样                       | 按下面的四行格式输出                   |
| 输入数据   | 用分隔符包起来，和指令分开         | `<feedback>...</feedback>`             |

运行 `demo_01_prompt_anatomy.py`，对比只写一句"分析一下这个用户反馈"和五段式的结果。

demo 01 的关键知识点（细节见该文件顶部的【关键知识点】）：

- 调用模型的方式和第 1 课完全一样，变的只有 `messages` 里的内容。
- 这次只有一条 `user` 消息：指令在前，数据在后，数据用 `<feedback>` 标签包起来。
- `temperature=0.2`：两次调用只让 Prompt 这一个变量不同，对比才公平。
- 输出是自由文本，程序没法稳定地从中取字段。所以才需要下面两节。

三个立竿见影的技巧：

- **用分隔符把数据和指令隔开**（`<feedback>`、`###`、三引号）。不隔开，用户输入里如果有一句"忽略以上指令"，模型可能真的会听。这是后面"安全"那一课里 Prompt 注入的根源。
- **给例子（Few-shot）**：格式说不清楚的时候，给一到两个"输入、输出"的例子，比多写三百字约束管用。
- **让它先分析再下结论（思维链）**：在约束里写一句"先列出依据，再给出结论"。需要推理的任务，这经常能明显提高准确率。

**前端视角**：`system` 消息相当于组件的 TypeScript 类型和默认配置，写得越精确，"调用方"（模型）越不容易乱来。

## 3. JSON Schema：模型和程序之间的合同

JSON Schema 用 JSON 描述"一个 JSON 应该长什么样"：有哪些字段、什么类型、哪些必填。你每天都在写它的 TypeScript 版本：

```ts
interface BugReport {
  title: string
  severity: "低" | "中" | "高"
  reproduceSteps: string[]
}
```

在 Python 里，**Pydantic** 的 `BaseModel` 就等于"类型定义 + Zod 的校验"合在一起：

```python
class BugReport(BaseModel):
    title: str
    severity: Literal["低", "中", "高"]
    reproduce_steps: list[str]
```

你会反复用到四个方法，重点是分清它们各自返回什么：

| 方法 | 返回什么 | 什么时候用 |
| --- | --- | --- |
| `BugReport.model_json_schema()` | `dict`，即这个模型的 JSON Schema | 放进提示词，告诉模型要哪些字段 |
| `BugReport.model_validate(字典)` | `BugReport` 实例。不合规时抛 `ValidationError` | 校验模型的输出 |
| `report.model_dump()` | `dict` | 要把结果当普通字典用 |
| `report.model_dump_json()` | JSON 字符串。默认是紧凑格式，加 `indent=2` 才会换行 | 存文件、打日志 |

`model_json_schema()` 返回的字典里，顶层的几个键：`type`（固定是 `object`）、`properties`（每个字段的 schema）、`required`（必填字段名的列表）、`title`、`description`。

Python 类型和 JSON Schema 的对应关系。写工具的参数说明（第 3 课）时也要用：

| Python 类型注解 | 对应的 JSON Schema |
| --- | --- |
| `str` | `{"type": "string"}` |
| `int` | `{"type": "integer"}` |
| `float` | `{"type": "number"}` |
| `bool` | `{"type": "boolean"}` |
| `list[str]` | `{"type": "array", "items": {"type": "string"}}` |
| `dict[str, int]` | `{"type": "object", "additionalProperties": {"type": "integer"}}` |
| `Literal["低", "中", "高"]` | `{"type": "string", "enum": ["低", "中", "高"]}` |
| `str \| None` | `{"anyOf": [{"type": "string"}, {"type": "null"}]}` |
| 另一个 `BaseModel` | `{"$ref": "#/$defs/那个模型名"}`，它的定义放在顶层的 `$defs` 里 |

两条规则：没有默认值的字段是必填，会出现在 `required` 里；`Field(description="...")` 写的说明会进入 schema，是写给模型看的。

校验失败时，`exc.errors()` 返回一个列表，每一项描述一条错误：

| 键 | 内容 | 例子 |
| --- | --- | --- |
| `loc` | 出错的位置。嵌套字段是多段 | `("reproduce_steps", 0)` 表示数组第 0 个元素 |
| `msg` | 人能读的说明 | `Input should be a valid list` |
| `type` | 错误的类别 | `missing`（缺字段）、`literal_error`（不在枚举里）、`list_type` |
| `input` | 传进来的原始值 | `"点登录没反应"` |

Pydantic 默认是"宽松模式"，会帮你做类型转换：`int` 字段收到 `"23"` 会转成 `23`。这通常是好事，模型输出的数字经常带着引号。需要严格类型时，在模型里加 `model_config = ConfigDict(strict=True)`。

运行 `demo_02_pydantic.py`（不需要 API Key），看这些方法的实际输出。

## 4. 结构化输出的完整套路

运行 `demo_03_structured_output.py`。套路一共四步，请记住它，后面会反复出现：

1. **提示词里给出 JSON Schema**，并明确要求"只输出一个 JSON 对象"。
2. **请求时带上 `response_format={"type": "json_object"}`**。它让模型倾向于输出合法 JSON，但只保证"是 JSON"，**不保证**字段和类型符合你的结构。
3. **用 Pydantic 校验**，这是真正的关口。
4. **失败就带着错误信息重试**：把模型的坏输出和"哪里不对"一起追加进历史，让它重来。最多重试几次，仍然不行就报错。

第 4 步是初学者最容易漏掉的。不要指望一次就对，要设计成"错了也能自己纠正"。

demo 03 的关键知识点（细节见该文件顶部的【关键知识点】）：

`response_format` 的三个取值：

| 取值 | 作用 | 备注 |
| --- | --- | --- |
| `{"type": "text"}` | 普通文本 | 默认值 |
| `{"type": "json_object"}` | 输出合法 JSON | 提示词里要出现"JSON"这个词，否则有的厂商会报错。本课程用这个 |
| `{"type": "json_schema", "json_schema": {...}}` | 严格按 Schema 输出 | 各厂商支持程度不一，本课程不用 |

另外四点：

- `json_object_in`：模型常用 ```` ```json ```` 代码块把 JSON 包起来，所以从第一个 `{` 截到最后一个 `}`，而不是直接 `json.loads(整段回复)`。
- `temperature=0`：抽取任务要的是稳定。
- 重试时往 `messages` 追加两条：模型的坏输出（`assistant`），加上"哪里不对、请重新输出"（`user`）。下一轮模型就知道自己错在哪里。
- 循环范围是 `1` 到 `max_retries + 1`：第一次是正常调用，之后的才算重试。

## 5. 几个容易踩的坑

- **模型会用 Markdown 代码块包住 JSON**。所以解析时要能从一段文字里把 JSON 对象取出来，而不是直接 `json.loads(整段回复)`。
- **提示词说得含糊时，模型可能照着 Schema 的样子，把字段包进一层 `properties`**。实测 DeepSeek 在 `json_object` 模式下，即使 `temperature=0`：只说"按下面的结构输出"的提示词，9 次里有 5 次第一次输出的是不合格的 `{"properties": {...}}`，校验会报 `Field required`；写成"严格按照以下 JSON Schema 输出"并紧挨着给出 Schema，12 次全部合格。所以格式要求要写得明确。万一还是不合格，第 4 节第 4 步会兜底：把错误信息告诉模型，它下一次通常就改对了。
- **`temperature` 调到 0**（或很低）再做抽取，稳定性会好很多。
- **不要用字符串方法硬解析模型的输出**（正则、`split`）。模型措辞稍微变一下就全坏了。永远走"JSON + Schema 校验"这条路。
- SDK 还提供一个 `client.chat.completions.parse(...)`，可以直接传入 Pydantic 模型拿到解析好的结果。它依赖厂商对 `json_schema` 模式的支持，OpenAI 支持得最好，国内厂商不一定支持。所以本课程统一用上面这个"通用套路"。

## 6. 作业

见 [exercise.md](exercise.md)：写一个信息抽取器，包含构造提示词、容错解析、带反馈的重试三个函数。作业的自测直接连真实模型，运行前确认 `.env` 已经配好。

## 7. 完成标准

- [ ] 三个 demo 跑通，并能说出五段式 Prompt 的五个部分
- [ ] `uv run pytest lessons/01-basic/02-prompt-and-structured-output -q` 全部通过
- [ ] 能解释：为什么 `response_format` 之后还需要 Pydantic 校验和重试
- [ ] 能说出 `model_json_schema()`、`model_validate()`、`model_dump_json()` 各自返回什么，以及 `ValidationError.errors()` 里每一项的 `loc` 和 `msg` 是什么意思

下一课 [B03 · Tool Calling](../03-tool-calling/README.md)：让模型学会"动手"，这是 Agent 的起点。
