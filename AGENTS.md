# AGENTS.md

给在这个仓库里工作的 AI 助手看的项目约定。目前只有一条：提交信息怎么写。

## Git 提交信息

提交信息一律用**中文**书写，标题和正文都是。格式用 Conventional Commits：

    类型(范围): 中文描述

- 类型用英文小写：`feat`、`fix`、`docs`、`refactor`、`test`、`chore`、`style`、`perf`。
- 范围可省略。用到时也用英文小写，例如 `notes`、`docs`、`agentkit`、`lesson-02`。
- 前缀里的括号和冒号用半角，冒号后面空一格。写 `docs(notes): 订正笔记`，不要写 `docs（notes）：订正笔记`。
- 标题是一句话，不超过 30 个汉字，说清这次改了什么。
- 改动不止一处时，标题下面空一行再写正文。每条改动占一行，以 `- ` 开头，写明改了什么、为什么。
- 技术名词保持原样，不翻译，例如 `response_format`、Pydantic、docstring、B01。
- 生成提交信息时，只给出提交信息本身，不要附加解释。

示例：

    docs(notes): 订正 B02 笔记里 model_validate 的说明

    - 改正"收的是字典，不是 JSON 字符串"的说法
    - 补上 errors() 里 loc 和 msg 的含义
