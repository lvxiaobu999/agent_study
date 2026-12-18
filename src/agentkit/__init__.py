"""agentkit：在学习过程中亲手长出来的 mini Agent 工具包。

每一课只需要了解其中很少的一部分，课程里会说明该读哪个文件。

三个文件各自是干嘛的：
    config.py   配置与客户端：读 .env，创建 OpenAI 兼容的客户端
                （get_settings、get_client、run_example）
    models.py   模型的统一入口：Turn、ToolCall 两个数据类型，ChatModel 接口，
                真实模型 OpenAIChatModel，以及 assistant_message
    testing.py  测试辅助：RecordingClient（记录真实请求）、ScriptedModel（假模型）

每个类和公开方法都写了 docstring，说明它是干嘛的、参数是什么、返回什么。
在 IDE 里把光标放到名字上按 Ctrl+Q（或用鼠标悬停）就能看到。
"""
