from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest

from wechat_relationship_ai.agent.executor import AgentMessage
from wechat_relationship_ai.agent.local_agent import build_agent_task_from_messages
from wechat_relationship_ai.agent.runtime import AgentRuntime
from wechat_relationship_ai.agent.tools.base import ToolResult
from wechat_relationship_ai.core.errors import NotFoundError
from wechat_relationship_ai.core.events import EventBus
from wechat_relationship_ai.stores.artifact_stores import AgentArtifactStore


class StubRegistry:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    def __len__(self) -> int:
        return 1

    def to_openai_function_schemas(self) -> list[dict[str, Any]]:
        return [{"type": "function", "function": {"name": "search_chat_history"}}]

    def list_tool_names(self) -> list[str]:
        return ["search_chat_history"]

    def has(self, name: str) -> bool:
        return name == "search_chat_history"

    async def execute(self, name: str, **kwargs: Any) -> ToolResult:
        self.calls.append({"name": name, "kwargs": kwargs})
        return ToolResult(success=True, data={"count": 1}, metadata={"tool": name})


class VisualRegistry:
    def __init__(self, *, fail_visual: bool = False) -> None:
        self.calls: list[dict[str, Any]] = []
        self.fail_visual = fail_visual

    def __len__(self) -> int:
        return 2

    def to_openai_function_schemas(self) -> list[dict[str, Any]]:
        return [
            {"type": "function", "function": {"name": "create_relationship_visual"}},
            {"type": "function", "function": {"name": "create_relationship_comic_book"}},
        ]

    def list_tool_names(self) -> list[str]:
        return ["create_relationship_visual", "create_relationship_comic_book"]

    def get_tool_description_summary(self) -> str:
        return "Available tools: create_relationship_visual, create_relationship_comic_book"

    def has(self, name: str) -> bool:
        return name in set(self.list_tool_names())

    async def execute(self, name: str, **kwargs: Any) -> ToolResult:
        self.calls.append({"name": name, "kwargs": kwargs})
        progress = kwargs.get("_progress")
        if name == "create_relationship_comic_book":
            if callable(progress):
                progress({"type": "progress", "step_id": "rag", "label": "检索漫画书关系证据", "status": "running"})
                progress({"type": "progress", "step_id": "rag", "label": "检索漫画书关系证据", "status": "completed", "matched_chunks": 1})
                progress({"type": "progress", "step_id": "storyboard", "label": "生成漫画书分镜", "status": "completed", "page_count": 2})
                progress({
                    "type": "progress",
                    "step_id": "image_api_page_1",
                    "label": "调用图片生成 API：第 1 页",
                    "status": "completed",
                    "provider": "autocode",
                    "model": "gpt-image-2",
                })
            return ToolResult(
                success=True,
                data={
                    "artifacts": [
                        {
                            "artifact_type": "comic_book",
                            "title": "关系故事漫画书",
                            "status": "completed",
                            "content": {"page_count": 2, "cover_image_url": "/api/agent/images/page1.png"},
                            "pages": [
                                {"page_no": 1, "status": "completed", "image_url": "/api/agent/images/page1.png"},
                                {"page_no": 2, "status": "completed", "image_url": "/api/agent/images/page2.png"},
                            ],
                        }
                    ],
                    "tools_used": ["search_chat_history", "build_comic_storyboard", "generate_image"],
                },
                metadata={"tool": name},
            )
        if self.fail_visual:
            if callable(progress):
                progress({"type": "progress", "step_id": "image_api", "label": "调用图片生成 API", "status": "running"})
                progress({"type": "progress", "step_id": "rag", "label": "检索关系证据", "status": "completed", "matched_chunks": 0})
                progress({"type": "progress", "step_id": "image_api", "label": "调用图片生成 API", "status": "failed", "error": "image provider timed out"})
            return ToolResult(
                success=False,
                data=None,
                error="image provider timed out",
                metadata={"tool": name},
            )
        if callable(progress):
            progress({"type": "progress", "step_id": "rag", "label": "检索关系证据", "status": "running"})
            progress({"type": "progress", "step_id": "rag", "label": "检索关系证据", "status": "completed", "matched_chunks": 1, "retrieval_mode": "fixture"})
            progress({"type": "progress", "step_id": "storyboard", "label": "生成视觉计划和安全提示词", "status": "completed", "composition_steps": 3})
            progress({
                "type": "progress",
                "step_id": "image_api",
                "label": "调用图片生成 API",
                "status": "completed",
                "provider": "autocode",
                "model": "gpt-image-2",
                "source": "url",
            })
        return ToolResult(
            success=True,
            data={
                "image": {
                    "image_url": "/api/agent/images/visual.png",
                    "image_path": "tmp/generated_images/visual.png",
                    "provider": "autocode",
                    "model": "gpt-image-2",
                    "size": "1024x1024",
                },
                "artifacts": [
                    {
                        "artifact_type": "image",
                        "title": "关系视觉图",
                        "status": "completed",
                        "content": {
                            "image_url": "/api/agent/images/visual.png",
                            "image_path": "tmp/generated_images/visual.png",
                            "provider": "autocode",
                            "model": "gpt-image-2",
                            "size": "1024x1024",
                        },
                    }
                ],
                "tools_used": ["search_chat_history", "build_visual_plan", "generate_image"],
                "intermediate_outputs": [
                    {
                        "type": "rag_queries",
                        "label": "RAG 检索词",
                        "content": {"queries": ["visual topic query", "support context query"], "query_count": 2},
                    },
                    {
                        "type": "visual_plan",
                        "label": "视觉计划",
                        "content": {"mode": "relationship_visual", "scene": "generic supportive relationship moment"},
                    },
                    {
                        "type": "image_prompt",
                        "label": "图片生成提示词",
                        "content": "Create a generic relationship visual from recorded process output.",
                    },
                ],
            },
            metadata={"tool": name},
        )


