"""
Unit tests for Agent tools.

Tests the base tool infrastructure and specific tool implementations.
"""

import pytest

from wechat_relationship_ai.agent.factory import build_default_tool_registry
from wechat_relationship_ai.agent.tools.chart import RecordsChartTool
from wechat_relationship_ai.agent.tools.base import (
    BaseTool,
    ToolParameter,
    ToolResult,
)
from wechat_relationship_ai.agent.tools.pk import PkSimulationTool
from wechat_relationship_ai.agent.tools.relationship_comic_book import RelationshipComicBookTool
from wechat_relationship_ai.agent.tools.relationship_slide_deck import RelationshipSlideDeckTool
from wechat_relationship_ai.agent.tools.relationship_visual import RelationshipVisualTool
from wechat_relationship_ai.agent.tools.search import RAGSearchTool
from wechat_relationship_ai.agent.tool_registry import (
    ToolRegistry,
    ToolRegistryError,
)


# Mock tool for testing
class MockTool(BaseTool):
    """A simple mock tool for testing."""

    @property
    def name(self) -> str:
        return "mock_tool"

    @property
    def description(self) -> str:
        return "A mock tool for testing"

    def get_parameters(self) -> dict[str, ToolParameter]:
        return {
            "input": ToolParameter(
                type="string",
                description="Test input",
                required=True,
            ),
            "count": ToolParameter(
                type="integer",
                description="Optional count",
                required=False,
            ),
        }

    async def execute(self, input: str, count: int = 1) -> ToolResult:
        if input == "error":
            raise ValueError("Intentional error")
        return ToolResult(
            success=True,
            data={"output": input * count},
            metadata={"tool": self.name},
        )


class TestToolParameter:
    """Test ToolParameter model."""

    def test_create_basic_parameter(self):
        param = ToolParameter(
            type="string",
            description="Test parameter",
        )
        assert param.type == "string"
        assert param.description == "Test parameter"
        assert param.required is True
        assert param.enum is None

    def test_create_parameter_with_enum(self):
        param = ToolParameter(
            type="string",
            description="Test parameter",
            enum=["option1", "option2"],
            required=False,
        )
        assert param.enum == ["option1", "option2"]
        assert param.required is False


class TestToolResult:
    """Test ToolResult model."""

    def test_create_success_result(self):
        result = ToolResult(
            success=True,
            data={"key": "value"},
            metadata={"tool": "test"},
        )
        assert result.success is True
        assert result.data == {"key": "value"}
        assert result.error is None
        assert result.metadata == {"tool": "test"}

    def test_create_error_result(self):
        result = ToolResult(
            success=False,
            error="Something went wrong",
        )
        assert result.success is False
        assert result.data is None
        assert result.error == "Something went wrong"


class TestBaseTool:
    """Test BaseTool abstract class."""

    @pytest.mark.asyncio
    async def test_mock_tool_execution(self):
        tool = MockTool()
        result = await tool.execute(input="test", count=3)

        assert result.success is True
        assert result.data == {"output": "testtesttest"}
        assert result.error is None

    @pytest.mark.asyncio
    async def test_mock_tool_error_handling(self):
        tool = MockTool()

        # The tool raises an error, which should propagate
        with pytest.raises(ValueError, match="Intentional error"):
            await tool.execute(input="error")

    def test_to_openai_function_schema(self):
        tool = MockTool()
        schema = tool.to_openai_function_schema()

        assert schema["type"] == "function"
        assert schema["function"]["name"] == "mock_tool"
        assert schema["function"]["description"] == "A mock tool for testing"
        assert "parameters" in schema["function"]
        assert "input" in schema["function"]["parameters"]["properties"]
        assert "count" in schema["function"]["parameters"]["properties"]
        assert schema["function"]["parameters"]["required"] == ["input"]

    def test_to_anthropic_tool_schema(self):
        tool = MockTool()
        schema = tool.to_anthropic_tool_schema()

        assert schema["name"] == "mock_tool"
        assert schema["description"] == "A mock tool for testing"
        assert "input_schema" in schema
        assert "input" in schema["input_schema"]["properties"]
        assert schema["input_schema"]["required"] == ["input"]


