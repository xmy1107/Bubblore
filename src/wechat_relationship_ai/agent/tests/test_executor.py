from __future__ import annotations

import pytest

from wechat_relationship_ai.agent.executor import AgentExecutor
from wechat_relationship_ai.agent.tools.base import BaseTool, ToolParameter, ToolResult
from wechat_relationship_ai.agent.tool_registry import ToolRegistry


class FinalAnswerClient:
    def __init__(self) -> None:
        self.seen_messages: list[list[dict]] = []

    def chat_completion(self, **kwargs):  # type: ignore[no-untyped-def]
        self.seen_messages.append(kwargs.get("messages") or [])
        return {"choices": [{"message": {"content": "需要 generate_image 工具才能生成图片。"}}]}


@pytest.mark.asyncio
async def test_image_generation_request_uses_normal_executor_path_when_no_image_tool() -> None:
    executor = AgentExecutor(
        llm_client=FinalAnswerClient(),  # type: ignore[arg-type]
        tool_registry=ToolRegistry(),
    )

    messages = [
        message
        async for message in executor.run(
            "画一个我们吵架的漫画图",
            {"sessions": []},
        )
    ]

    assert len(messages) == 1
    assert messages[0].type == "text"
    assert "generate_image" in str(messages[0].content)
    assert messages[0].metadata == {"iteration": 1, "final": True}


@pytest.mark.asyncio
async def test_uploaded_image_is_included_in_first_llm_turn() -> None:
    client = FinalAnswerClient()
    executor = AgentExecutor(
        llm_client=client,  # type: ignore[arg-type]
        tool_registry=ToolRegistry(),
    )
    data_url = "data:image/png;base64,aW1n"

    messages = [
        message
        async for message in executor.run(
            "帮我看看这张截图",
            {"sessions": [], "_user_attachments": [{"name": "shot.png", "data_url": data_url}]},
        )
    ]

    assert messages[0].type == "text"
    user_content = client.seen_messages[0][1]["content"]
    assert isinstance(user_content, list)
    assert user_content[0]["type"] == "text"
    assert "用户本轮上传了 1 张图片" in user_content[0]["text"]
    assert user_content[1] == {"type": "image_url", "image_url": {"url": data_url}}


class ToolCallingClient:
    def __init__(
        self,
        *,
        tool_name: str = "generate_image",
        arguments: str = '{"prompt":"画一个测试漫画图","size":"1024x1024"}',
        final: str = "图片已生成。",
    ) -> None:
        self.calls = 0
        self.tool_name = tool_name
        self.arguments = arguments
        self.final = final
        self.seen_messages: list[list[dict]] = []

    def chat_completion(self, **kwargs):  # type: ignore[no-untyped-def]
        self.calls += 1
        self.seen_messages.append(kwargs.get("messages") or [])
        if self.calls == 1:
            return {
                "choices": [
                    {
                        "message": {
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call_1",
                                    "function": {
                                        "name": self.tool_name,
                                        "arguments": self.arguments,
                                    },
                                }
                            ],
                        }
                    }
                ]
            }
        return {"choices": [{"message": {"content": self.final}}]}


class RepeatedToolCallingClient:
    def __init__(self, tool_name: str = "generate_image") -> None:
        self.calls = 0
        self.tool_name = tool_name

    def chat_completion(self, **kwargs):  # type: ignore[no-untyped-def]
        self.calls += 1
        return {
            "choices": [
                {
                    "message": {
                        "content": None,
                        "tool_calls": [
                            {
                                "id": f"call_{self.calls}",
                                "function": {
                                    "name": self.tool_name,
                                    "arguments": '{"prompt":"画一个测试漫画图","size":"1024x1024"}',
                                },
                            }
                        ],
                    }
                }
            ]
        }


class StubImageTool(BaseTool):
    @property
    def name(self) -> str:
        return "generate_image"

    @property
    def description(self) -> str:
        return "生成图片"

    def get_parameters(self) -> dict[str, ToolParameter]:
        return {
            "prompt": ToolParameter(type="string", description="提示词", required=True),
            "size": ToolParameter(type="string", description="尺寸", required=False),
        }

    async def execute(self, **kwargs):  # type: ignore[no-untyped-def]
        return ToolResult(
            success=True,
            data={"image_url": "/api/agent/images/test.png", "size": kwargs.get("size")},
            metadata={"tool": self.name},
        )