class LlmSelectedToolExecutor:
    def __init__(
        self,
        client: Any,
        registry: Any,
        max_iterations: int,
        *,
        tool_name: str,
        arguments: dict[str, Any],
        final_text: str,
    ) -> None:
        self.client = client
        self.registry = registry
        self.max_iterations = max_iterations
        self.tool_name = tool_name
        self.arguments = arguments
        self.final_text = final_text

    async def run(self, task: str, context: dict[str, Any]) -> AsyncIterator[AgentMessage]:
        yield AgentMessage(
            type="tool_call",
            content={
                "tool": self.tool_name,
                "arguments": self.arguments,
            },
        )
        progress_events: list[dict[str, Any]] = []

        def progress(payload: dict[str, Any]) -> None:
            progress_events.append(payload)

        result = await self.registry.execute(self.tool_name, **{**self.arguments, "_progress": progress})
        for payload in progress_events:
            yield AgentMessage(type="thinking", content=payload, metadata={"progress": True})
        yield AgentMessage(
            type="tool_result",
            content={
                "tool": self.tool_name,
                "success": result.success,
                "data": result.data,
                "error": result.error,
            },
        )
        if not result.success:
            yield AgentMessage(type="error", content=result.error or f"{self.tool_name} failed")
            return
        yield AgentMessage(type="text", content=self.final_text)


class StubExecutor:
    def __init__(self, client: Any, registry: StubRegistry, max_iterations: int) -> None:
        self.client = client
        self.registry = registry
        self.max_iterations = max_iterations

    async def run(self, task: str, context: dict[str, Any]) -> AsyncIterator[AgentMessage]:
        yield AgentMessage(
            type="tool_call",
            content={
                "tool": "search_chat_history",
                "arguments": {"query": "私密聊天内容", "top_k": 3},
            },
        )
        yield AgentMessage(
            type="tool_result",
            content={
                "tool": "search_chat_history",
                "success": True,
                "data": {"query": "私密聊天内容", "event": "私密聊天内容", "count": 1},
                "error": None,
            },
        )
        yield AgentMessage(type="text", content="完成")


class ChartExecutor:
    def __init__(self, client: Any, registry: StubRegistry, max_iterations: int) -> None:
        self.client = client
        self.registry = registry
        self.max_iterations = max_iterations

    async def run(self, task: str, context: dict[str, Any]) -> AsyncIterator[AgentMessage]:
        yield AgentMessage(
            type="tool_result",
            content={
                "tool": "draw_line_chart",
                "success": True,
                "data": {
                    "kind": "line",
                    "title": "冷淡趋势",
                    "points": [{"label": "2025-01", "value": 20}],
                    "stats": {"count": 1},
                },
                "error": None,
            },
        )
        yield AgentMessage(type="text", content="完成")


