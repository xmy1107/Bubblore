"""
RAG (Retrieval-Augmented Generation) tool for searching chat history.

This module provides semantic search capabilities to find relevant
messages and conversations in the relationship history.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from wechat_relationship_ai.agent.tools.base import (
    BaseTool,
    ToolParameter,
    ToolResult,
)
from wechat_relationship_ai.services.object_paths import object_path
from wechat_relationship_ai.services.raw_text_context_service import RawTextContextLoader


class RAGSearchTool(BaseTool):
    """Tool for searching chat history using semantic search.

    This tool uses vector embeddings to find relevant messages
    based on semantic similarity to the query.

    Example usage by LLM:
        User: "他们有讨论过结婚吗？"
        LLM calls: search_chat_history(query="结婚 婚礼 求婚", top_k=10)
    """

    def __init__(
        self,
        summary: dict[str, Any],
        index_path: Path | str | None = None,
        *,
        vector_index_loader: Callable[[], tuple[dict[str, Any], list[dict[str, Any]], str, Any]] | None = None,
        rag_search_service: Any | None = None,
        storage_query: Callable[[str], str] | None = None,
        raw_text_context_loader: RawTextContextLoader | None = None,
    ):
        """Initialize the RAG search tool.

        Args:
            summary: The relationship summary data
            index_path: Path to vector RAG index. Defaults to the current object's vector index.
            vector_index_loader: Optional Store-backed vector index loader.
            rag_search_service: Optional service used for hybrid vector/keyword search.
            storage_query: Optional query normalizer for redacted storage text.
            raw_text_context_loader: Optional authorized local raw text context enricher.
        """
        self._summary = summary
        self._index_path = Path(index_path or object_path("vector_index", "data/derived/rag/vector_index.jsonl"))
        self._vector_index_loader = vector_index_loader
        self._rag_search_service = rag_search_service
        self._storage_query = storage_query or (lambda value: value)
        self._raw_text_context_loader = raw_text_context_loader

    @property
    def name(self) -> str:
        return "search_chat_history"

    @property
    def description(self) -> str:
        return (
            "RAG 检索工具：在脱敏聊天历史和分析片段中做混合向量/关键词检索，"
            "返回与 query 相关的证据片段、session_id、时间和匹配元数据。"
            "适合需要查历史聊天证据、回忆具体事件、验证判断、引用上下文、"
            "或在回答前补充关系事实依据的任务。"
            "需要 RAG 时，先根据用户目标生成 3-5 个互补搜索查询，"
            "分别调用本工具，再合并、筛选搜索结果后继续回答或生成产物。"
        )

    def get_parameters(self) -> dict[str, ToolParameter]:
        return {
            "query": ToolParameter(
                type="string",
                description=(
                    "单个搜索查询。需要 RAG 时应围绕用户目标生成 3-5 个互补查询，"
                    "分别覆盖事件、时间、关系状态、关键动作或用户明确提到的约束，"
                    "再合并搜索结果。"
                ),
                required=True,
            ),
            "top_k": ToolParameter(
                type="integer",
                description="返回的结果数量（1-20）",
                required=False,
            ),
        }

    async def execute(
        self,
        query: str,
        top_k: int = 5,
    ) -> ToolResult:
        """Execute the RAG search.

        Args:
            query: The search query
            top_k: Number of results to return (default: 5)

        Returns:
            ToolResult with search results or error
        """
        try:
            # Validate top_k
            if not isinstance(top_k, int) or top_k < 1 or top_k > 20:
                top_k = 5

            rag_result = self._query_index(query, top_k)
            if rag_result.get("error"):
                return ToolResult(
                    success=False,
                    error=str(rag_result["error"]),
                    metadata={"tool": self.name, "query": query, "top_k": top_k},
                )
            raw_results = rag_result.get("results", [])

            formatted_results = [
                {
                    "score": item.get("score"),
                    "chunk_id": item.get("chunk_id"),
                    "chunk_type": item.get("chunk_type"),
                    "session_id": item.get("session_id"),
                    "start_time": item.get("start_time"),
                    "end_time": item.get("end_time"),
                    "message_ids": item.get("message_ids", []),
                    "text": item.get("text"),
                    "metadata": item.get("metadata", {}),
                }
                for item in raw_results
            ]
            formatted_results, raw_context_meta = self._apply_raw_text_context(formatted_results)
            raw_context_used = bool(raw_context_meta.get("raw_text_context_count"))

            return ToolResult(
                success=True,
                data={
                    "query": query,
                    "results": formatted_results,
                    "count": len(formatted_results),
                    "index_meta": {
                        **(rag_result.get("meta", {}) if isinstance(rag_result.get("meta"), dict) else {}),
                        **raw_context_meta,
                    },
                    "safety": {
                        "raw_data_access": raw_context_used,
                        "cloud_api_used": False,
                        "relationship_evidence_used": bool(formatted_results),
                    },
                },
                metadata={
                    "tool": self.name,
                    "query": query,
                    "top_k": top_k,
                    "actual_count": len(formatted_results),
                },
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=f"Search failed: {type(e).__name__}: {e}",
                metadata={
                    "tool": self.name,
                    "query": query,
                    "exception": type(e).__name__,
                },
            )

    def _query_index(self, query: str, top_k: int) -> dict[str, Any]:
        storage_query = self._storage_query(query)
        if self._vector_index_loader is not None and self._rag_search_service is not None:
            meta, chunks, model_name, model = self._vector_index_loader()
            return self._rag_search_service.query_hybrid_vector_index(
                meta,
                chunks,
                storage_query,
                model_name=model_name,
                model=model,
                limit=top_k,
                summary=self._summary,
            )

        if not self._index_path.exists():
            return {
                "results": [],
                "meta": {},
                "error": f"向量索引不存在: {self._index_path}",
            }

        from wechat_relationship_ai.rag.vector_rag import query_index

        return query_index(
            self._index_path,
            storage_query,
            limit=top_k,
        )

    def _apply_raw_text_context(self, results: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        if self._raw_text_context_loader is None:
            return results, {}
        try:
            return self._raw_text_context_loader(results)
        except Exception as exc:
            return results, {
                "raw_text_context_authorized": True,
                "raw_text_context_count": 0,
                "raw_text_context_error": f"{type(exc).__name__}: {exc}",
            }


class SessionSearchTool(BaseTool):
    """Tool for searching sessions by criteria.

    This tool finds conversation sessions matching specific criteria
    like time range, flags, or score thresholds.

    Example usage by LLM:
        User: "找出某类高分对话"
        LLM calls: search_sessions(order_by="<metric_name>", limit=5)
    """

    def __init__(self, summary: dict[str, Any]):
        """Initialize the session search tool.

        Args:
            summary: The relationship summary data
        """
        self._summary = summary

    @property
    def name(self) -> str:
        return "search_sessions"

    @property
    def description(self) -> str:
        return (
            "搜索符合条件的会话记录。可以按时间范围、标签(flag)、"
            "分数阈值等条件筛选，并按指定指标排序。"
            "适合用于找到特定类型或特定指标排序靠前的对话。"
        )

    def get_parameters(self) -> dict[str, ToolParameter]:
        return {
            "order_by": ToolParameter(
                type="string",
                description="排序依据的指标",
                enum=[
                    "sweetness_score",
                    "coldness_score",
                    "care_score",
                    "time",
                ],
                required=False,
            ),
            "flag": ToolParameter(
                type="string",
                description="筛选包含特定标签的会话（可选）",
                required=False,
            ),
            "min_score": ToolParameter(
                type="number",
                description="最低分数阈值（可选）",
                required=False,
            ),
            "limit": ToolParameter(
                type="integer",
                description="返回的会话数量（1-50）",
                required=False,
            ),
        }

    async def execute(
        self,
        order_by: str = "time",
        flag: str | None = None,
        min_score: float | None = None,
        limit: int = 10,
    ) -> ToolResult:
        """Execute the session search.

        Args:
            order_by: Metric to sort by
            flag: Filter by flag (optional)
            min_score: Minimum score threshold (optional)
            limit: Number of results to return

        Returns:
            ToolResult with matching sessions or error
        """
        try:
            # Validate limit
            if not isinstance(limit, int) or limit < 1 or limit > 50:
                limit = 10

            sessions = self._summary.get("sessions", [])

            # Filter by flag
            if flag:
                sessions = [
                    s for s in sessions
                    if flag in s.get("flags", [])
                ]

            # Filter by minimum score
            if min_score is not None and order_by != "time":
                sessions = [
                    s for s in sessions
                    if s.get(order_by, 0) >= min_score
                ]

            # Sort
            if order_by == "time":
                sessions = sorted(
                    sessions,
                    key=lambda s: s.get("start_time", ""),
                    reverse=True,
                )
            else:
                sessions = sorted(
                    sessions,
                    key=lambda s: s.get(order_by, 0),
                    reverse=True,
                )

            # Limit
            sessions = sessions[:limit]

            # Format results
            formatted_sessions = []
            for session in sessions:
                formatted_sessions.append({
                    "session_id": session.get("session_id"),
                    "start_time": session.get("start_time"),
                    "end_time": session.get("end_time"),
                    "message_count": session.get("message_count"),
                    "sweetness_score": session.get("sweetness_score"),
                    "coldness_score": session.get("coldness_score"),
                    "care_score": session.get("care_score"),
                    "flags": session.get("flags", []),
                    "summary": session.get("summary", ""),
                })

            return ToolResult(
                success=True,
                data={
                    "sessions": formatted_sessions,
                    "count": len(formatted_sessions),
                    "order_by": order_by,
                    "filter": {
                        "flag": flag,
                        "min_score": min_score,
                    },
                },
                metadata={
                    "tool": self.name,
                    "order_by": order_by,
                    "limit": limit,
                },
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=f"Session search failed: {type(e).__name__}: {e}",
                metadata={
                    "tool": self.name,
                    "exception": type(e).__name__,
                },
            )