class StubLineChartTool(BaseTool):
    @property
    def name(self) -> str:
        return "draw_line_chart"

    @property
    def description(self) -> str:
        return "绘制折线图"

    def get_parameters(self) -> dict[str, ToolParameter]:
        return {
            "metric": ToolParameter(type="string", description="指标", required=True),
            "bucket": ToolParameter(type="string", description="粒度", required=False),
        }

    async def execute(self, **kwargs):  # type: ignore[no-untyped-def]
        return ToolResult(
            success=True,
            data={"kind": "line", "metric": kwargs.get("metric"), "points": []},
            metadata={"tool": self.name},
        )


class StubRelationshipVisualTool(BaseTool):
    @property
    def name(self) -> str:
        return "create_relationship_visual"

    @property
    def description(self) -> str:
        return "生成单张关系视觉图"

    def get_parameters(self) -> dict[str, ToolParameter]:
        return {
            "topic": ToolParameter(type="string", description="主题", required=True),
            "style": ToolParameter(type="string", description="风格", required=False),
            "size": ToolParameter(type="string", description="尺寸", required=False),
        }

    async def execute(self, **kwargs):  # type: ignore[no-untyped-def]
        return ToolResult(
            success=True,
            data={"image": {"image_url": "/api/agent/images/visual.png"}, "style": kwargs.get("style")},
            metadata={"tool": self.name},
        )


class StubComicBookTool(BaseTool):
    @property
    def name(self) -> str:
        return "create_relationship_comic_book"

    @property
    def description(self) -> str:
        return "生成多页漫画书"

    def get_parameters(self) -> dict[str, ToolParameter]:
        return {
            "topic": ToolParameter(type="string", description="主题", required=True),
            "pages": ToolParameter(type="integer", description="页数", required=False),
            "style": ToolParameter(type="string", description="风格", required=False),
            "size": ToolParameter(type="string", description="尺寸", required=False),
        }

    async def execute(self, **kwargs):  # type: ignore[no-untyped-def]
        return ToolResult(
            success=True,
            data={"artifacts": [{"artifact_type": "comic_book", "pages": kwargs.get("pages")}]},
            metadata={"tool": self.name},
        )


@pytest.mark.asyncio
async def test_image_generation_tool_call_executes_registered_tool() -> None:
    registry = ToolRegistry()
    registry.register(StubImageTool())
    client = ToolCallingClient(
        tool_name="generate_image",
        arguments='{"prompt":"极简红苹果图标，白底，干净几何形状","size":"1024x1024"}',
        final="图片已生成。",
    )
    executor = AgentExecutor(
        llm_client=client,  # type: ignore[arg-type]
        tool_registry=registry,
    )

    messages = [
        message
        async for message in executor.run(
            "生成一张极简红苹果图标，白底",
            {"sessions": []},
        )
    ]

    assert [message.type for message in messages] == ["tool_call", "tool_result", "text"]
    assert client.calls == 2
    assert messages[0].content == {
        "tool": "generate_image",
        "arguments": {"prompt": "极简红苹果图标，白底，干净几何形状", "size": "1024x1024"},
    }
    assert messages[1].content == {
        "tool": "generate_image",
        "success": True,
        "data": {"image_url": "/api/agent/images/test.png", "size": "1024x1024"},
        "error": None,
    }
    assert messages[2].content == "图片已生成。"
    second_turn_messages = client.seen_messages[1]
    assert second_turn_messages[-2]["role"] == "assistant"
    assert second_turn_messages[-2]["tool_calls"][0]["function"]["name"] == "generate_image"
    assert second_turn_messages[-1]["role"] == "tool"
    assert second_turn_messages[-1]["name"] == "generate_image"
    assert "test.png" in second_turn_messages[-1]["content"]