class ChartAndEvidenceExecutor:
    def __init__(self, client: Any, registry: StubRegistry, max_iterations: int) -> None:
        self.client = client
        self.registry = registry
        self.max_iterations = max_iterations

    async def run(self, task: str, context: dict[str, Any]) -> AsyncIterator[AgentMessage]:
        yield AgentMessage(
            type="tool_result",
            content={
                "tool": "draw_line_chart",
                "success": True,
                "data": {
                    "kind": "line",
                    "title": "冷淡趋势",
                    "points": [{"label": "2025-01", "value": 20}],
                },
                "error": None,
            },
        )
        yield AgentMessage(
            type="tool_result",
            content={
                "tool": "search_chat_history",
                "success": True,
                "data": {
                    "query": "私密聊天内容",
                    "results": [
                        {
                            "chunk_id": "chunk1",
                            "session_id": 2,
                            "text": "脱敏后的证据摘要",
                        }
                    ],
                    "count": 1,
                    "index_meta": {"retrieval_mode": "fixture"},
                },
                "error": None,
            },
        )
        yield AgentMessage(type="text", content="这里是最终分析。")


class ComicBookExecutor:
    def __init__(self, client: Any, registry: StubRegistry, max_iterations: int) -> None:
        self.client = client
        self.registry = registry
        self.max_iterations = max_iterations

    async def run(self, task: str, context: dict[str, Any]) -> AsyncIterator[AgentMessage]:
        yield AgentMessage(
            type="tool_result",
            content={
                "tool": "create_relationship_comic_book",
                "success": True,
                "data": {
                    "artifacts": [
                        {
                            "artifact_type": "comic_book",
                            "title": "关系里的距离与修复",
                            "status": "completed",
                            "content": {
                                "page_count": 2,
                                "cover_image_url": "/api/agent/images/page1.png",
                            },
                            "pages": [
                                {
                                    "page_no": 1,
                                    "title": "距离感",
                                    "status": "completed",
                                    "image_url": "/api/agent/images/page1.png",
                                    "caption": "有些话没有说出口。",
                                },
                                {
                                    "page_no": 2,
                                    "title": "修复",
                                    "status": "completed",
                                    "image_url": "/api/agent/images/page2.png",
                                    "caption": "关系多了一点可继续的余地。",
                                },
                            ],
                        }
                    ],
                    "tools_used": ["search_chat_history", "build_comic_storyboard", "generate_image"],
                },
                "error": None,
            },
        )
        yield AgentMessage(type="text", content="漫画书已生成。")


class FailedComicBookExecutor:
    def __init__(self, client: Any, registry: StubRegistry, max_iterations: int) -> None:
        self.client = client
        self.registry = registry
        self.max_iterations = max_iterations

    async def run(self, task: str, context: dict[str, Any]) -> AsyncIterator[AgentMessage]:
        yield AgentMessage(
            type="tool_result",
            content={
                "tool": "create_relationship_comic_book",
                "success": True,
                "data": {
                    "artifacts": [
                        {
                            "artifact_type": "comic_book",
                            "title": "关系故事漫画书",
                            "status": "failed",
                            "error": "page 1 failed",
                            "content": {"page_count": 1, "failed_pages": 1},
                            "pages": [
                                {
                                    "page_no": 1,
                                    "title": "距离感",
                                    "status": "failed",
                                    "error": "page 1 failed",
                                }
                            ],
                        }
                    ],
                },
                "error": None,
            },
        )


class SlideDeckExecutor:
    def __init__(self, client: Any, registry: StubRegistry, max_iterations: int) -> None:
        self.client = client
        self.registry = registry
        self.max_iterations = max_iterations

    async def run(self, task: str, context: dict[str, Any]) -> AsyncIterator[AgentMessage]:
        yield AgentMessage(
            type="tool_result",
            content={
                "tool": "create_relationship_slide_deck",
                "success": True,
                "data": {
                    "artifacts": [
                        {
                            "artifact_type": "slide_deck",
                            "title": "关系洞察简报",
                            "status": "completed",
                            "content": {"page_count": 2},
                            "pages": [
                                {
                                    "page_no": 1,
                                    "title": "关系状态摘要",
                                    "status": "completed",
                                    "metadata": {"bullets": ["只基于脱敏证据。"]},
                                },
                                {
                                    "page_no": 2,
                                    "title": "行动建议",
                                    "status": "completed",
                                    "metadata": {"bullets": ["先确认事实。"]},
                                },
                            ],
                        }
                    ],
                    "tools_used": ["search_chat_history", "build_slide_deck"],
                },
                "error": None,
            },
        )
        yield AgentMessage(type="text", content="幻灯片已生成。")


