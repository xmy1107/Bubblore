"""Composite relationship slide deck artifact tool."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from wechat_relationship_ai.agent.local_agent import summarize_evidence
from wechat_relationship_ai.agent.tools.base import ToolParameter, ToolResult
from wechat_relationship_ai.agent.tools.relationship_visual import RelationshipVisualTool, StorageQuery, VectorIndexLoader
from wechat_relationship_ai.services.raw_text_context_service import RawTextContextLoader


class RelationshipSlideDeckTool(RelationshipVisualTool):
    """Create a lightweight multi-page slide deck artifact from relationship evidence."""

    def __init__(
        self,
        summary: dict[str, Any],
        *,
        vector_index_path: Path | str | None = None,
        vector_index_loader: VectorIndexLoader | None = None,
        rag_search_service: Any | None = None,
        storage_query: StorageQuery | None = None,
        raw_text_context_loader: RawTextContextLoader | None = None,
        max_slides: int = 6,
    ) -> None:
        super().__init__(
            summary,
            vector_index_path=vector_index_path,
            vector_index_loader=vector_index_loader,
            rag_search_service=rag_search_service,
            storage_query=storage_query,
            raw_text_context_loader=raw_text_context_loader,
            image_generation_service=None,
        )
        self._max_slides = max(3, min(int(max_slides), 10))

    @property
    def name(self) -> str:
        return "create_relationship_slide_deck"

    @property
    def description(self) -> str:
        return (
            "基于脱敏关系证据生成多页 slide_deck artifact。"
            "适合用户要求 PPT、幻灯片、演示文稿、关系汇报、可翻页报告册等请求。"
            "工具会检索 RAG 并生成结构化幻灯片，不直接导出 pptx 文件。"
        )

    def get_parameters(self) -> dict[str, ToolParameter]:
        return {
            "topic": ToolParameter(
                type="string",
                description="幻灯片主题，例如「冷淡到修复的关系复盘」或「最近互动模式汇报」。",
                required=True,
            ),
            "slides": ToolParameter(
                type="integer",
                description=f"页数，范围 3-{self._max_slides}，默认 4。",
                required=False,
            ),
            "style": ToolParameter(
                type="string",
                description="版式风格，例如 concise_report、work_review、relationship_story。",
                required=False,
            ),
        }

    async def execute(
        self,
        topic: str,
        slides: int = 4,
        style: str = "concise_report",
        **_: Any,
    ) -> ToolResult:
        try:
            topic = str(topic or "").strip()
            if not topic:
                return ToolResult(success=False, error="topic is required", metadata={"tool": self.name})
            slide_count = self._slide_count(slides)
            evidence_result = self._query_evidence(topic)
            evidence = evidence_result.get("results") or []
            evidence_summary = summarize_evidence(evidence[:8])
            deck = self._build_slide_deck(
                topic=topic,
                evidence=evidence[:8],
                evidence_summary=evidence_summary,
                rag_meta=evidence_result.get("meta", {}),
                slide_count=slide_count,
                style=style,
            )
            return ToolResult(
                success=True,
                data={
                    "slide_deck": deck,
                    "slides": deck["pages"],
                    "evidence": evidence[:8],
                    "evidence_summary": evidence_summary,
                    "rag_meta": evidence_result.get("meta", {}),
                    "artifacts": [deck, self._evidence_artifact(evidence[:8], evidence_summary, evidence_result.get("meta", {}))]
                    if evidence
                    else [deck],
                    "tools_used": ["search_chat_history", "build_slide_deck"],
                    "safety": {
                        "raw_data_access": self._raw_text_context_used(evidence_result),
                        "cloud_api_used": False,
                        "relationship_evidence_used": bool(evidence),
                    },
                },
                metadata={
                    "tool": self.name,
                    "slide_count": slide_count,
                    "evidence_count": len(evidence[:8]),
                },
            )
        except Exception as exc:
            return ToolResult(
                success=False,
                error=f"Relationship slide deck generation failed: {type(exc).__name__}: {exc}",
                metadata={"tool": self.name, "exception": type(exc).__name__},
            )

    def _slide_count(self, slides: Any) -> int:
        try:
            requested = int(slides)
        except (TypeError, ValueError):
            requested = 4
        return max(3, min(requested, self._max_slides))

    def _build_slide_deck(
        self,
        *,
        topic: str,
        evidence: list[dict[str, Any]],
        evidence_summary: dict[str, Any],
        rag_meta: dict[str, Any],
        slide_count: int,
        style: str,
    ) -> dict[str, Any]:
        labels = self._narrative_labels(evidence)
        pages = self._slide_pages(labels, slide_count, evidence_summary)
        raw_context_used = bool(rag_meta.get("raw_text_context_count")) if isinstance(rag_meta, dict) else False
        return {
            "artifact_type": "slide_deck",
            "title": self._deck_title(labels),
            "status": "completed",
            "content": {
                "topic": "[omitted]",
                "style": str(style or "concise_report"),
                "page_count": len(pages),
                "evidence_summary": evidence_summary,
                "rag_meta": rag_meta,
            },
            "pages": pages,
            "safety": {
                "raw_data_access": raw_context_used,
                "cloud_api_used": False,
                "relationship_evidence_used": bool(evidence),
            },
            "metadata": {
                "source": "hybrid_vector_keyword_evidence" if evidence else "no_matching_evidence",
                "labels": labels,
            },
        }

    def _slide_pages(
        self,
        labels: list[str],
        slide_count: int,
        evidence_summary: dict[str, Any],
    ) -> list[dict[str, Any]]:
        matched_sessions = evidence_summary.get("session_ids") or []
        if {"coldness", "conflict"} & set(labels):
            outline = [
                ("关系复盘摘要", ["本次聚焦冷淡、冲突与修复信号。", "结论只基于脱敏证据，不复述私密原文。"]),
                ("压力出现的位置", ["冷淡或误解先表现为互动节奏变化。", "需要结合具体 session 继续回看。"]),
                ("转折与修复", ["修复通常来自解释、回应和重新确认。", "关注双方是否都被看见。"]),
                ("后续建议", ["先确认事实，再表达感受。", "把下一步沟通拆成小动作。"]),
                ("证据索引", [f"相关 session: {', '.join(map(str, matched_sessions[:6])) or '--'}", "可在证据区查看脱敏片段。"]),
            ]
        else:
            outline = [
                ("关系状态摘要", ["本次聚焦支持、日常互动和关系温度。", "结论只基于脱敏证据。"]),
                ("稳定支持模式", ["关注被回应、被支持和主动分享。", "这些信号比单次高低分更可靠。"]),
                ("可继续观察", ["记录互动节奏变化。", "把重要事件和日常状态分开看。"]),
                ("行动建议", ["保留有效的支持方式。", "对模糊问题及时澄清。"]),
                ("证据索引", [f"相关 session: {', '.join(map(str, matched_sessions[:6])) or '--'}", "可在证据区查看脱敏片段。"]),
            ]
        selected = outline[:slide_count]
        return [
            {
                "page_no": index,
                "title": title,
                "status": "completed",
                "caption": " / ".join(bullets[:2]),
                "evidence_summary": evidence_summary,
                "metadata": {
                    "layout": "title_bullets",
                    "bullets": bullets,
                    "speaker_notes": "结合脱敏证据讲解，不展示私密聊天原文。",
                },
            }
            for index, (title, bullets) in enumerate(selected, start=1)
        ]

    def _deck_title(self, labels: list[str]) -> str:
        if {"coldness", "conflict"} & set(labels):
            return "关系冷淡与修复复盘"
        if "support" in labels:
            return "关系支持模式简报"
        return "关系洞察简报"

    def _evidence_artifact(
        self,
        evidence: list[dict[str, Any]],
        evidence_summary: dict[str, Any],
        rag_meta: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "artifact_type": "evidence_list",
            "title": "幻灯片检索证据",
            "status": "completed",
            "content": {
                "results": evidence,
                "count": len(evidence),
                "evidence_summary": evidence_summary,
                "rag_meta": rag_meta,
            },
            "metadata": {"count": len(evidence)},
        }
