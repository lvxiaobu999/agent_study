# B01 完成标准自答

## 3. 能不看资料说出：为什么多轮对话要自己维护 `messages`

因为模型没有记忆：`create()` 不保存任何东西，每次调用它只能看到这一次请求里发的 `messages`。所以上一轮的用户消息和模型回复，必须由我亲手 `append` 进去，下一轮才会被一起发过去，模型才"记得"之前说过什么。这和 HTTP 无状态、状态放在 cookie 或服务端是一回事。

代价是每一轮都发全部历史，`usage.prompt_tokens` 一轮比一轮大。所以维护历史是"用 token 换记忆"，作业里的裁剪历史是为了控制这笔开支。

## 4. 能不看资料说出 `response` 上三个必用的属性：`choices[0].message.content`、`choices[0].finish_reason`、`usage`，以及 `finish_reason == "length"` 意味着什么

- `response.choices[0].message.content`：模型这一轮的回复正文，类型是 `str | None`（模型想调用工具时是 `None`），所以取值时写 `content or ""`。
- `response.choices[0].finish_reason`：模型为什么停下来，用来判断这个回答算不算数。
  - `"stop"`：正常说完了。
  - `"length"`：回复达到 `max_tokens` 上限，话没说完就被截断了，不能当成完整回答。它和上下文窗口无关，输入太长是直接报错。
  - `"tool_calls"`：模型想调用工具，等我执行（第 3 课）。
  - `"content_filter"`：被内容审核拦截。
  - 各家厂商还有自己的值，所以判断"正常说完"写 `== "stop"`，不要写 `!= "length"`。
- `response.usage`：注意它在 `response` 上，不在 `choices[0]` 上。token 用量有三个数：`prompt_tokens`（输入）、`completion_tokens`（输出）、`total_tokens`（合计）。算钱看这里，也用它留意历史是不是越来越长。
