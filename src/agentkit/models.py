"""模型的统一入口：真实模型和测试替身实现同一套接口。

为什么要包一层？把"依赖"（模型）作为参数传进来，测试时才能换成假的，
道理和前端里把 fetch 抽成可替换的 client 一样。

这个文件从上到下一共四样东西：
    Message / ToolCall / Turn   三个数据类型：一条消息、一次工具调用请求、模型的一轮回复
    ChatModel                   接口：规定"模型"都要会什么
    OpenAIChatModel             真实实现：通过 OpenAI 兼容接口调用模型
    assistant_message()         工具函数：把 Turn 变成能放回历史的 assistant 消息

第 1、2 课只用到这里的 Message 类型。从第 3 课（工具调用）开始，示例会改用
OpenAIChatModel 和 Turn，代码里不再直接出现 SDK 的返回对象。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol

from openai import OpenAI

from agentkit.config import get_client, get_settings

# 一条消息就是一个普通的字典，例如 {"role": "user", "content": "你好"}。
# role 有四种：system（你写的设定）、user（用户说的话）、assistant（模型说过的话，
# 要你亲手放进历史）、tool（工具的执行结果，第 3 课）。
# 定义成类型别名，只是为了写类型标注时简短：messages: list[Message]。
Message = dict[str, Any]


@dataclass
class ToolCall:
    """模型发出的一次工具调用请求：模型"说"它想调用哪个工具、传什么参数。

    模型只会生成文本，不会真的执行任何东西。它把想做的事写成一段 JSON，
    你的程序负责解析并真正执行。这个类就是把那段文本整理成好用的形式。

    属性：
        id        这次调用的编号，由模型生成，例如 "call_abc123"。把结果回传给模型时
                  要用 tool_call_id 带上它，模型才知道这是哪一次调用的结果
        name      要调用的工具名，例如 "get_weather"
        arguments 参数，是一个 JSON 字符串，例如 '{"city": "北京"}'。注意是字符串不是字典，
                  要先 json.loads 才能用；而且模型可能给出不合法的 JSON，解析时要兜底

    什么时候会用到：OpenAIChatModel.complete() 把模型的回复整理成 Turn，
    其中 turn.tool_calls 就是 ToolCall 的列表。第 3 课的作业让你写一个能安全执行它的工具注册表。
    """

    id: str
    name: str
    arguments: str = ""


@dataclass
class Turn:
    """模型的一轮回复：要么是一段纯文本，要么是若干个工具调用请求。

    属性：
        content     回复正文，字符串。模型想调用工具时通常是空串
        tool_calls  模型请求调用的工具，ToolCall 的列表；没有工具调用时是空列表
        wants_tools 便利属性：tool_calls 不为空时为 True

    为什么要多这一个类，而不是直接用 SDK 返回的 response：
    response.choices[0].message 里什么都有，不同厂商还会多返回一些字段。
    Turn 只保留 Agent 循环真正要用的两样，写循环时只需要判断：

        if turn.wants_tools:   执行工具，把结果回传，再调一次模型
        else:                  这就是最终回答
    """

    content: str = ""
    tool_calls: list[ToolCall] = field(default_factory=list)

    @property
    def wants_tools(self) -> bool:
        """模型这一轮是不是在请求调用工具。等价于 bool(self.tool_calls)。"""
        return bool(self.tool_calls)


class ChatModel(Protocol):
    """ChatModel 是"模型"的接口：所有模型（真的、假的）都要满足它。

    这是 Python 的 Protocol，相当于 TypeScript 的 interface：不要求继承，
    只要下面两个方法都有，就能当作 ChatModel 用。所以 OpenAIChatModel（真的）
    和 ScriptedModel（测试用的假的）谁也没有继承它，却能互换。

    有了它，你的代码就可以写成"给我一个 ChatModel"，不关心背后是真是假：

        def run_agent(model: ChatModel, ...): ...

    这就是依赖注入：模型作为参数传进来，测试时换成假的（中等阶段 M01 会专门讲）。
    """

    def complete(self, messages: list[Message], tools: list[dict[str, Any]] | None = None) -> Turn:
        """模型的一轮完整回复，最常用的方法。

        参数：
            messages  到目前为止的完整对话。模型没有记忆，每次都要发全
            tools     工具说明书列表，格式见第 3 课 demo 01。传了，模型才可能请求调用工具；
                      不传，模型只会输出文本

        返回：
            一个 Turn。有工具调用请求时看 turn.tool_calls，否则看 turn.content。

        什么时候用：第 3 课起的 Agent 循环，每一轮都调它。
        """
        ...

    def chat(self, messages: list[Message]) -> str:
        """只要一段文字时的简便写法，等价于 complete(messages).content。

        什么时候用：聊天、信息抽取这类不需要工具的场合。
        它会丢掉 tool_calls：模型想调用工具时你察觉不到，所以 Agent 循环里不要用它。
        """
        ...


class OpenAIChatModel:
    """真实模型：通过 OpenAI 兼容接口调用模型，它是 ChatModel 接口的真实实现。

    它做的事只有一件：把 messages 发给模型，把 SDK 返回的 response 整理成一个 Turn。
    第 1、2 课里你直接写 client.chat.completions.create(...)；从第 3 课起改用它，
    代码里就不再出现 response.choices[0].message 这样的取值细节。

    属性：
        client  底层的 OpenAI 客户端，由 agentkit.config.get_client() 创建。
                base_url 加 api_key 决定连哪一家厂商
        model   模型名，例如 "glm-4.7-flash"

    三种创建方式：
        OpenAIChatModel.from_env()                                    按 .env 创建，最常用
        OpenAIChatModel(get_client(settings), settings.model)          等价于上一行
        OpenAIChatModel(RecordingClient(get_client()), settings.model) 外面再包一层记录器

    前端类比：它像一个封装好的 API client 模块（例如 src/api/client.ts），
    调用方只管调方法，不关心底层连的是哪个环境。
    """

    def __init__(self, client: OpenAI, model: str) -> None:
        """保存客户端和模型名。这一步不会发请求，也不会检查模型名对不对。

        参数：
            client  OpenAI 客户端，通常来自 agentkit.config.get_client()
            model   模型名，以厂商官网为准
        """
        self.client = client
        self.model = model

    @classmethod
    def from_env(cls) -> OpenAIChatModel:
        """按 .env 里的配置创建一个真实模型。等价于 cls(get_client(settings), settings.model)，
        其中 settings = get_settings()。

        它是类方法：不用先创建对象就能调，写法固定是 OpenAIChatModel.from_env()。

        什么时候用：示例和脚本里"连真实模型"的标准写法。
        测试里不要用它，因为它会读你的真实配置、发真实请求；测试把假的 client 传给构造函数。
        """
        settings = get_settings()
        return cls(get_client(settings), settings.model)

    def complete(self, messages: list[Message], tools: list[dict[str, Any]] | None = None) -> Turn:
        """把 messages 发给模型，等它把这一轮回复生成完，返回整理好的 Turn。

        参数和返回值的含义见 ChatModel.complete。这里讲它具体做了什么：
            1. tools 不为空时，请求里多带两个参数：tools（工具说明书）和
               tool_choice="auto"（调不调用工具，让模型自己决定）
            2. 调 client.chat.completions.create(...)。这一行会阻塞，直到模型生成完
            3. 把 response.choices[0].message 整理成 Turn：
               message.content 变成 turn.content（None 变成空串）；
               message.tool_calls 里的每一项变成一个 ToolCall：
               call.id、call.function.name、call.function.arguments 分别是 .id、.name、.arguments

        不捕获任何异常，原样往上抛。常见的是：
            openai.AuthenticationError   Key 不对（401）
            openai.NotFoundError         模型名或接口地址不对（404）
            openai.RateLimitError        请求太快或余额不足（429）
            openai.APIConnectionError    网络不通
        连接失败、超时、408、409、429、5xx，SDK 会先自动重试（见 config.get_client 的 max_retries）。
        在命令行里运行时，用 run_example() 包住入口，这些异常会被打印成一两行提示。

        用法：
            model = OpenAIChatModel.from_env()
            turn = model.complete([{"role": "user", "content": "你好"}])
            print(turn.content)
        """
        extra: dict[str, Any] = {}
        if tools:
            extra = {"tools": tools, "tool_choice": "auto"}
        response = self.client.chat.completions.create(model=self.model, messages=messages, **extra)
        message = response.choices[0].message
        tool_calls = [
            ToolCall(id=call.id, name=call.function.name, arguments=call.function.arguments or "")
            for call in (message.tool_calls or [])
        ]
        return Turn(content=message.content or "", tool_calls=tool_calls)

    def chat(self, messages: list[Message]) -> str:
        """只要一段文字：调用 complete(messages)，返回它的 content。详见 ChatModel.chat。"""
        return self.complete(messages).content


def assistant_message(turn: Turn) -> Message:
    r"""把模型的一轮回复（Turn）变成一条可以放回历史的 assistant 消息。

    为什么需要它：模型请求调用工具的那一轮回复，也必须原样放回 messages，
    下一轮模型才看得到"我刚才请求调用了什么"。但它不是一条普通的消息，
    除了 content 还要带上 tool_calls。

    返回的字典长这样（没有工具调用时只有 role 和 content 两项）：

        {"role": "assistant", "content": "",
         "tool_calls": [{"id": "call_abc", "type": "function",
                         "function": {"name": "get_weather", "arguments": "{\"city\": \"北京\"}"}}]}

    为什么不直接用 message.model_dump()：SDK 的 message 转成字典时会带上一堆值为 null
    的字段，部分厂商会拒绝这样的请求。自己拼最干净。

    什么时候用：Agent 循环里，执行工具之前。顺序固定是三步：
        messages.append(assistant_message(turn))       模型的请求放回历史
        执行工具
        messages.append({"role": "tool", "tool_call_id": call.id, "content": 结果})
    """
    message: Message = {"role": "assistant", "content": turn.content}
    if turn.tool_calls:
        message["tool_calls"] = [
            {
                "id": call.id,
                "type": "function",
                "function": {"name": call.name, "arguments": call.arguments},
            }
            for call in turn.tool_calls
        ]
    return message