class TestToolRegistry:
    """Test ToolRegistry."""

    def test_register_tool(self):
        registry = ToolRegistry()
        tool = MockTool()

        registry.register(tool)

        assert len(registry) == 1
        assert registry.has("mock_tool")
        assert registry.get("mock_tool") is tool

    def test_register_duplicate_tool(self):
        registry = ToolRegistry()
        tool1 = MockTool()
        tool2 = MockTool()

        registry.register(tool1)

        with pytest.raises(ToolRegistryError, match="already registered"):
            registry.register(tool2)

    def test_register_invalid_tool(self):
        registry = ToolRegistry()

        with pytest.raises(ToolRegistryError, match="must be an instance"):
            registry.register("not a tool")  # type: ignore

    def test_unregister_tool(self):
        registry = ToolRegistry()
        tool = MockTool()

        registry.register(tool)
        assert registry.has("mock_tool")

        registry.unregister("mock_tool")
        assert not registry.has("mock_tool")

    def test_unregister_nonexistent_tool(self):
        registry = ToolRegistry()

        with pytest.raises(ToolRegistryError, match="not found"):
            registry.unregister("nonexistent")

    def test_list_tools(self):
        registry = ToolRegistry()
        tool = MockTool()

        registry.register(tool)

        tools = registry.list_tools()
        assert len(tools) == 1
        assert tools[0] is tool

    def test_list_tool_names(self):
        registry = ToolRegistry()
        tool = MockTool()

        registry.register(tool)

        names = registry.list_tool_names()
        assert names == ["mock_tool"]

    def test_to_openai_function_schemas(self):
        registry = ToolRegistry()
        tool = MockTool()

        registry.register(tool)

        schemas = registry.to_openai_function_schemas()
        assert len(schemas) == 1
        assert schemas[0]["function"]["name"] == "mock_tool"

    def test_to_anthropic_tool_schemas(self):
        registry = ToolRegistry()
        tool = MockTool()

        registry.register(tool)

        schemas = registry.to_anthropic_tool_schemas()
        assert len(schemas) == 1
        assert schemas[0]["name"] == "mock_tool"

    @pytest.mark.asyncio
    async def test_execute_tool(self):
        registry = ToolRegistry()
        tool = MockTool()
        registry.register(tool)

        result = await registry.execute("mock_tool", input="test", count=2)

        assert result.success is True
        assert result.data == {"output": "testtest"}

    @pytest.mark.asyncio
    async def test_execute_nonexistent_tool(self):
        registry = ToolRegistry()

        result = await registry.execute("nonexistent", input="test")

        assert result.success is False
        assert "not found" in result.error

    @pytest.mark.asyncio
    async def test_execute_tool_with_error(self):
        registry = ToolRegistry()
        tool = MockTool()
        registry.register(tool)

        result = await registry.execute("mock_tool", input="error")

        assert result.success is False
        assert "Tool execution failed" in result.error

    @pytest.mark.asyncio
    async def test_execute_multiple_parallel(self):
        registry = ToolRegistry()
        tool = MockTool()
        registry.register(tool)

        calls = [
            {"name": "mock_tool", "parameters": {"input": "a", "count": 1}},
            {"name": "mock_tool", "parameters": {"input": "b", "count": 2}},
        ]

        results = await registry.execute_multiple(calls, parallel=True)

        assert len(results) == 2
        assert results[0].success is True
        assert results[0].data == {"output": "a"}
        assert results[1].success is True
        assert results[1].data == {"output": "bb"}

    @pytest.mark.asyncio
    async def test_execute_multiple_sequential(self):
        registry = ToolRegistry()
        tool = MockTool()
        registry.register(tool)

        calls = [
            {"name": "mock_tool", "parameters": {"input": "x", "count": 1}},
            {"name": "mock_tool", "parameters": {"input": "y", "count": 3}},
        ]

        results = await registry.execute_multiple(calls, parallel=False)

        assert len(results) == 2
        assert results[0].data == {"output": "x"}
        assert results[1].data == {"output": "yyy"}

    def test_get_tool_description_summary(self):
        registry = ToolRegistry()
        tool = MockTool()
        registry.register(tool)

        summary = registry.get_tool_description_summary()

        assert "mock_tool" in summary
        assert "A mock tool for testing" in summary
        assert "input: string" in summary

    def test_contains_operator(self):
        registry = ToolRegistry()
        tool = MockTool()
        registry.register(tool)

        assert "mock_tool" in registry
        assert "other_tool" not in registry

    def test_repr(self):
        registry = ToolRegistry()
        tool = MockTool()
        registry.register(tool)

        repr_str = repr(registry)
        assert "ToolRegistry" in repr_str
        assert "1 tools" in repr_str
        assert "mock_tool" in repr_str