def build_runtime(registry: StubRegistry, event_bus: EventBus) -> AgentRuntime:
    return AgentRuntime(
        tool_registry_builder=lambda summary: registry,
        agent_raw_output_dir=lambda: Path("/tmp/unused"),
        event_bus=event_bus,
        llm_client_factory=lambda payload: object(),
        executor_factory=lambda client, tool_registry, max_iterations, max_tool_calls, max_images_per_run: StubExecutor(
            client,
            tool_registry,
            max_iterations,
        ),
    )


def build_runtime_with_artifact_store(
    registry: StubRegistry,
    event_bus: EventBus,
    artifact_store: AgentArtifactStore,
) -> AgentRuntime:
    return AgentRuntime(
        tool_registry_builder=lambda summary: registry,
        agent_raw_output_dir=lambda: Path("/tmp/unused"),
        event_bus=event_bus,
        artifact_store=artifact_store,
        llm_client_factory=lambda payload: object(),
        executor_factory=lambda client, tool_registry, max_iterations, max_tool_calls, max_images_per_run: ChartExecutor(
            client,
            tool_registry,
            max_iterations,
        ),
    )


def build_runtime_with_final_executor(
    registry: StubRegistry,
    event_bus: EventBus,
    artifact_store: AgentArtifactStore,
) -> AgentRuntime:
    return AgentRuntime(
        tool_registry_builder=lambda summary: registry,
        agent_raw_output_dir=lambda: Path("/tmp/unused"),
        event_bus=event_bus,
        artifact_store=artifact_store,
        llm_client_factory=lambda payload: object(),
        executor_factory=lambda client, tool_registry, max_iterations, max_tool_calls, max_images_per_run: ChartAndEvidenceExecutor(
            client,
            tool_registry,
            max_iterations,
        ),
    )


def build_runtime_with_comic_executor(
    registry: StubRegistry,
    event_bus: EventBus,
    artifact_store: AgentArtifactStore,
) -> AgentRuntime:
    return AgentRuntime(
        tool_registry_builder=lambda summary: registry,
        agent_raw_output_dir=lambda: Path("/tmp/unused"),
        event_bus=event_bus,
        artifact_store=artifact_store,
        llm_client_factory=lambda payload: object(),
        executor_factory=lambda client, tool_registry, max_iterations, max_tool_calls, max_images_per_run: ComicBookExecutor(
            client,
            tool_registry,
            max_iterations,
        ),
    )


def build_runtime_with_failed_comic_executor(
    registry: StubRegistry,
    event_bus: EventBus,
    artifact_store: AgentArtifactStore,
) -> AgentRuntime:
    return AgentRuntime(
        tool_registry_builder=lambda summary: registry,
        agent_raw_output_dir=lambda: Path("/tmp/unused"),
        event_bus=event_bus,
        artifact_store=artifact_store,
        llm_client_factory=lambda payload: object(),
        executor_factory=lambda client, tool_registry, max_iterations, max_tool_calls, max_images_per_run: FailedComicBookExecutor(
            client,
            tool_registry,
            max_iterations,
        ),
    )


def build_runtime_with_slide_deck_executor(
    registry: StubRegistry,
    event_bus: EventBus,
    artifact_store: AgentArtifactStore,
) -> AgentRuntime:
    return AgentRuntime(
        tool_registry_builder=lambda summary: registry,
        agent_raw_output_dir=lambda: Path("/tmp/unused"),
        event_bus=event_bus,
        artifact_store=artifact_store,
        llm_client_factory=lambda payload: object(),
        executor_factory=lambda client, tool_registry, max_iterations, max_tool_calls, max_images_per_run: SlideDeckExecutor(
            client,
            tool_registry,
            max_iterations,
        ),
    )


def build_runtime_with_visual_registry(
    registry: VisualRegistry,
    event_bus: EventBus,
    artifact_store: AgentArtifactStore,
) -> AgentRuntime:
    return AgentRuntime(
        tool_registry_builder=lambda summary: registry,
        agent_raw_output_dir=lambda: Path("/tmp/unused"),
        event_bus=event_bus,
        artifact_store=artifact_store,
        llm_client_factory=lambda payload: object(),
    )


