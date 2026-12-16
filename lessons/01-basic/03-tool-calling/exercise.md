# 作业 B03：工具注册表

## 目标

在 `exercise_b03.py` 里实现两个东西：

- `tool_schema(func)`：从一个普通函数自动生成工具说明书（名字、说明、参数 Schema）。
- `ToolRegistry`：登记工具、生成 OpenAI 格式的工具列表、安全地执行工具。

写完之后，定义一个工具只需要在函数上加一个装饰器：

```python
registry = ToolRegistry()

@registry.register
def get_weather(city: Annotated[str, "城市名"] = "北京") -> dict:
    """查询某个城市当前的天气。"""

    return {"city": city, "天气": "晴"}
```

## 为什么做这个

第 4 课的 Agent 循环每一轮都要做三件事：把工具清单发给模型、执行模型请求的工具、把结果回传。这三件事正好对应注册表的三个方法。现在把它做扎实，第 4 课的循环本身就只有十几行。

这也是你第一次用到两个 Python 的"反射"能力：从类型注解读出信息（`typing.get_type_hints`）和从函数签名读出信息（`inspect.signature`）。它们相当于 TypeScript 里的 `infer` 和 `Parameters<typeof fn>`：类型信息在运行时还在，所以能自动生成文档和校验。后面把工具做成 MCP Server（中等阶段 M08）时，靠的也是它们。

## 要求

`test_exercise_b03.py` 里的 20 个测试就是验收标准，按四组来读：

**`tool_schema(func)`**

1. `name` 是函数名；`description` 是 docstring 的第一行（只有第一行），没有 docstring 就是空字符串。
2. `parameters` 形如 `{"type": "object", "properties": {...}, "required": [...]}`。参数类型按 `_TYPE_TO_SCHEMA` 映射；写成 `Annotated[str, "说明"]` 的参数多一个 `description`；没有默认值的参数进 `required`，顺序和签名一致。
3. 支持 `str`、`int`、`float`、`bool`、`list[str]`、`list[int]`；返回值的注解要忽略；遇到不支持的类型（比如 `dict`）抛 `TypeError`。

**`register` / `get` / `to_openai_tools`**

4. 三种注册方式都能用：`@registry.register`、`@registry.register(name=..., description=...)`、`registry.register(func)`。`register` 的返回值始终是函数本身。
5. 工具名默认取函数名，说明默认取 docstring 第一行，都可以被参数覆盖。既没有 docstring 也没传 `description` 时抛 `ValueError`，报错信息里包含 `description` 这个词。
6. 名字重复时抛 `ValueError`，报错信息里包含重复的工具名。`get()` 找不到时抛 `KeyError`。
7. `to_openai_tools()` 的每一项形如 `{"type": "function", "function": {"name", "description", "parameters"}}`，顺序和注册顺序一致。

**`execute`**

8. 成功时返回结果的 JSON 字符串。
9. 任何失败都不抛异常，返回以"错误"开头的文字：工具不存在（写出是哪个名字）、`arguments_json` 不是合法 JSON、参数和签名对不上（缺参数、多参数）、函数内部抛了异常（要写出异常类型和内容）。
10. 结果里有无法转 JSON 的对象（比如日期）时，用 `str()` 兜底，仍然返回 JSON。

**真实模型端到端**（前 19 个测试都不需要模型，这一个会真实调用）

11. 把注册表交给真实模型，走完一次工具调用回合：`to_openai_tools()` 生成的清单要交给模型；模型请求的必须是 `get_weather`；你的 `execute` 的返回值不能以"错误"开头；把结果回传后，模型最终的回答里要带上工具查到的天气。

## 怎么开始

```bash
uv run pytest lessons/01-basic/03-tool-calling -q     # 现在应该是 20 个失败
# 打开 exercise_b03.py，建议按 tool_schema → register → to_openai_tools → execute 的顺序做
uv run pytest lessons/01-basic/03-tool-calling -q     # 目标：20 个通过
```

## 提示

从上往下看，能靠前一条做出来就不要看后一条。

<details>
<summary>提示 1：怎么拿到函数的类型注解和签名</summary>

```python
import inspect, typing
from typing import Annotated

typing.get_type_hints(func, include_extras=True)
# {"city": str, "unit": Annotated[str, "温度单位"], "return": dict}

inspect.signature(func).parameters["unit"].default          # "摄氏度"
inspect.signature(func).parameters["city"].default          # inspect.Parameter.empty，表示没有默认值

typing.get_origin(Annotated[str, "温度单位"]) is Annotated   # True
typing.get_args(Annotated[str, "温度单位"])                  # (str, "温度单位")
```

</details>

<details>
<summary>提示 2：register 怎么同时支持三种用法</summary>

关键在于判断 `func` 参数有没有传进来：

```python
def register(self, func=None, *, name=None, description=None):
    def decorate(target):
        ...
        return target
    return decorate(func) if func is not None else decorate
```

</details>

<details>
<summary>提示 3：docstring 的第一行</summary>

```python
doc = inspect.getdoc(func) or ""
first_line = doc.splitlines()[0].strip() if doc else ""
```

</details>

<details>
<summary>提示 4：execute 的检查顺序</summary>

先查工具在不在，再 `json.loads`（接住 `JSONDecodeError`），再调用函数（用 `try/except Exception` 兜底），最后 `json.dumps(result, ensure_ascii=False, default=str)`。

</details>

## 验收标准

- 20 个测试全部通过（最后一个会真实调用模型，运行前确认 `.env` 已经配好）。
- 用真模型试一次你自己的注册表（它会打印生成的工具清单、模型的调用请求、你的 `execute` 的返回值和最终回答）：

```bash
uv run python lessons/01-basic/03-tool-calling/try_your_registry.py
```

- 你能解释：为什么"工具内部报错"也要当成正常结果返回给模型？

## 选做挑战

1. 让 `tool_schema` 支持 `list[float]` 和可选参数 `X | None`。
2. 给 `Tool` 加一个 `dangerous: bool` 字段，危险工具（比如删文件、执行命令）在执行前先打印一行警告。这是中等阶段 M09「人在回路」的雏形。

## 做完之后

把 `exercise_b03.py` 发给我 review，说一声"看一下我的 B03 作业"。这是基础阶段前半段最重要的一个作业，我会看得比前两个更细。