class StubRagSearchService:
    def __init__(self):
        self.calls = []

    def query_hybrid_vector_index(self, meta, chunks, query, **kwargs):
        self.calls.append(
            {
                "meta": meta,
                "chunks": chunks,
                "query": query,
                "kwargs": kwargs,
            }
        )
        return {
            "results": [
                {
                    "score": 0.9,
                    "chunk_id": "chunk1",
                    "chunk_type": "message_window",
                    "session_id": 1,
                    "start_time": "2025-01-01T10:00:00",
                    "end_time": "2025-01-01T10:05:00",
                    "message_ids": ["localId:1"],
                    "text": "[USER_A]: redacted snippet",
                    "metadata": {"source": "fixture"},
                }
            ],
            "meta": {"retrieval_mode": "fixture"},
        }


class StubImageGenerationService:
    def __init__(self):
        self.payloads = []

    def generate(self, payload):
        self.payloads.append(dict(payload))
        return {
            "provider": "stub",
            "model": "stub-image",
            "prompt": payload["prompt"],
            "size": payload.get("size") or "1024x1024",
            "image_path": "tmp/generated_images/stub.png",
            "image_url": "/api/agent/images/stub.png",
            "source": "test",
        }


class TestRecordsChartTool:
    @pytest.mark.asyncio
    async def test_builds_line_chart_from_model_extracted_records(self):
        tool = RecordsChartTool()

        result = await tool.execute(
            records=[
                {"date": "2026-01-01", "amount": "520", "evidence_refs": ["chunk:1"]},
                {"date": "2026-01-18", "amount": 80, "evidence_refs": ["chunk:2"]},
                {"date": "2026-02-01", "amount": "888.88", "text": "private raw text"},
            ],
            x_field="date",
            y_field="amount",
            title="转账金额趋势",
            kind="line",
            aggregation="sum",
            bucket="month",
            value_label="金额",
        )

        assert result.success is True
        assert result.data["kind"] == "line"
        assert result.data["title"] == "转账金额趋势"
        assert result.data["points"] == [
            {"x": "2026-01", "value": 600.0, "record_count": 2, "evidence_refs": ["chunk:1", "chunk:2"]},
            {"x": "2026-02", "value": 888.88, "record_count": 1, "evidence_refs": []},
        ]
        assert result.data["stats"]["total"] == 1488.88
        assert "private raw text" not in repr(result.data)

    @pytest.mark.asyncio
    async def test_builds_series_chart_from_records(self):
        tool = RecordsChartTool()

        result = await tool.execute(
            records=[
                {"date": "2026-01-01", "amount": 100, "direction": "我给对方"},
                {"date": "2026-01-02", "amount": 50, "direction": "对方给我"},
                {"date": "2026-01-03", "amount": 20, "direction": "我给对方"},
            ],
            x_field="date",
            y_field="amount",
            series_field="direction",
            aggregation="sum",
            bucket="month",
        )

        assert result.success is True
        assert result.data["kind"] == "multi_line"
        assert {series["label"] for series in result.data["series"]} == {"我给对方", "对方给我"}
        assert result.metadata["series_count"] == 2


class FailingImageGenerationService:
    def generate(self, payload):
        raise RuntimeError("image provider unavailable")


def raw_text_context_loader(results):
    enriched = []
    for item in results:
        copy = dict(item)
        copy["raw_text_context"] = "[2026-01-01T10:00:00] USER_A: synthetic raw context"
        enriched.append(copy)
    return enriched, {
        "raw_text_context_authorized": True,
        "raw_text_context_count": len(enriched),
        "raw_text_context_message_count": len(enriched),
    }