def build_runtime_with_llm_selected_visual_tool(
    registry: VisualRegistry,
    event_bus: EventBus,
    artifact_store: AgentArtifactStore,
    *,
    tool_name: str,
    arguments: dict[str, Any],
    final_text: str,
) -> AgentRuntime:
    return AgentRuntime(
        tool_registry_builder=lambda summary: registry,
        agent_raw_output_dir=lambda: Path("/tmp/unused"),
        event_bus=event_bus,
        artifact_store=artifact_store,
        llm_client_factory=lambda payload: object(),
        executor_factory=lambda client, tool_registry, max_iterations, max_tool_calls, max_images_per_run: LlmSelectedToolExecutor(
            client,
            tool_registry,
            max_iterations,
            tool_name=tool_name,
            arguments=arguments,
            final_text=final_text,
        ),
    )


def test_list_tools_uses_registry_schema() -> None:
    registry = StubRegistry()
    runtime = build_runtime(registry, EventBus())

    assert runtime.list_tools({"summary_id": "fixture"}) == {
        "tools": [{"type": "function", "function": {"name": "search_chat_history"}}],
        "tool_names": ["search_chat_history"],
        "count": 1,
    }


@pytest.mark.asyncio
async def test_call_tool_publishes_only_safe_argument_metadata() -> None:
    registry = StubRegistry()
    event_bus = EventBus()
    events = []
    event_bus.subscribe(events.append)
    runtime = build_runtime(registry, event_bus)

    result = await runtime.call_tool(
        {"summary_id": "fixture"},
        tool_name="search_chat_history",
        arguments={"query": "私密聊天内容", "top_k": 3},
        request_id="req1",
    )

    assert result["result"]["data"] == {"count": 1}
    assert registry.calls == [
        {
            "name": "search_chat_history",
            "kwargs": {"query": "私密聊天内容", "top_k": 3},
        }
    ]
    assert [event.type for event in events] == ["tool.call.start", "tool.call.end"]
    assert events[0].payload == {
        "tool": "search_chat_history",
        "argument_keys": ["query", "top_k"],
    }
    assert "私密聊天内容" not in repr([event.payload for event in events])


@pytest.mark.asyncio
async def test_call_tool_unknown_tool_raises_not_found() -> None:
    runtime = build_runtime(StubRegistry(), EventBus())

    with pytest.raises(NotFoundError):
        await runtime.call_tool(
            {"summary_id": "fixture"},
            tool_name="missing",
            arguments={},
        )


@pytest.mark.asyncio
async def test_run_events_redacts_tool_call_arguments_from_stream_and_events() -> None:
    registry = StubRegistry()
    event_bus = EventBus()
    events = []
    event_bus.subscribe(events.append)
    runtime = build_runtime(registry, event_bus)

    emitted = [
        item
        async for item in runtime.run_events(
            {"input": "查一下这段私密聊天内容"},
            {"summary_id": "fixture"},
        )
    ]

    tool_message = next(
        item["message"]
        for item in emitted
        if item.get("message", {}).get("type") == "tool_call"
    )
    tool_result_message = next(
        item["message"]
        for item in emitted
        if item.get("message", {}).get("type") == "tool_result"
    )
    assert tool_message["content"] == {
        "tool": "search_chat_history",
        "argument_keys": ["query", "top_k"],
    }
    assert tool_result_message["content"]["data"]["query"] == "[omitted]"
    assert tool_result_message["content"]["data"]["event"] == "[omitted]"
    assert "私密聊天内容" not in repr(emitted)
    assert "私密聊天内容" not in repr([event.payload for event in events])
    assert [event.type for event in events] == [
        "agent.run.start",
        "agent.message.update",
        "tool.call.start",
        "agent.message.update",
        "tool.call.end",
        "agent.message.update",
        "agent.message.update",
        "agent.run.end",
    ]


