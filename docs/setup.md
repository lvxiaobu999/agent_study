# 环境搭建

只需要做一次，大约 15 分钟。做完的标志是第 4 步的两条命令都能跑通。

## 你需要准备的

- **uv**：你已经在用，这里不介绍安装。
- **Python 3.13**：不用自己装。仓库根目录有 `.python-version`，`uv sync` 会自动使用或下载对应版本。
- **一个大模型的 API Key**：见第 2 步。

## 第 1 步：安装依赖

在仓库根目录（`E:\study\AI_Dev`）运行：

```bash
uv sync
```

它会创建虚拟环境 `.venv/`，安装所有依赖，并把 `src/agentkit` 以"可编辑"方式装进去（改了代码立刻生效）。

如果看到一句关于 hardlink 的警告，可以直接忽略。那是因为 uv 的缓存在 C 盘、项目在 E 盘。想消除它，设置一个环境变量 `UV_LINK_MODE=copy`。

## 第 2 步：申请一个 API Key

仓库默认按**智谱 BigModel** 配置，它有免费模型，学习阶段基本不花钱。你也可以用 DeepSeek、通义千问、OpenAI 等，只要它提供 OpenAI 兼容接口。

| 厂商          | 接口地址（`LLM_BASE_URL`）                                          | 模型名示例（2026 年 12 月从官网查到，以官网为准）      |
| ------------- | ------------------------------------------------------------------- | -------------------------------------------------------- |
| 智谱 BigModel | `https://open.bigmodel.cn/api/paas/v4`                              | `glm-4.7-flash`（免费）、`glm-5.3-flash`、`glm-5.4`       |
| DeepSeek      | `https://api.deepseek.com`                                          | `deepseek-flash`、`deepseek-v4-pro`                       |
| 阿里云百炼    | `https://dashscope.aliyuncs.com/compatible-mode/v1`                 | `qwen-plus`                                               |

阿里云百炼的这个地址是旧版地址，目前仍可用；官网推荐改用带业务空间 ID 的新地址，需要的话照官网填。

两点提醒：

- **模型名会变。** 上面列出的名字是我在 2026 年 12 月从官网查到的，拿不准时用第 4 步的 `list_models.py` 查。
- **Key 就是钱。** 只放在 `.env` 里，不要贴到聊天记录、代码或简历里。`.gitignore` 已经把 `.env` 排除。

## 第 3 步：写入配置

```bash
# Git Bash
cp .env.example .env
```

```powershell
# PowerShell
Copy-Item .env.example .env
```

打开 `.env`，写入下面几行（`.env.example` 里只有操作说明、没有默认值，所以变量要自己写，名字和这里保持一致）：

```bash
LLM_API_KEY=你的 Key
LLM_BASE_URL=接口地址，用上面表里的某一个
LLM_MODEL=模型名，用上面表里的某一个
```

只用智谱的话，后两行可以不写，代码里的默认值就是智谱的地址和 `glm-4.7-flash`。换了厂商，三行都写上。

## 第 4 步：验证

```bash
# 确认模型名没写错（会列出你的 Key 可用的模型）
uv run python scripts/list_models.py

# 跑通第一次调用
uv run python lessons/01-basic/01-llm-basics/demo_01_hello.py
```

第二条命令会打印模型对"用一句话解释什么是 Token"的回答、这次花了多少 token，以及完整的 `response` 对象长什么样（它的每个属性是做什么的，写在 `demo_01_hello.py` 文件顶部）。

## 第 5 步：跑一遍测试

```bash
uv run pytest
```

应该看到 `37 passed`（测试数量会随课程增加）。这些是仓库自己的离线测试，不需要 API Key：它们用假的 HTTP 服务顶替真实模型，验证 `agentkit` 工具包和示例代码的逻辑没问题。

每一课的作业自测是另一回事，它们直接连你配好的真实模型：

```bash
uv run pytest lessons/01-basic/01-llm-basics -q
```

每次运行都会真实调用模型（消耗少量 token），所以要先完成第 3 步。它只断言你的代码做了什么，不断言模型的措辞，所以可以放心反复跑。

## 可选：用 git 管起来

```bash
git init
git add .
git commit -m "课程初始结构"
```

每完成一课就提交一次。三个月后回头看提交记录，会很有成就感，面试时也是一个加分项。

## 日常用得到的命令

| 想做什么                 | 命令                                                     |
| ------------------------ | -------------------------------------------------------- |
| 运行某个示例             | `uv run python <示例文件路径>`                            |
| 跑某一课的作业自测       | `uv run pytest lessons/01-basic/01-llm-basics -q`         |
| 跑仓库自带的所有测试     | `uv run pytest`                                           |
| 查可用模型               | `uv run python scripts/list_models.py`                    |
| 临时执行一小段 Python    | `uv run python -c "..."`                                  |

## 常见问题

**终端里中文乱码，或者报 `UnicodeEncodeError`**

Windows 终端的默认编码不是 UTF-8。在命令前面加 `PYTHONUTF8=1`：

```bash
PYTHONUTF8=1 uv run python lessons/01-basic/01-llm-basics/demo_02_history.py
```

一劳永逸的办法是把它加进系统环境变量：设置里搜索"环境变量"，新建用户变量 `PYTHONUTF8`，值填 `1`，然后重开终端。

**`AuthenticationError`（401）**

Key 不对，或者 `.env` 里还是占位文字。打开 `.env` 检查 `LLM_API_KEY`，注意不要带多余的引号和空格。

**提示模型不存在，或者 404**

多半是模型名过时，或者 `LLM_BASE_URL` 多写了路径。运行 `uv run python scripts/list_models.py`。

**开着代理时连接失败**

代理软件可能没有拦截命令行程序的流量。uv 安装依赖、Python 发 HTTP 请求时都会读取 `HTTPS_PROXY` 环境变量，必要时先在终端里设置它。

**VS Code 里找不到解释器**

按 `Ctrl+Shift+P`，选"Python: Select Interpreter"，选 `.venv` 里的那一个。

更多和模型调用有关的报错，见 [B01 的"常见报错速查"](../lessons/01-basic/01-llm-basics/README.md)。