class TestRAGSearchTool:
    @pytest.mark.asyncio
    async def test_uses_injected_service_and_storage_query(self):
        service = StubRagSearchService()
        tool = RAGSearchTool(
            {"sessions": []},
            vector_index_loader=lambda: (
                {"embedding_model": "hashing"},
                [{"chunk_id": "chunk1"}],
                "hashing",
                None,
            ),
            rag_search_service=service,
            storage_query=lambda query: f"storage:{query}",
        )

        result = await tool.execute("marriage", top_k=7)

        assert result.success is True
        assert result.data["query"] == "marriage"
        assert result.data["count"] == 1
        assert result.data["index_meta"] == {"retrieval_mode": "fixture"}
        assert service.calls == [
            {
                "meta": {"embedding_model": "hashing"},
                "chunks": [{"chunk_id": "chunk1"}],
                "query": "storage:marriage",
                "kwargs": {
                    "model_name": "hashing",
                    "model": None,
                    "limit": 7,
                    "summary": {"sessions": []},
                },
            }
        ]

    @pytest.mark.asyncio
    async def test_fallback_missing_index_keeps_failure_semantics(self, tmp_path):
        tool = RAGSearchTool({}, index_path=tmp_path / "missing.jsonl")

        result = await tool.execute("marriage")

        assert result.success is False
        assert "missing.jsonl" in str(result.error)

    @pytest.mark.asyncio
    async def test_authorized_raw_text_context_is_returned_with_results(self):
        service = StubRagSearchService()
        tool = RAGSearchTool(
            {"sessions": []},
            vector_index_loader=lambda: (
                {"embedding_model": "hashing"},
                [{"chunk_id": "chunk1"}],
                "hashing",
                None,
            ),
            rag_search_service=service,
            raw_text_context_loader=raw_text_context_loader,
        )

        result = await tool.execute("relationship detail")

        assert result.success is True
        assert result.data["results"][0]["raw_text_context"] == "[2026-01-01T10:00:00] USER_A: synthetic raw context"
        assert result.data["index_meta"]["raw_text_context_authorized"] is True
        assert result.data["index_meta"]["raw_text_context_count"] == 1
        assert result.data["safety"]["raw_data_access"] is True