@pytest.mark.asyncio
async def test_run_events_persists_chart_artifact_and_emits_reference(tmp_path: Path) -> None:
    registry = StubRegistry()
    event_bus = EventBus()
    events = []
    event_bus.subscribe(events.append)
    artifact_store = AgentArtifactStore(tmp_path / "agent_artifacts")
    runtime = build_runtime_with_artifact_store(registry, event_bus, artifact_store)

    emitted = [
        item
        async for item in runtime.run_events(
            {"input": "画冷淡趋势图"},
            {"summary_id": "fixture"},
        )
    ]

    artifact_event = next(item for item in emitted if item.get("event") == "artifact.created")
    artifact_id = artifact_event["artifact"]["artifact_id"]
    tool_result = next(
        item["message"]
        for item in emitted
        if item.get("message", {}).get("type") == "tool_result"
    )
    stored = artifact_store.read(artifact_id)

    assert artifact_event["artifact"]["artifact_type"] == "chart"
    assert tool_result["content"]["artifacts"] == [
        {
            "artifact_id": artifact_id,
            "artifact_type": "chart",
            "title": "冷淡趋势",
            "status": "completed",
        }
    ]
    assert stored["run_id"] == artifact_event["request_id"]
    assert stored["tool_name"] == "draw_line_chart"
    assert stored["content"]["chart"]["title"] == "冷淡趋势"
    assert "画冷淡趋势图" not in repr([event.payload for event in events])
    assert "artifact.created" in [event.type for event in events]


@pytest.mark.asyncio
async def test_image_generation_request_uses_llm_selected_relationship_visual_tool(tmp_path: Path) -> None:
    registry = VisualRegistry()
    artifact_store = AgentArtifactStore(tmp_path / "agent_artifacts")
    runtime = build_runtime_with_llm_selected_visual_tool(
        registry,
        EventBus(),
        artifact_store,
        tool_name="create_relationship_visual",
        arguments={"topic": "画一张我们给对方买礼物的漫画", "style": "modern_comic", "size": "1024x1024"},
        final_text="单张漫画已生成。",
    )

    final = await runtime.run_final(
        {"input": "画一张我们给对方买礼物的漫画", "run_id": "visual_run"},
        {"summary_id": "fixture"},
        messages=[{"role": "user", "content": "画一张我们给对方买礼物的漫画"}],
    )

    assert registry.calls[0]["name"] == "create_relationship_visual"
    assert registry.calls[0]["kwargs"]["topic"] == "画一张我们给对方买礼物的漫画"
    assert registry.calls[0]["kwargs"]["style"] == "modern_comic"
    assert registry.calls[0]["kwargs"]["size"] == "1024x1024"
    assert callable(registry.calls[0]["kwargs"]["_progress"])
    assert final["answer"] == "图片生成好了，放工作区了。"
    assert final["artifacts"][0]["artifact_type"] == "image"
    assert final["images"][0]["image_url"] == "/api/agent/images/visual.png"
    assert final["tools_used"] == ["create_relationship_visual", "search_chat_history", "build_visual_plan", "generate_image"]
    outputs = {item["type"]: item["content"] for item in final["intermediate_outputs"]}
    assert "visual topic query" in outputs["rag_queries"]["queries"]
    assert outputs["image_prompt"] == "Create a generic relationship visual from recorded process output."
    message_outputs = {item["type"]: item["content"] for item in final["messages"][-1]["intermediate_outputs"]}
    assert message_outputs["image_prompt"] == "Create a generic relationship visual from recorded process output."
    next_task = build_agent_task_from_messages(
        [
            *final["messages"],
            {"role": "user", "content": "你刚才生成图片的提示词是什么？"},
        ]
    )
    assert "Create a generic relationship visual from recorded process output." in next_task
    assert "visual topic query" in next_task
    assert any(item["type"] == "artifact" and item["artifact_type"] == "image" for item in final["activity"])
    progress_steps = [item for item in final["activity"] if item["type"] == "progress"]
    assert {item.get("step_id") for item in progress_steps} >= {"rag", "storyboard", "image_api"}
    assert any(item.get("provider") == "autocode" and item.get("model") == "gpt-image-2" for item in progress_steps)
    assert all("elapsed_seconds" in item for item in final["activity"] if item["type"] in {"thinking", "tool_call", "tool_result", "artifact"})
    assert not [item for item in final["activity"] if item.get("status") == "running"]


