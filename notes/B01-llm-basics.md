
# 完成B01-llm-basics作业后的课堂笔记

> 导师批注（2026-12-17）：原文一字未动，批注写在每题下面的引用块里。看完批注，在"重写"下面用自己的话再写一遍。

### 1、为什么多轮对话要自己维护 `messages`

    维护自己的messages，形成对话记忆，节省token开支

> **导师批注**
>
> 对的一半："形成对话记忆"是目的。但题目问的是"为什么要**自己**维护"，关键原因没写：模型没有记忆，`create()` 不保存任何东西。它每次只能看到你这一次请求里发的 `messages`，所以上一轮的用户消息和模型回复，必须由你亲手放进去，下一轮才会被一起发过去。
>
> 错的一半："节省 token 开支"说反了。每一轮都把全部历史发过去，`response.usage.prompt_tokens` 一轮比一轮大，花钱越来越多。维护历史是"用 token 换记忆"。作业里的"裁剪历史"才是为了控制这笔开支。
>
> 对照 README 第 1 节第 2 条、第 4.2 节。

**重写**：

（在这里写）

### 2、`response` 上三个必用的属性

    （1）response.choices[0].message.content是上下文回复内容。
    （2）response.choices[0].finish_reason === "stop" 表示对话完成标识;response.choices[0].usage表示token使用量；finish_reason == "length"意味着对话上下文超过了最大设定值，对话被截断了。

> **导师批注**
>
> **（1）基本对，用词要改。** 它是模型**这一轮**的回复正文，类型是 `str | None`（模型想调用工具时是 `None`），所以取值时写 `content or ""`。"上下文回复内容"里的"上下文"容易误导：它只是这次的回答，不包含之前的历史。
>
> **（2）有四处要订正。**
>
> 1. `===` 是 JavaScript 的写法，Python 里是 `==`（写 `===` 是语法错误）。
> 2. `response.choices[0].usage` 这个路径不存在。`usage` 在 `response` 上，不在 `choices[0]` 上（对着 SDK 核实过：`choices[0]` 只有 `finish_reason`、`index`、`logprobs`、`message` 四个字段），照原样写会报 `AttributeError`。正确写法是 `response.usage`，里面三个数：`prompt_tokens`（输入）、`completion_tokens`（输出）、`total_tokens`（合计）。算钱看这里，也用它留意历史是不是越来越长。
> 3. `finish_reason == "length"` 的含义说错了。它表示**回复**撞到了 `max_tokens` 上限（输出长度上限），话没说完就被截断，这段回答不能当成完整的。它和上下文窗口无关：输入太长是直接报错（`context length exceeded`），不会给你一个 `length`。
> 4. `finish_reason` 只写了 `"stop"` 和 `"length"` 两个值，题目要的是"这个属性是干什么的"：它告诉你模型为什么停下来，是你判断"这个回答算不算数"的依据。
>
> 今天做的一次实验可以记下来：上下文只有一句话（输入 42 个 token），把 `max_tokens` 设成 60，返回的就是 `finish_reason == 'length'`，`completion_tokens` 正好 60。另外，这 60 个 token 全花在了思考上（`reasoning_tokens == 60`），所以 `content` 是空字符串。这说明推理模型的思考也算输出、也占 `max_tokens`，上限给太小，正文一个字都出不来。
>
> **订正后的完整说法：**
>
> - `response.choices[0].message.content`：模型这一轮的回复正文，`str | None`，取值写 `content or ""`。几乎每次都用。
> - `response.choices[0].finish_reason`：模型为什么停下来。
>   - `"stop"`：正常说完了。
>   - `"length"`：回复达到 `max_tokens` 上限，被截断了，不能当成完整回答。
>   - `"tool_calls"`：模型想调用工具，等你执行（第 3 课）。
>   - `"content_filter"`：被内容审核拦截。
>   - 各家厂商还有自己的值，所以判断"正常说完"写 `== "stop"`，不要写 `!= "length"`。
> - `response.usage`：这次调用的 token 用量，`prompt_tokens`、`completion_tokens`、`total_tokens`。算钱，以及防止历史超出上下文窗口。
>
> 对照 README 第 4.1 节的两张表、第 6 节。

**重写**：

（在这里写）

### 3、完成标准里还没记的三条

这三条不是问答题，是"做过并留下记录"。各写一两行就够。

- [ ] 三个 demo 都用真实模型跑通，并且做过 4.2 的"失忆实验"。
  - 做的是哪一步，看到了什么现象：
- [ ] `uv run pytest lessons/01-basic/01-llm-basics -q` 全部通过。
  - 把输出的最后一行抄在这里：
- [ ] 用过至少一种方法，自己查出一个陌生对象的属性。
  - 用的是哪种方法（自动补全、`model_dump_json()`、Ctrl 点击类型名），查出了什么：
  - 提示：如果当时你是在 demo 01 打印出来的完整 `response` 里看到 `reasoning_content`，然后才来问我的，那就已经完成了这一条，照实记一笔就行。