class TestRelationshipVisualTool:
    @pytest.mark.asyncio
    async def test_generates_safe_visual_artifacts_from_retrieved_evidence(self):
        service = StubRagSearchService()
        image_service = StubImageGenerationService()
        tool = RelationshipVisualTool(
            {"sessions": []},
            vector_index_loader=lambda: (
                {"embedding_model": "hashing"},
                [{"chunk_id": "chunk1"}],
                "hashing",
                None,
            ),
            rag_search_service=service,
            storage_query=lambda query: f"storage:{query}",
            image_generation_service=image_service,
        )

        result = await tool.execute("relationship visual request", style="modern_comic", size="1024x1024")

        assert result.success is True
        assert result.data["image"]["image_url"] == "/api/agent/images/stub.png"
        assert result.data["image_plan"]["mode"] == "relationship_visual"
        assert [item["type"] for item in result.data["intermediate_outputs"]] == [
            "rag_queries",
            "rag_evidence_summary",
            "visual_plan",
            "image_prompt",
            "image_generation_summary",
        ]
        outputs = {item["type"]: item["content"] for item in result.data["intermediate_outputs"]}
        assert outputs["rag_queries"]["queries"] == ["relationship visual request"]
        assert image_service.payloads[0]["prompt"].endswith(outputs["image_prompt"])
        assert result.data["evidence_summary"]["matched_sessions"] == 1
        assert result.data["rag_meta"] == {"retrieval_mode": "fixture"}
        assert [artifact["artifact_type"] for artifact in result.data["artifacts"]] == ["image", "evidence_list"]
        assert result.data["artifacts"][0]["content"]["image_url"] == "/api/agent/images/stub.png"
        assert result.data["safety"] == {
            "raw_data_access": False,
            "cloud_api_used": True,
            "relationship_evidence_used": True,
        }
        assert service.calls[0]["query"] == "storage:relationship visual request"
        assert "relationship visual" in image_service.payloads[0]["prompt"]
        assert "young adult man from southern China" in image_service.payloads[0]["prompt"]
        assert "young adult woman from southern China" in image_service.payloads[0]["prompt"]
        assert "[USER_A]: redacted snippet" in image_service.payloads[0]["prompt"]
        assert "Visual evidence cues:" in image_service.payloads[0]["prompt"]
        assert "Use the evidence cues as the primary source" in image_service.payloads[0]["prompt"]

    @pytest.mark.asyncio
    async def test_uses_model_supplied_search_queries_and_evidence_context(self):
        service = StubRagSearchService()
        image_service = StubImageGenerationService()
        tool = RelationshipVisualTool(
            {"sessions": []},
            vector_index_loader=lambda: (
                {"embedding_model": "hashing"},
                [{"chunk_id": "chunk1"}],
                "hashing",
                None,
            ),
            rag_search_service=service,
            storage_query=lambda query: f"storage:{query}",
            image_generation_service=image_service,
        )

        result = await tool.execute(
            "relationship memory visual",
            evidence_context="Merged evidence: one participant shared a concrete plan and the other responded warmly.",
            search_queries=["search query 1", "search query 2", "search query 3"],
        )

        assert result.success is True
        assert [call["query"] for call in service.calls] == [
            "storage:search query 1",
            "storage:search query 2",
            "storage:search query 3",
        ]
        assert result.data["rag_meta"]["retrieval_mode"] == "multi_query_hybrid_vector_keyword"
        assert result.data["rag_meta"]["query_count"] == 3
        assert result.data["intermediate_outputs"][0]["content"]["queries"] == [
            "search query 1",
            "search query 2",
            "search query 3",
        ]
        assert "[USER_A]: redacted snippet" in image_service.payloads[0]["prompt"]
        assert "Merged evidence: one participant shared a concrete plan" not in image_service.payloads[0]["prompt"]
        assert "search query 1" not in image_service.payloads[0]["prompt"]
        assert "Visual evidence cues:" in image_service.payloads[0]["prompt"]

    @pytest.mark.asyncio
    async def test_image_prompt_uses_authorized_raw_text_context_when_available(self):
        service = StubRagSearchService()
        image_service = StubImageGenerationService()
        tool = RelationshipVisualTool(
            {"sessions": []},
            vector_index_loader=lambda: (
                {"embedding_model": "hashing"},
                [{"chunk_id": "chunk1"}],
                "hashing",
                None,
            ),
            rag_search_service=service,
            raw_text_context_loader=raw_text_context_loader,
            image_generation_service=image_service,
        )

        result = await tool.execute("relationship visual request")

        assert result.success is True
        assert result.data["safety"]["raw_data_access"] is True
        assert result.data["rag_meta"]["raw_text_context_count"] == 1
        assert "synthetic raw context" in image_service.payloads[0]["prompt"]

    @pytest.mark.asyncio
    async def test_queries_even_when_model_provides_evidence_context_if_rag_available(self):
        service = StubRagSearchService()
        image_service = StubImageGenerationService()
        tool = RelationshipVisualTool(
            {"sessions": []},
            vector_index_loader=lambda: (
                {"embedding_model": "hashing"},
                [{"chunk_id": "chunk1"}],
                "hashing",
                None,
            ),
            rag_search_service=service,
            storage_query=lambda query: f"storage:{query}",
            image_generation_service=image_service,
        )

        result = await tool.execute(
            "relationship visual request",
            evidence_context="Merged evidence: concrete details selected from prior searches.",
        )

        assert result.success is True
        assert service.calls[0]["query"] == "storage:relationship visual request"
        assert result.data["rag_meta"] == {"retrieval_mode": "fixture"}
        assert result.data["tools_used"] == ["search_chat_history", "build_visual_plan", "generate_image"]
        assert result.data["safety"]["relationship_evidence_used"] is True
        assert [item["type"] for item in result.data["intermediate_outputs"]] == [
            "rag_queries",
            "rag_evidence_summary",
            "visual_plan",
            "image_prompt",
            "image_generation_summary",
        ]
        assert "[USER_A]: redacted snippet" in image_service.payloads[0]["prompt"]
        assert "Merged evidence: concrete details selected from prior searches." not in image_service.payloads[0]["prompt"]
        assert "Use the evidence cues as the primary source" in image_service.payloads[0]["prompt"]

    @pytest.mark.asyncio
    async def test_uses_provided_evidence_context_only_when_rag_unavailable(self, tmp_path):
        image_service = StubImageGenerationService()
        tool = RelationshipVisualTool(
            {"sessions": []},
            vector_index_path=tmp_path / "missing.jsonl",
            storage_query=lambda query: query,
            image_generation_service=image_service,
        )

        result = await tool.execute(
            "relationship visual request",
            evidence_context="Merged evidence: concrete details selected from prior searches.",
        )

        assert result.success is True
        assert result.data["rag_meta"] == {"retrieval_mode": "provided_evidence_context"}
        assert result.data["tools_used"] == ["build_visual_plan", "generate_image"]
        assert "Merged evidence: concrete details selected from prior searches." in image_service.payloads[0]["prompt"]
        assert "Use the evidence cues as the primary source" in image_service.payloads[0]["prompt"]

    @pytest.mark.asyncio
    async def test_strips_meta_chat_text_instruction_from_image_prompt(self, tmp_path):
        image_service = StubImageGenerationService()
        tool = RelationshipVisualTool(
            {"sessions": []},
            vector_index_path=tmp_path / "missing.jsonl",
            storage_query=lambda query: query,
            image_generation_service=image_service,
        )

        result = await tool.execute(
            "relationship visual request",
            visual_prompt="two people in a quiet room, 不要出现原始聊天文字，soft evening light",
            evidence_context="主要参考检索到的高冲突会话。画面不要出现原始聊天文字。关键情绪：双方都想被理解。",
        )

        assert result.success is True
        prompt = image_service.payloads[0]["prompt"]
        assert "two people in a quiet room" in prompt
        assert "soft evening light" in prompt
        assert "关键情绪" in prompt
        assert "不要出现" not in prompt
        assert "原始聊天文字" not in prompt

    @pytest.mark.asyncio
    async def test_runs_without_configured_rag_index(self, tmp_path):
        image_service = StubImageGenerationService()
        tool = RelationshipVisualTool(
            {"sessions": []},
            vector_index_path=tmp_path / "missing.jsonl",
            storage_query=lambda query: query,
            image_generation_service=image_service,
        )

        result = await tool.execute("关系修复海报")

        assert result.success is True
        assert result.data["evidence"] == []
        assert result.data["rag_meta"]["retrieval_mode"] == "skipped"
        assert [artifact["artifact_type"] for artifact in result.data["artifacts"]] == ["image"]

    @pytest.mark.asyncio
    async def test_default_relationship_visual_is_not_comic(self, tmp_path):
        image_service = StubImageGenerationService()
        tool = RelationshipVisualTool(
            {"sessions": []},
            vector_index_path=tmp_path / "missing.jsonl",
            storage_query=lambda query: query,
            image_generation_service=image_service,
        )

        result = await tool.execute("画一张我们最近关系状态的配图")

        assert result.success is True
        prompt = image_service.payloads[0]["prompt"]
        assert "single relationship editorial illustration" in prompt
        assert "comic" not in prompt.lower()
        assert "Composition plan:" in prompt

    @pytest.mark.asyncio
    async def test_uses_model_authored_visual_prompt(self, tmp_path):
        image_service = StubImageGenerationService()
        tool = RelationshipVisualTool(
            {"sessions": []},
            vector_index_path=tmp_path / "missing.jsonl",
            storage_query=lambda query: query,
            image_generation_service=image_service,
        )

        result = await tool.execute(
            "画一张我们最近关系状态的配图",
            visual_prompt="single warm editorial illustration, two people beside a subway exit, soft rain, no text",
        )

        assert result.success is True
        assert "two people beside a subway exit" in image_service.payloads[0]["prompt"]