@pytest.mark.asyncio
async def test_llm_selected_visual_failure_returns_failed_final_instead_of_empty_success(tmp_path: Path) -> None:
    registry = VisualRegistry(fail_visual=True)
    artifact_store = AgentArtifactStore(tmp_path / "agent_artifacts")
    runtime = build_runtime_with_llm_selected_visual_tool(
        registry,
        EventBus(),
        artifact_store,
        tool_name="create_relationship_visual",
        arguments={"topic": "画一张我们给对方买礼物的漫画", "style": "modern_comic", "size": "1024x1024"},
        final_text="不会到达这里。",
    )

    final = await runtime.run_final(
        {"input": "画一张我们给对方买礼物的漫画", "run_id": "visual_failure_run"},
        {"summary_id": "fixture"},
        messages=[{"role": "user", "content": "画一张我们给对方买礼物的漫画"}],
    )

    assert final["status"] == "failed"
    assert final["source"] == "v2_fallback"
    assert final["answer"] == "Agent 运行失败，原因放工作区了。"
    assert final["error"] == "image provider timed out"
    assert final["workspace_answer"] == "image provider timed out"
    assert final["artifacts"] == []
    assert final["activity"][-1]["type"] == "error"
    assert final["activity"][-1]["error"] == "image provider timed out"
    assert not [item for item in final["activity"] if item.get("status") == "running"]


@pytest.mark.asyncio
async def test_comic_book_request_uses_llm_selected_comic_book_tool(tmp_path: Path) -> None:
    registry = VisualRegistry()
    artifact_store = AgentArtifactStore(tmp_path / "agent_artifacts")
    runtime = build_runtime_with_llm_selected_visual_tool(
        registry,
        EventBus(),
        artifact_store,
        tool_name="create_relationship_comic_book",
        arguments={"topic": "做一本两页我们冷淡后修复的漫画书", "pages": 2, "style": "modern_comic", "size": "1024x1024"},
        final_text="漫画书已生成。",
    )

    final = await runtime.run_final(
        {"input": "做一本两页我们冷淡后修复的漫画书", "run_id": "forced_comic_book"},
        {"summary_id": "fixture"},
        messages=[{"role": "user", "content": "做一本两页我们冷淡后修复的漫画书"}],
    )

    assert registry.calls[0]["name"] == "create_relationship_comic_book"
    assert registry.calls[0]["kwargs"]["pages"] == 2
    assert final["answer"] == "漫画书已生成，放工作区了。"
    assert final["artifacts"][0]["artifact_type"] == "comic_book"
    assert final["artifacts"][0]["pages"][0]["image_url"] == "/api/agent/images/page1.png"
    assert "create_relationship_comic_book" in final["tools_used"]
    assert final["intermediate_outputs"] == []
    assert any(item["type"] == "artifact" and item["artifact_type"] == "comic_book" for item in final["activity"])


@pytest.mark.asyncio
async def test_run_final_returns_schema_and_compat_fields(tmp_path: Path) -> None:
    registry = StubRegistry()
    artifact_store = AgentArtifactStore(tmp_path / "agent_artifacts")
    runtime = build_runtime_with_final_executor(registry, EventBus(), artifact_store)

    final = await runtime.run_final(
        {"input": "画冷淡趋势图", "run_id": "final_run"},
        {"summary_id": "fixture"},
        messages=[{"role": "user", "content": "画冷淡趋势图"}],
    )

    assert final["schema_version"] == "agent_final_response.v1"
    assert final["run_id"] == "final_run"
    assert final["source"] == "v2"
    assert final["answer"] == "好的，图和上下文放工作区了。"
    assert final["workspace_answer"] == "这里是最终分析。"
    assert final["messages"][-1]["role"] == "assistant"
    assert [artifact["artifact_type"] for artifact in final["artifacts"]] == ["chart", "evidence_list"]
    assert final["charts"][0]["title"] == "冷淡趋势"
    assert final["evidence"][0]["chunk_id"] == "chunk1"
    assert final["evidence_summary"]["matched_chunks"] == 1
    assert final["tools_used"] == ["draw_line_chart", "search_chat_history"]
    activity_types = [item["type"] for item in final["activity"]]
    assert activity_types.count("tool_result") == 2
    assert activity_types.count("artifact") == 2
    assert final["activity"][0]["type"] == "thinking"
    assert any(item.get("tool") == "draw_line_chart" for item in final["activity"])
    assert "私密聊天内容" not in repr(final["activity"])
    assert artifact_store.list(run_id="final_run", limit=10)


