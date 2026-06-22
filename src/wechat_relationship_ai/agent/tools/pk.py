"""PK simulation tool for Agent runtime."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from wechat_relationship_ai.agent.tools.base import BaseTool, ToolParameter, ToolResult
from wechat_relationship_ai.pk.pk_simulator import simulate_pk
from wechat_relationship_ai.services.raw_text_context_service import RawTextContextLoader


VectorIndexLoader = Callable[[], tuple[dict[str, Any], list[dict[str, Any]], str, Any]]
StorageQuery = Callable[[str], str]


class PkSimulationTool(BaseTool):
    """Tool for local PK/conflict simulation with redacted evidence."""

    def __init__(
        self,
        summary: dict[str, Any],
        *,
        vector_index_loader: VectorIndexLoader | None = None,
        rag_search_service: Any | None = None,
        storage_query: StorageQuery | None = None,
        raw_text_context_loader: RawTextContextLoader | None = None,
    ) -> None:
        self._summary = summary
        self._vector_index_loader = vector_index_loader
        self._rag_search_service = rag_search_service
        self._storage_query = storage_query or (lambda value: value)
        self._raw_text_context_loader = raw_text_context_loader

    @property
    def name(self) -> str:
        return "simulate_pk_outcome"

    @property
    def description(self) -> str:
        return (
            "围绕一个争议、表达或冲突场景做本地 PK 模拟。"
            "工具会先检索脱敏历史证据，再推断双方可能反应、风险点和沟通策略。"
            "适合回答「如果我这样说会怎样」「这件事谁更占理」「怎么吵更值得」等问题。"
        )

    def get_parameters(self) -> dict[str, ToolParameter]:
        return {
            "event": ToolParameter(
                type="string",
                description="要模拟的争议、冲突事实或准备发送的一段表达。",
                required=True,
            ),
            "top_k": ToolParameter(
                type="integer",
                description="检索用于模拟的脱敏证据数量，范围 1-20。",
                required=False,
            ),
        }

    async def execute(self, event: str, top_k: int = 8) -> ToolResult:
        try:
            text = str(event or "").strip()
            if not text:
                return ToolResult(
                    success=False,
                    error="event is required",
                    metadata={"tool": self.name},
                )
            limit = top_k if isinstance(top_k, int) and 1 <= top_k <= 20 else 8
            evidence_result = self._query_evidence(text, limit)
            evidence = evidence_result.get("results", [])
            result = simulate_pk(text, evidence, self._summary)
            result["event"] = "[omitted]"
            return ToolResult(
                success=True,
                data={
                    **result,
                    "rag_meta": evidence_result.get("meta", {}),
                    "safety": {
                        "raw_data_access": self._raw_text_context_used(evidence_result),
                        "cloud_api_used": False,
                        "relationship_evidence_used": bool(evidence),
                    },
                },
                metadata={
                    "tool": self.name,
                    "event_length": len(text),
                    "top_k": limit,
                    "evidence_count": len(evidence),
                },
            )
        except Exception as exc:
            return ToolResult(
                success=False,
                error=f"PK simulation failed: {type(exc).__name__}: {exc}",
                metadata={"tool": self.name, "exception": type(exc).__name__},
            )

    def _query_evidence(self, event: str, limit: int) -> dict[str, Any]:
        if self._vector_index_loader is None or self._rag_search_service is None:
            return {
                "results": [],
                "meta": {"retrieval_mode": "not_configured"},
            }

        meta, chunks, model_name, model = self._vector_index_loader()
        return self._with_raw_text_context(
            self._rag_search_service.query_hybrid_vector_index(
                meta,
                chunks,
                self._storage_query(event),
                model_name=model_name,
                model=model,
                limit=limit,
                summary=self._summary,
            )
        )

    def _with_raw_text_context(self, evidence_result: dict[str, Any]) -> dict[str, Any]:
        results = evidence_result.get("results")
        if self._raw_text_context_loader is None or not isinstance(results, list):
            return evidence_result
        try:
            enriched_results, raw_context_meta = self._raw_text_context_loader(results)
        except Exception as exc:
            enriched_results = results
            raw_context_meta = {
                "raw_text_context_authorized": True,
                "raw_text_context_count": 0,
                "raw_text_context_error": f"{type(exc).__name__}: {exc}",
            }
        return {
            **evidence_result,
            "results": enriched_results,
            "meta": {
                **(evidence_result.get("meta", {}) if isinstance(evidence_result.get("meta"), dict) else {}),
                **raw_context_meta,
            },
        }

    def _raw_text_context_used(self, evidence_result: dict[str, Any]) -> bool:
        meta = evidence_result.get("meta") if isinstance(evidence_result.get("meta"), dict) else {}
        return bool(meta.get("raw_text_context_count"))