class TestRelationshipComicBookTool:
    @pytest.mark.asyncio
    async def test_generates_comic_book_artifact_with_pages(self):
        service = StubRagSearchService()
        image_service = StubImageGenerationService()
        tool = RelationshipComicBookTool(
            {"sessions": []},
            vector_index_loader=lambda: (
                {"embedding_model": "hashing"},
                [{"chunk_id": "chunk1"}],
                "hashing",
                None,
            ),
            rag_search_service=service,
            storage_query=lambda query: f"storage:{query}",
            image_generation_service=image_service,
        )

        result = await tool.execute("relationship comic book request", pages=3, style="modern_comic", size="1024x1024")

        assert result.success is True
        assert result.data["comic_plan"]["mode"] == "relationship_comic_book"
        assert result.data["comic_plan"]["page_count"] == 3
        assert len(result.data["comic_page_prompts"]) == 3
        assert image_service.payloads[0]["prompt"].endswith(result.data["comic_page_prompts"][0]["prompt"])
        assert any(item["type"] == "comic_page_prompts" for item in result.data["intermediate_outputs"])
        assert len(result.data["pages"]) == 3
        assert all(page["status"] == "completed" for page in result.data["pages"])
        assert result.data["pages"][0]["image_url"] == "/api/agent/images/stub.png"
        assert [artifact["artifact_type"] for artifact in result.data["artifacts"]] == ["comic_book", "evidence_list"]
        comic = result.data["artifacts"][0]
        assert comic["status"] == "completed"
        assert comic["content"]["page_count"] == 3
        assert comic["content"]["cover_image_url"] == "/api/agent/images/stub.png"
        assert len(comic["pages"]) == 3
        assert result.data["tools_used"] == ["search_chat_history", "build_comic_storyboard", "generate_image"]
        assert service.calls[0]["query"] == "storage:relationship comic book request"
        assert len(image_service.payloads) == 3
        assert "young adult man from southern China" in image_service.payloads[0]["prompt"]
        assert "young adult woman from southern China" in image_service.payloads[0]["prompt"]
        assert "[USER_A]: redacted snippet" in image_service.payloads[0]["prompt"]
        assert "relationship comic book request" not in image_service.payloads[0]["prompt"]
        assert "Visual evidence cues:" in image_service.payloads[0]["prompt"]
        assert "Use the evidence cues as the primary source" in image_service.payloads[0]["prompt"]

    @pytest.mark.asyncio
    async def test_comic_book_uses_model_authored_page_prompts(self, tmp_path):
        image_service = StubImageGenerationService()
        tool = RelationshipComicBookTool(
            {"sessions": []},
            vector_index_path=tmp_path / "missing.jsonl",
            storage_query=lambda query: query,
            image_generation_service=image_service,
        )

        result = await tool.execute(
            "做一本两页关系漫画书",
            pages=2,
            page_prompts=[
                "page one: quiet kitchen, two people standing apart, blue evening light",
                "page two: same kitchen, warmer light, one person offering tea",
            ],
        )

        assert result.success is True
        assert "quiet kitchen" in image_service.payloads[0]["prompt"]
        assert "offering tea" in image_service.payloads[1]["prompt"]
        assert result.data["comic_page_prompts"][0]["prompt"] == image_service.payloads[0]["prompt"]
        assert "quiet kitchen" in str(result.data["intermediate_outputs"])

    @pytest.mark.asyncio
    async def test_comic_page_prompts_strip_meta_chat_text_instruction(self, tmp_path):
        image_service = StubImageGenerationService()
        tool = RelationshipComicBookTool(
            {"sessions": []},
            vector_index_path=tmp_path / "missing.jsonl",
            storage_query=lambda query: query,
            image_generation_service=image_service,
        )

        result = await tool.execute(
            "做一本两页关系漫画书",
            pages=1,
            page_prompts=["quiet hallway, 两个人站在门口，不要出现聊天文字，warm light"],
        )

        assert result.success is True
        prompt = image_service.payloads[0]["prompt"]
        assert "quiet hallway" in prompt
        assert "warm light" in prompt
        assert "不要出现" not in prompt
        assert "聊天文字" not in prompt

    @pytest.mark.asyncio
    async def test_records_failed_pages_when_image_generation_fails(self):
        tool = RelationshipComicBookTool(
            {"sessions": []},
            vector_index_path="/tmp/missing-vector-index.jsonl",
            image_generation_service=FailingImageGenerationService(),
        )

        result = await tool.execute("做一本关系漫画书", pages=2)

        assert result.success is True
        assert result.error is None
        assert result.data["artifacts"][0]["artifact_type"] == "comic_book"
        assert result.data["artifacts"][0]["status"] == "failed"
        assert [page["status"] for page in result.data["pages"]] == ["failed", "failed"]
        assert result.metadata["failed_pages"] == 2