@pytest.mark.asyncio
async def test_run_events_persists_comic_book_artifact_pages(tmp_path: Path) -> None:
    registry = StubRegistry()
    artifact_store = AgentArtifactStore(tmp_path / "agent_artifacts")
    runtime = build_runtime_with_comic_executor(registry, EventBus(), artifact_store)

    emitted = [
        item
        async for item in runtime.run_events(
            {"input": "做一本关系漫画书", "run_id": "comic_run"},
            {"summary_id": "fixture"},
        )
    ]

    artifact_event = next(item for item in emitted if item.get("event") == "artifact.created")
    artifact_id = artifact_event["artifact"]["artifact_id"]
    stored = artifact_store.read(artifact_id)
    tool_result = next(
        item["message"]
        for item in emitted
        if item.get("message", {}).get("type") == "tool_result"
    )

    assert artifact_event["artifact"]["artifact_type"] == "comic_book"
    assert stored["run_id"] == "comic_run"
    assert stored["tool_name"] == "create_relationship_comic_book"
    assert stored["content"]["page_count"] == 2
    assert stored["pages"][0]["image_url"] == "/api/agent/images/page1.png"
    assert tool_result["content"]["artifacts"] == [
        {
            "artifact_id": artifact_id,
            "artifact_type": "comic_book",
            "title": "关系里的距离与修复",
            "status": "completed",
        }
    ]


@pytest.mark.asyncio
async def test_run_events_persists_failed_comic_book_artifact_pages(tmp_path: Path) -> None:
    registry = StubRegistry()
    artifact_store = AgentArtifactStore(tmp_path / "agent_artifacts")
    runtime = build_runtime_with_failed_comic_executor(registry, EventBus(), artifact_store)

    emitted = [
        item
        async for item in runtime.run_events(
            {"input": "做一本关系漫画书", "run_id": "failed_comic_run"},
            {"summary_id": "fixture"},
        )
    ]

    artifact_event = next(item for item in emitted if item.get("event") == "artifact.created")
    stored = artifact_store.read(artifact_event["artifact"]["artifact_id"])

    assert artifact_event["artifact"]["artifact_type"] == "comic_book"
    assert artifact_event["artifact"]["status"] == "failed"
    assert stored["status"] == "failed"
    assert stored["pages"][0]["status"] == "failed"
    assert stored["pages"][0]["error"] == "page 1 failed"


@pytest.mark.asyncio
async def test_run_events_persists_slide_deck_artifact_pages(tmp_path: Path) -> None:
    registry = StubRegistry()
    artifact_store = AgentArtifactStore(tmp_path / "agent_artifacts")
    runtime = build_runtime_with_slide_deck_executor(registry, EventBus(), artifact_store)

    emitted = [
        item
        async for item in runtime.run_events(
            {"input": "做一个关系复盘 PPT", "run_id": "slide_run"},
            {"summary_id": "fixture"},
        )
    ]

    artifact_event = next(item for item in emitted if item.get("event") == "artifact.created")
    stored = artifact_store.read(artifact_event["artifact"]["artifact_id"])

    assert artifact_event["artifact"]["artifact_type"] == "slide_deck"
    assert stored["run_id"] == "slide_run"
    assert stored["tool_name"] == "create_relationship_slide_deck"
    assert stored["pages"][0]["metadata"]["bullets"] == ["只基于脱敏证据。"]


@pytest.mark.asyncio
async def test_run_events_passes_bounded_cost_limits_to_executor() -> None:
    captured: dict[str, Any] = {}

    def executor_factory(
        client: Any,
        registry: StubRegistry,
        max_iterations: int,
        max_tool_calls: int,
        max_images_per_run: int,
    ) -> StubExecutor:
        captured.update(
            {
                "max_iterations": max_iterations,
                "max_tool_calls": max_tool_calls,
                "max_images_per_run": max_images_per_run,
            }
        )
        return StubExecutor(client, registry, max_iterations)

    runtime = AgentRuntime(
        tool_registry_builder=lambda summary: StubRegistry(),
        agent_raw_output_dir=lambda: Path("/tmp/unused"),
        event_bus=EventBus(),
        max_iterations=10,
        max_tool_calls=8,
        max_images_per_run=1,
        llm_client_factory=lambda payload: object(),
        executor_factory=executor_factory,
    )

    emitted = [
        item
        async for item in runtime.run_events(
            {
                "input": "查一下",
                "max_iterations": 99,
                "max_tool_calls": 3,
                "max_images_per_run": 9,
            },
            {"summary_id": "fixture"},
        )
    ]

    assert emitted[-1]["event"] == "agent.run.end"
    assert captured == {
        "max_iterations": 10,
        "max_tool_calls": 3,
        "max_images_per_run": 1,
    }
