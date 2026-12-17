# 作业 B02：信息抽取器

## 目标

在 `exercise_b02.py` 里实现三个函数，把一段用户反馈稳定地变成一个 `ExtractResult` 对象：

- `build_extraction_prompt(text)`：构造提示词。
- `parse_extraction(reply)`：容错解析，失败时抛 `OutputParseError`。
- `extract(client, model, text, max_retries, say)`：调用真实模型、解析，失败就带着错误信息重试。

`ExtractResult` 模型已经为你写好了，不用改。作业的自测直接连真实模型，每次运行会消耗少量 token。

## 为什么做这个

"提示词 → 结构化输出 → 校验 → 失败重试"是 Agent 里最高频的模式。第 3 课里模型发出的"工具调用请求"就是一段要解析的 JSON；后面的规划课里，模型输出的"任务计划"也是。把这个套路亲手写一遍，之后所有"让模型输出结构化数据"的场景都是它的重复。

## 要求

`test_exercise_b02.py` 里的 11 个测试就是验收标准（最后 4 个会真实调用模型）：

**提示词**

1. 包含要抽取的原文、`ExtractResult` 的四个字段名，并且明确要求输出 JSON。

**解析**

2. 能解析纯 JSON。
3. 能解析被 ```` ```json ```` 代码块包着的 JSON。
4. 能解析前后带了解释性文字的 JSON。
5. 遇到不是 JSON 的文字、残缺的 JSON，抛 `OutputParseError`。
6. 内容不符合结构（`confidence` 超出 0 到 1、`sentiment` 不在三个选项里、`keywords` 不是数组、缺字段），也抛 `OutputParseError`。注意：Pydantic 抛的是 `ValidationError`，你要把它转换成 `OutputParseError`。

**重试**

7. 第一次就成功时，只调用模型一次。
8. 第一次失败时，在历史后面追加两条消息再调用：模型上一次的输出（assistant），以及一条说明问题、要求重新输出 JSON 的消息（user）。原来的提示词要原样保留。
9. 重试 `max_retries` 次仍然失败，抛 `OutputParseError`，模型总共被调用 `max_retries + 1` 次。

**端到端**

10. 什么都不替换时，`extract()` 在真实模型上能跑通：最多调用 3 次（第一次加 2 次重试），返回一个合格的 `ExtractResult`。

真实模型不会按测试的意思"第一次故意输出错"，也不保证第一次就输出对。所以测试 7、8、9 都把 `parse_extraction` 临时换成一个由测试控制的版本（相当于 `jest.spyOn(...).mockRejectedValueOnce(...)`），模型本身仍然真实参与。这要求 `extract` 里解析必须调用 `parse_extraction` 这个函数，不要把解析逻辑再写一遍。

测试 10 什么都不替换，检验的是你的提示词和解析真的管用。它允许重试，是因为模型第一次输出是否合格和提示词的措辞有关：写得含糊时，实测约一半概率不合格（比如把四个字段包进一层 `properties`），把错误信息告诉它，下一次通常就改对了。如果它失败了，先看测试输出里打印的模型原始输出。

## 怎么开始

```bash
uv run pytest lessons/01-basic/02-prompt-and-structured-output -q   # 现在应该是 11 个失败
# 打开 exercise_b02.py，建议按 parse → prompt → extract 的顺序做
uv run pytest lessons/01-basic/02-prompt-and-structured-output -q   # 目标：11 个通过
```

## 提示

从上往下看，能靠前一条做出来就不要看后一条。

<details>
<summary>提示 1：怎么从一段文字里取出 JSON 对象</summary>

找第一个 `{` 和最后一个 `}`，取中间（含两端）的子串再 `json.loads`。这样前后的解释文字和代码块的标记都会被去掉。

</details>

<details>
<summary>提示 2：怎么把 ValidationError 变成 OutputParseError</summary>

```python
try:
    return ExtractResult.model_validate(data)
except ValidationError as exc:
    raise OutputParseError(f"输出不符合结构：{exc.errors()[0]['msg']}") from exc
```

`json.loads` 抛的 `JSONDecodeError` 也要接住并同样转换。

</details>

<details>
<summary>提示 3：extract() 的骨架</summary>

```python
def extract(client, model, text, max_retries=2, say=print):
    messages = build_extraction_prompt(text)
    for _ in range(max_retries + 1):
        response = client.chat.completions.create(model=model, messages=messages, temperature=0, response_format={"type": "json_object"})
        reply = response.choices[0].message.content or ""
        say(reply)
        try:
            return parse_extraction(reply)
        except OutputParseError as exc:
            messages.append({"role": "assistant", "content": reply})
            messages.append({"role": "user", "content": f"上面的输出有问题：{exc}。请修正后重新输出，只输出一个 JSON 对象。"})
    raise OutputParseError("重试次数用完")
```

</details>

## 验收标准

- 11 个测试全部通过。
- 自己找几段文字试一试，看它抽得准不准：

```bash
uv run python lessons/01-basic/02-prompt-and-structured-output/try_your_extractor.py
```

- 你能解释：重试的时候，为什么要把模型上一次的坏输出也放进历史，而不是只说"再输出一次"？

## 选做挑战

1. 给 `ExtractResult` 加一个字段 `aspect_scores: dict[str, int]`（方面到 1 至 5 分的映射），让提示词和校验跟着更新。
2. 用同一个模型、同一段文本，对比 `temperature` 为 0 和 1 时各跑 10 次的成功率。

## 做完之后

和上一课一样，把 `exercise_b02.py` 发给我 review，说一声"看一下我的 B02 作业"。