class TestRelationshipSlideDeckTool:
    @pytest.mark.asyncio
    async def test_generates_slide_deck_artifact_from_retrieved_evidence(self):
        service = StubRagSearchService()
        tool = RelationshipSlideDeckTool(
            {"sessions": []},
            vector_index_loader=lambda: (
                {"embedding_model": "hashing"},
                [{"chunk_id": "chunk1"}],
                "hashing",
                None,
            ),
            rag_search_service=service,
            storage_query=lambda query: f"storage:{query}",
        )

        result = await tool.execute("做一个冷淡后修复的PPT", slides=4, style="work_review")

        assert result.success is True
        assert result.data["slide_deck"]["artifact_type"] == "slide_deck"
        assert result.data["slide_deck"]["content"]["page_count"] == 4
        assert len(result.data["slides"]) == 4
        assert result.data["slides"][0]["metadata"]["bullets"]
        assert [artifact["artifact_type"] for artifact in result.data["artifacts"]] == ["slide_deck", "evidence_list"]
        assert result.data["tools_used"] == ["search_chat_history", "build_slide_deck"]
        assert result.data["safety"]["cloud_api_used"] is False
        assert result.data["slide_deck"]["content"]["topic"] == "[omitted]"
        assert service.calls[0]["query"] == "storage:做一个冷淡后修复的PPT"
        assert "做一个冷淡后修复的PPT" not in repr(result.data["slide_deck"])


