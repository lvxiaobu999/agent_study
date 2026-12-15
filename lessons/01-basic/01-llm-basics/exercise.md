# 作业 B01：带记忆的聊天助手

## 目标

在 `exercise_b01.py` 里实现 `ChatSession`，一个带记忆、会自动裁剪历史的聊天会话。

## 为什么做这个

"把历史带上的多轮对话"和"历史太长时裁剪"，是后面 Agent 的地基：Agent 的全部状态就是一个不断变长的 `messages` 数组。这两件事现在做熟了，第 4 课写 Agent 循环时你只需要关注新东西。

作业不连真实模型，用的是 `ScriptedModel`（一个测试替身，相当于前端测试里的 mock 函数：预设返回值，并记录每次收到的参数）。所以作业可以反复跑，不花钱，结果稳定。

## 要求

打开 `exercise_b01.py`，补全 5 个 TODO。`test_exercise_b01.py` 里的 5 个测试就是验收标准，一条一条对应：

1. **system 永远排第 0 条**：`messages[0]` 始终是 system 消息。
2. **把历史带给模型**：第 2 次提问时，发给模型的 `messages` 必须是"system、第一问、回复一、第二问"。
3. **回复要记录**：`ask()` 返回模型的回复，并且这条回复出现在历史末尾。
4. **裁剪**：`ask()` 返回之前，system 之外的消息最多保留 `max_messages` 条（保留最新的）。
5. **开头不能是 assistant**：裁剪后，system 之后的第一条必须是 user 消息。如果一条 assistant 回复对应的提问已经被裁掉了，把这条回复也去掉。

## 怎么开始

```bash
# 1. 打开 lessons/01-basic/01-llm-basics/exercise_b01.py，补全 TODO

# 2. 跑自测（现在应该是 4 个失败、1 个通过）
uv run pytest lessons/01-basic/01-llm-basics -q

# 3. 全部通过后，用真模型试一下
uv run python lessons/01-basic/01-llm-basics/try_with_real_model.py
```

（第 3 步的脚本在仓库根目录运行即可，多聊几轮，观察历史被裁剪后模型什么时候开始忘记。）

## 提示

从上往下看，能靠第一条做出来就不要看第二条。

<details>
<summary>提示 1：ask() 的骨架</summary>

```python
def ask(self, user_text: str) -> str:
    self._messages.append({"role": "user", "content": user_text})
    reply = self.model.chat(self._messages)
    self._messages.append({"role": "assistant", "content": reply})
    self._trim()
    return reply
```

</details>

<details>
<summary>提示 2：_trim() 的思路</summary>

1. 取出 `self._messages[1:]`，如果长度没超过 `self.max_messages`，什么都不做。
2. 超过了，就只保留最后 `self.max_messages` 条。
3. 检查保留下来的第一条：如果它是 assistant，去掉它。
4. 最后把 system 消息拼回去。

</details>

<details>
<summary>提示 3：第 5 条规则的完整写法</summary>

```python
def _trim(self) -> None:
    system, rest = self._messages[0], self._messages[1:]
    if len(rest) > self.max_messages:
        rest = rest[-self.max_messages:]
    while rest and rest[0]["role"] == "assistant":
        rest = rest[1:]
    self._messages = [system, *rest]
```

</details>

## 验收标准

- `uv run pytest lessons/01-basic/01-llm-basics -q` 显示 5 个通过。
- 你能解释：为什么裁剪后开头不能是 assistant 消息？（想一想模型看到一段"没有提问的回答"会怎样。）

## 选做挑战

1. 把 `ask()` 换成流式：一边从模型接收一边打印，结束后把完整回复存进历史。（需要给 `OpenAIChatModel` 加一个流式方法，可以直接用 `client.chat.completions.create(..., stream=True)`。）
2. 把"按条数裁剪"改成"按字符预算裁剪"：总长度超过 3000 字符时，从最早的消息开始删。

## 做完之后

把你的 `exercise_b01.py` 发给我 review。可以直接说"看一下我的 B01 作业"，我会按三点评：正确性、可读性、有没有更像"工程"的写法。然后再进入下一课。