@pytest.mark.asyncio
async def test_line_chart_request_uses_llm_selected_chart_tool() -> None:
    registry = ToolRegistry()
    registry.register(StubLineChartTool())
    client = ToolCallingClient(
        tool_name="draw_line_chart",
        arguments='{"metric":"coldness_score","bucket":"week"}',
        final="折线图已生成。",
    )
    executor = AgentExecutor(
        llm_client=client,  # type: ignore[arg-type]
        tool_registry=registry,
    )

    messages = [message async for message in executor.run("画冷淡趋势折线图", {"sessions": []})]

    assert [message.type for message in messages] == ["tool_call", "tool_result", "text"]
    assert client.calls == 2
    assert messages[0].content == {
        "tool": "draw_line_chart",
        "arguments": {"metric": "coldness_score", "bucket": "week"},
    }
    assert messages[1].content["data"]["kind"] == "line"


@pytest.mark.asyncio
async def test_single_comic_request_uses_llm_selected_relationship_visual_tool() -> None:
    registry = ToolRegistry()
    registry.register(StubRelationshipVisualTool())
    client = ToolCallingClient(
        tool_name="create_relationship_visual",
        arguments='{"topic":"画一张我们给对方买礼物的漫画","style":"modern_comic","size":"1024x1024"}',
        final="单张漫画已生成。",
    )
    executor = AgentExecutor(
        llm_client=client,  # type: ignore[arg-type]
        tool_registry=registry,
    )

    messages = [message async for message in executor.run("画一张我们给对方买礼物的漫画", {"sessions": []})]

    assert [message.type for message in messages] == ["tool_call", "tool_result", "text"]
    assert client.calls == 2
    assert messages[0].content == {
        "tool": "create_relationship_visual",
        "arguments": {"topic": "画一张我们给对方买礼物的漫画", "style": "modern_comic", "size": "1024x1024"},
    }
    assert messages[1].content["data"]["style"] == "modern_comic"


@pytest.mark.asyncio
async def test_comic_book_request_uses_llm_selected_comic_book_tool() -> None:
    registry = ToolRegistry()
    registry.register(StubComicBookTool())
    client = ToolCallingClient(
        tool_name="create_relationship_comic_book",
        arguments='{"topic":"做一本两页我们冷淡后修复的漫画书","pages":2,"style":"modern_comic","size":"1024x1024"}',
        final="漫画书已生成。",
    )
    executor = AgentExecutor(
        llm_client=client,  # type: ignore[arg-type]
        tool_registry=registry,
    )

    messages = [message async for message in executor.run("做一本两页我们冷淡后修复的漫画书", {"sessions": []})]

    assert [message.type for message in messages] == ["tool_call", "tool_result", "text"]
    assert client.calls == 2
    assert messages[0].content == {
        "tool": "create_relationship_comic_book",
        "arguments": {"topic": "做一本两页我们冷淡后修复的漫画书", "pages": 2, "style": "modern_comic", "size": "1024x1024"},
    }
    assert messages[1].content["data"]["artifacts"][0]["artifact_type"] == "comic_book"


@pytest.mark.asyncio
async def test_executor_stops_when_tool_call_limit_is_reached() -> None:
    registry = ToolRegistry()
    registry.register(StubImageTool())
    executor = AgentExecutor(
        llm_client=RepeatedToolCallingClient(),  # type: ignore[arg-type]
        tool_registry=registry,
        max_iterations=3,
        max_tool_calls=1,
        max_images_per_run=3,
    )

    messages = [message async for message in executor.run("连续调用工具", {"sessions": []})]

    assert [message.type for message in messages] == ["tool_call", "tool_result", "error"]
    assert messages[-1].metadata["limit"] == "max_tool_calls"
    assert "工具调用上限" in str(messages[-1].content)


@pytest.mark.asyncio
async def test_executor_stops_when_image_generation_limit_is_reached() -> None:
    registry = ToolRegistry()
    registry.register(StubImageTool())
    executor = AgentExecutor(
        llm_client=RepeatedToolCallingClient(),  # type: ignore[arg-type]
        tool_registry=registry,
        max_iterations=3,
        max_tool_calls=3,
        max_images_per_run=1,
    )

    messages = [message async for message in executor.run("连续调用工具", {"sessions": []})]

    assert [message.type for message in messages] == ["tool_call", "tool_result", "error"]
    assert messages[-1].metadata["limit"] == "max_images_per_run"
    assert "图片生成上限" in str(messages[-1].content)
