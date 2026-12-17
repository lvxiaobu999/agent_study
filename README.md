# AI_Dev：3 个月，从前端工程师到 Agent 应用开发

这是一个为一个人定制的课程仓库：7 年前端经验（Vue、React、Next.js），会 Python 和 uv，可以全职学习，目标是在 12 周内亲手做出一个能上线的 Agent 项目。

它只做三件事：

1. **把 Agent 开发的知识按难度梳理清楚**：[docs/syllabus.md](docs/syllabus.md)。招聘要求里的工具（向量数据库、LangChain、LangGraph、LangSmith、MCP 等）在哪一课学，查大纲里的「主流工具对照表」。
2. **每一课都配有可运行的示例和可自测的作业**：[lessons/](lessons/README.md)
3. **所有的课都往同一个落地项目上叠**：[Deep Research Agent](project/README.md)

## 五分钟开始

```bash
cd E:\study\AI_Dev
uv sync                                                             # 安装依赖（Python 版本由 uv 自动处理）
cp .env.example .env                                                # 然后打开 .env，填入你的 API Key
uv run python scripts/list_models.py                                # 确认模型名没写错
uv run python lessons/01-basic/01-llm-basics/demo_01_hello.py       # 跑通第一次调用
```

详细的步骤和常见问题见 [docs/setup.md](docs/setup.md)。然后从 [B01 · 第一次调用大模型](lessons/01-basic/01-llm-basics/README.md) 开始学。

## 目录结构

```text
AI_Dev/
├── README.md               你正在读的这个文件：总览
├── pyproject.toml          依赖和工具配置，由 uv 管理
├── .env.example            配置模板（复制成 .env 后填入 Key，.env 不会提交）
│
├── docs/
│   ├── syllabus.md         课程大纲：全部知识点、作业、12 周安排、进度记录
│   ├── setup.md            环境搭建
│   └── mind-map.html       思维导图，用浏览器打开
│
├── lessons/                课程：三个难度目录，按数字顺序学
│   ├── 01-basic/           基础（第 1–4 周）
│   ├── 02-intermediate/    中等（第 5–8 周）
│   └── 03-advanced/        困难（第 9–12 周）
│
├── project/                落地项目 Deep Research Agent，从第 5 周起使用
├── notes/                  你的学习笔记
├── scripts/                辅助脚本
├── src/agentkit/           亲手长出来的 mini Agent 工具包，课程逐课往里加东西
└── tests/                  工具包和课程示例的离线测试（不需要 API Key）
```

每一课的目录里都有：讲解（`README.md`）、示例（`demo_*.py`）、作业说明（`exercise.md`）、作业骨架（`exercise_*.py`）、自测（`test_exercise_*.py`）。

## 12 周计划

| 周次   | 难度 | 内容                                                                                      |
| ------ | ---- | ----------------------------------------------------------------------------------------- |
| 1–4    | 基础 | 不用框架，手写一个可靠的 Agent 循环。毕业作业：命令行 Agent                                |
| 5–8    | 中等 | 做成 Web 应用：FastAPI、SSE、Next.js 界面、向量数据库与 RAG、LangChain 与 LangGraph、MCP、审批与持久化 |
| 9–12   | 困难 | 评估、LangSmith 与 Langfuse 追踪、规划与反思、多智能体编排、安全、成本、部署上线           |

每一周的细节见 [docs/syllabus.md](docs/syllabus.md)。

## 主流工具在课程里的位置

| 工具                              | 在哪一课学          | 说明                                                   |
| --------------------------------- | -------------------- | ------------------------------------------------------ |
| 向量数据库（Milvus、Chroma 等）   | 中等 04              | 选型、索引、混合检索、元数据过滤                       |
| RAG                               | 中等 05              | 手写一遍，再用 LangChain 对照一遍                      |
| LangChain                         | 中等 05、06          | 知道每个部件和你手写版的对应关系                       |
| LangGraph（任务编排）             | 中等 06、09，困难 04、05 | 约 30 小时实际使用：状态图、审批、持久化、多智能体 |
| LangSmith（监控与评估）           | 困难 02（评估在 01） | 接入追踪、看板、在线评估                               |
| Langfuse                          | 困难 02              | 可自部署的替代方案                                     |
| MCP                                | 中等 08              | 做 Server，也接入别人的 Server                         |

更完整的对照表在大纲里。

## 关于框架的立场

前 5 周一直手写，从中等 06 开始 LangGraph 成为主角。原因是：框架是给知道自己在干什么的人用的，先手写过，才知道框架替你做了什么、出了问题去哪里看。详情见大纲里的「关于框架」一节。

## 怎么学

每一课都走同一个循环：**读讲解 → 跑示例并动手改 → 做作业 → 跑自测 → 发给导师 review**。完整说明见 [lessons/README.md](lessons/README.md)。

三条最重要的规矩：

- 作业必须自己写。参考答案不在仓库里，写完之后发给我，我会 review 并给你看参考写法。
- 自测全过才算完成。作业的自测直接连真实模型：需要先配好 API Key，每次运行消耗少量 token。它只断言你的代码做了什么，不断言模型的措辞。
- 每课结束后，不看资料，用自己的话回答该课「完成标准」里需要手写的条目，写进 `notes/`。写不出来就是没懂。

## 为什么不是 simple、medium、high 三个平铺的目录

你最初设想的是 `simple/01-xxx.md` 加 `01-demo1.py`。思路是对的，按难度分三级我完全保留。在此基础上做了四处调整：

1. **难度目录加上序号。** `01-basic`、`02-intermediate`、`03-advanced`。难度和学习顺序是同一件事，文件浏览器里一眼就能看出先学哪个。
2. **每一课一个目录，而不是两个平铺的文件。** 一课除了讲解，还有三四个示例、作业说明、作业骨架和自测，一共七八个文件，放在一起才不乱。
3. **作业带自动化自测。** 每个作业都有 `pytest` 自测和验收标准，你不用猜"做完没有"。这是把前端的测试习惯搬过来。
4. **文件和目录用英文名，中文放在文档的标题和正文里。** 中文名在终端、Docker、CI 里都可能出编码问题。后面要部署，这一条会省掉很多麻烦。

## 当前进度

- [x] 仓库结构、工具包 `agentkit`、离线测试
- [x] 基础 01 第一次调用大模型
- [x] 基础 02 Prompt 工程与结构化输出
- [x] 基础 03 Tool Calling
- [ ] 基础 04 及之后：按你的学习进度逐课补上

完整的进度清单在 [docs/syllabus.md](docs/syllabus.md) 的末尾。
