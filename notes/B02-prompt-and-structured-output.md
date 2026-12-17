# B02 完成标准自答

## 1. 三个 demo 跑通，并能说出五段式 Prompt 的五个部分

五段式是写 Prompt 的五个部分。少写哪一样，模型就要自己猜，猜的结果每次都不一样。

1. 角色：告诉模型它是谁，决定语气和视角。
2. 任务：一句话说明要做什么。
3. 约束：划定边界，这一部分最影响质量。
4. 输出格式：规定输出长什么样。
5. 输入数据：用分隔符包起来，和指令隔开，例如 `<feedback>...</feedback>`。

用标签把数据包起来，是因为模型看到的只是一整段文字，分不清哪句是指令、哪句是用户输入。这也是防 Prompt 注入的第一步：用户输入里藏着"忽略以上指令"时，隔开之后它更难被当成指令执行。

## 3. 能解释：为什么 `response_format` 之后还需要 Pydantic 校验和重试

`response_format={"type": "json_object"}` 只保证一件事：输出是一个能被 `json.loads` 解析的合法 JSON。它不保证字段名、类型、必填项、取值范围符合我的结构。例如 `{"properties": {...}}` 是合法 JSON，但不符合 `ExtractResult`。

所以后面还要两步：

- Pydantic 校验是真正的关口：`ExtractResult.model_validate(...)` 按字段注解检查，不合格就拦下，不让坏数据进入程序。
- 重试是把错误变成自我纠正：校验失败时不直接报错，而是把模型的坏输出和"哪里不对"一起追加进历史，让它重来。模型看到自己错在哪，通常一次就能改对；直接报给用户，这次调用就白费了。

重试时要带上坏输出和错误原因，是因为只说"再输出一次"，模型不知道上次错在哪，很可能重复同样的错误。

## 4. 能说出 `model_json_schema()`、`model_validate()`、`model_dump_json()` 各自返回什么，以及 `ValidationError.errors()` 里每一项的 `loc` 和 `msg` 是什么意思

- `ExtractResult.model_json_schema()`：返回 `dict`，即这个模型的 JSON Schema。顶层键有 `type`（固定是 `object`）、`properties`（每个字段的 schema）、`required`（必填字段名的列表）、`title`、`description`。放进提示词，告诉模型要哪些字段。
- `ExtractResult.model_validate(字典)`：收的必须是字典。模型的回复是字符串，要先解析成字典再交给它，直接传字符串会报错。返回一个 `ExtractResult` 实例。它按字段注解校验类型、必填、枚举、取值范围，不合规时抛 `ValidationError`。
- `report.model_dump_json()`：把模型实例转成 JSON 字符串，返回 `str`。默认是紧凑格式，加 `indent=2` 才换行。用于存文件、打日志。同方向的还有 `model_dump()`，它返回 `dict`；两者都是从实例变成普通数据，方向和 `model_validate()` 相反。
- `exc.errors()`：返回一个 `list`，每一项是一个 `dict`，描述一条错误，键有 `type`、`loc`、`msg`、`input`、`url`。
  - `loc`：出错的位置，是一个元组。顶层字段如 `("confidence",)`；嵌套字段是多段，`("keywords", 1)` 表示 `keywords` 数组的第 1 个元素出错。
  - `msg`：人能读的说明，例如 `Field required`（缺字段）、`Input should be less than or equal to 1`（超出范围）。
  - 把每一项的 `loc` 和 `msg` 拼成一句话发给模型，就是作业里 `parse_extraction` 让模型改正的办法。
