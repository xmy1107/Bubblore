"""Factory helpers for building Agent tool registries."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from wechat_relationship_ai.agent.tool_registry import ToolRegistry
from wechat_relationship_ai.agent.tools.chart import BarChartTool, LineChartTool, RecordsChartTool
from wechat_relationship_ai.agent.tools.image_generation import ImageGenerationTool
from wechat_relationship_ai.agent.tools.pk import PkSimulationTool
from wechat_relationship_ai.agent.tools.relationship_comic_book import RelationshipComicBookTool
from wechat_relationship_ai.agent.tools.relationship_slide_deck import RelationshipSlideDeckTool
from wechat_relationship_ai.agent.tools.relationship_visual import RelationshipVisualTool
from wechat_relationship_ai.agent.tools.search import RAGSearchTool, SessionSearchTool
from wechat_relationship_ai.agent.tools.statistics import ComparisonTool, StatisticsTool
from wechat_relationship_ai.services.object_paths import object_path
from wechat_relationship_ai.services.raw_text_context_service import RawTextContextLoader


DEFAULT_VECTOR_INDEX_PATH = object_path("vector_index", "data/derived/rag/vector_index.jsonl")


def build_default_tool_registry(
    summary: dict[str, Any],
    *,
    vector_index_path: Path | str | None = None,
    vector_index_loader: Callable[[], tuple[dict[str, Any], list[dict[str, Any]], str, Any]] | None = None,
    rag_search_service: Any | None = None,
    storage_query: Callable[[str], str] | None = None,
    raw_text_context_loader: RawTextContextLoader | None = None,
    image_generation_service: Any | None = None,
) -> ToolRegistry:
    """Build the default local tool registry for the relationship Agent.

    The registry is intentionally local-first: tools execute Python functions
    directly inside the FastAPI process and can later be wrapped by an MCP
    adapter if cross-process reuse becomes useful.

    Args:
        summary: Loaded analysis summary.
        vector_index_path: Optional vector index path for RAG search.
        vector_index_loader: Optional Store-backed vector index loader.
        rag_search_service: Optional search service for hybrid vector/keyword retrieval.
        storage_query: Optional query normalizer for redacted storage text.
        raw_text_context_loader: Optional authorized local raw text context enricher.

    Returns:
        ToolRegistry with all default tools registered.
    """
    index_path = Path(vector_index_path or DEFAULT_VECTOR_INDEX_PATH)
    registry = ToolRegistry()
    registry.register(LineChartTool(summary))
    registry.register(BarChartTool(summary))
    registry.register(RecordsChartTool())
    registry.register(
        RAGSearchTool(
            summary,
            index_path=index_path,
            vector_index_loader=vector_index_loader,
            rag_search_service=rag_search_service,
            storage_query=storage_query,
            raw_text_context_loader=raw_text_context_loader,
        )
    )
    registry.register(SessionSearchTool(summary))
    registry.register(StatisticsTool(summary))
    registry.register(ComparisonTool(summary))
    registry.register(
        RelationshipVisualTool(
            summary,
            vector_index_path=index_path,
            vector_index_loader=vector_index_loader,
            rag_search_service=rag_search_service,
            storage_query=storage_query,
            raw_text_context_loader=raw_text_context_loader,
            image_generation_service=image_generation_service,
        )
    )
    registry.register(
        RelationshipComicBookTool(
            summary,
            vector_index_path=index_path,
            vector_index_loader=vector_index_loader,
            rag_search_service=rag_search_service,
            storage_query=storage_query,
            raw_text_context_loader=raw_text_context_loader,
            image_generation_service=image_generation_service,
        )
    )
    registry.register(
        RelationshipSlideDeckTool(
            summary,
            vector_index_path=index_path,
            vector_index_loader=vector_index_loader,
            rag_search_service=rag_search_service,
            storage_query=storage_query,
            raw_text_context_loader=raw_text_context_loader,
        )
    )
    registry.register(ImageGenerationTool(image_generation_service))
    registry.register(
        PkSimulationTool(
            summary,
            vector_index_loader=vector_index_loader,
            rag_search_service=rag_search_service,
            storage_query=storage_query,
            raw_text_context_loader=raw_text_context_loader,
        )
    )
    return registry
