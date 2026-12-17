# B02 完成标准自答

## 1. 三个 demo 跑通，并能说出五段式 Prompt 的五个部分

## 3. 能解释：为什么 `response_format` 之后还需要 Pydantic 校验和重试

response_format知识保证模型输出对话时以sjon格式输出，但是不能保证输出json格式是按你自己的来

## 4. 能说出 `model_json_schema()`、`model_validate()`、`model_dump_json()` 各自返回什么，以及 `ValidationError.errors()` 里每一项的 `loc` 和 `msg` 是什么意思

    (1)~model_json_schema()~: 生成模型的 JSON Schema，里面含有properties属性，拆解成模型所需的JSON Schema

    (2)~model_validate()~: 对模型输出的json数据，进行数据类型验证

    (3)~model_dump_json()~:将json数据转成字符串，和model_dump()相反

    (4)~ValidationError.errors()属性讲解~：