class TestPkSimulationTool:
    @pytest.mark.asyncio
    async def test_uses_injected_evidence_service_and_omits_event(self):
        service = StubRagSearchService()
        tool = PkSimulationTool(
            {"sessions": [], "average_scores": {"coldness_score": 40}},
            vector_index_loader=lambda: (
                {"embedding_model": "hashing"},
                [{"chunk_id": "chunk1"}],
                "hashing",
                None,
            ),
            rag_search_service=service,
            storage_query=lambda query: f"storage:{query}",
        )

        result = await tool.execute("private conflict event", top_k=6)

        assert result.success is True
        assert result.data["event"] == "[omitted]"
        assert result.data["evidence_summary"]["matched_sessions"] == 1
        assert result.data["rag_meta"] == {"retrieval_mode": "fixture"}
        assert result.metadata == {
            "tool": "simulate_pk_outcome",
            "event_length": len("private conflict event"),
            "top_k": 6,
            "evidence_count": 1,
        }
        assert "private conflict event" not in repr(result.data)
        assert service.calls[0]["query"] == "storage:private conflict event"

    @pytest.mark.asyncio
    async def test_runs_without_evidence_service(self):
        tool = PkSimulationTool({"sessions": []})

        result = await tool.execute("private conflict event")

        assert result.success is True
        assert result.data["event"] == "[omitted]"
        assert result.data["evidence"] == []
        assert result.data["rag_meta"] == {"retrieval_mode": "not_configured"}


def test_default_registry_includes_pk_simulation_tool():
    registry = build_default_tool_registry({"sessions": []})

    assert "draw_chart_from_records" in registry.list_tool_names()
    assert "simulate_pk_outcome" in registry.list_tool_names()
    assert "create_relationship_visual" in registry.list_tool_names()
    assert "create_relationship_comic_book" in registry.list_tool_names()
    assert "create_relationship_slide_deck" in registry.list_tool_names()
