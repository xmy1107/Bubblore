"""Composite relationship visual generation tool."""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

from wechat_relationship_ai.agent.local_agent import summarize_evidence
from wechat_relationship_ai.agent.tools.base import BaseTool, ToolParameter, ToolResult
from wechat_relationship_ai.domain.relationship_profile import profile_from_payload
from wechat_relationship_ai.services.image_generation_service import ImageGenerationService
from wechat_relationship_ai.services.object_paths import object_path
from wechat_relationship_ai.services.raw_text_context_service import RawTextContextLoader


VectorIndexLoader = Callable[[], tuple[dict[str, Any], list[dict[str, Any]], str, Any]]
StorageQuery = Callable[[str], str]
ProgressCallback = Callable[[dict[str, Any]], None]


META_VISUAL_INSTRUCTION_PATTERNS = [
    re.compile(
        r"(?:画面|图像|图片|构图|提示词)?\s*"
        r"(?:不要|别|不能|避免|禁止|请勿|不应|不要出现|不要包含)"
        r"[^。；;，,\n]*(?:原始聊天|聊天文字|聊天记录|聊天截图|对话文字|私密文字|可读文字)"
        r"[^。；;，,\n]*"
    ),
    re.compile(
        r"(?:do not|don't|avoid|without|no)\s+"
        r"[^.;,\n]*(?:private chat text|chat text|chat bubbles|chat screenshots|ui screenshots|readable private text)"
        r"[^.;,\n]*",
        re.IGNORECASE,
    ),
]


class RelationshipVisualTool(BaseTool):
    """Generate a single relationship-aware image through a fixed safe pipeline."""

    def __init__(
        self,
        summary: dict[str, Any],
        *,
        vector_index_path: Path | str | None = None,
        vector_index_loader: VectorIndexLoader | None = None,
        rag_search_service: Any | None = None,
        storage_query: StorageQuery | None = None,
        raw_text_context_loader: RawTextContextLoader | None = None,
        image_generation_service: ImageGenerationService | None = None,
    ) -> None:
        self._summary = summary
        self._index_path = Path(vector_index_path or object_path("vector_index", "data/derived/rag/vector_index.jsonl"))
        self._vector_index_loader = vector_index_loader
        self._rag_search_service = rag_search_service
        self._storage_query = storage_query or (lambda value: value)
        self._raw_text_context_loader = raw_text_context_loader
        self._image_generation_service = image_generation_service or ImageGenerationService()

    @property
    def name(self) -> str:
        return "create_relationship_visual"

    @property
    def description(self) -> str:
        return (
            "基于脱敏关系证据生成单张关系视觉图。"
            "适合用户要求画双方关系、冲突、冷淡、修复、聊天故事、关系海报、关系插画或明确要求的单张漫画。"
            "调用前优先用 search_chat_history 生成 3-5 个互补查询并合并结果，"
            "再把整理后的脱敏聊天细节直接传入 evidence_context 作为画面细节来源。"
            "工具也可接收 search_queries 自行补充检索。"
            "输入 visual_prompt 可由文本模型先写好，用来控制画面主体、构图、情绪和风格。"
        )

    def get_parameters(self) -> dict[str, ToolParameter]:
        return {
            "topic": ToolParameter(
                type="string",
                description="关系视觉主题，例如「我们冷淡后修复的过程」或「最近吵架后的沟通海报」。",
                required=True,
            ),
            "visual_prompt": ToolParameter(
                type="string",
                description="文本模型为图片模型写好的单张画面提示词。应描述主体、构图、画风、情绪和限制，并结合 evidence_context 中的具体细节。",
                required=False,
            ),
            "evidence_context": ToolParameter(
                type="string",
                description="模型合并和筛选后的脱敏聊天细节，用作图片画面细节的主要来源。",
                required=False,
            ),
            "search_queries": ToolParameter(
                type="array",
                description="可选的 3-5 个互补搜索查询。仅当模型尚未先调用 search_chat_history 时，用于工具内部补充检索。",
                items={"type": "string"},
                required=False,
            ),
            "style": ToolParameter(
                type="string",
                description="画风，例如 editorial_illustration、editorial_poster、watercolor、modern_comic。只有用户明确要漫画时才用 modern_comic。",
                required=False,
            ),
            "size": ToolParameter(
                type="string",
                description="图片尺寸，例如 1024x1024、1024x1536 或 1536x1024。",
                required=False,
            ),
        }

    async def execute(
        self,
        topic: str,
        visual_prompt: str = "",
        evidence_context: str = "",
        search_queries: list[str] | None = None,
        style: str = "editorial_illustration",
        size: str = "1024x1024",
        _progress: ProgressCallback | None = None,
        **_: Any,
    ) -> ToolResult:
        try:
            topic = str(topic or "").strip()
            if not topic:
                return ToolResult(success=False, error="topic is required", metadata={"tool": self.name})

            provided_context = self._safe_evidence_context(evidence_context)
            uses_provided_context = bool(provided_context)
            can_query = self._can_query_evidence()
            should_query = can_query or bool(search_queries) or not uses_provided_context
            if should_query:
                self._progress(
                    _progress,
                    step_id="rag",
                    label="检索关系证据",
                    status="running",
                    tool="search_chat_history",
                    detail="使用脱敏向量/关键词索引检索相关上下文",
                )
                evidence_result = self._query_evidence(topic, search_queries=search_queries)
            else:
                evidence_result = {
                    "results": [],
                    "meta": {"retrieval_mode": "provided_evidence_context"},
                }
            evidence = evidence_result.get("results") or []
            self._progress(
                _progress,
                step_id="rag",
                label="检索关系证据",
                status="completed",
                tool="search_chat_history",
                matched_chunks=len(evidence),
                retrieval_mode=(evidence_result.get("meta") or {}).get("retrieval_mode"),
            )
            self._progress(
                _progress,
                step_id="storyboard",
                label="生成视觉计划和安全提示词",
                status="running",
                tool="build_visual_plan",
                style=style,
            )
            plan = self._build_visual_plan(
                topic=topic,
                evidence=evidence,
                style=style,
                visual_prompt=visual_prompt,
                evidence_context="" if evidence else provided_context,
            )
            prompt = self._compose_image_prompt(plan)
            self._progress(
                _progress,
                step_id="storyboard",
                label="生成视觉计划和安全提示词",
                status="completed",
                tool="build_visual_plan",
                composition_steps=len(plan.get("composition") or []),
                source=plan.get("source"),
            )
            self._progress(
                _progress,
                step_id="image_api",
                label="调用图片生成 API",
                status="running",
                tool="generate_image",
                provider="configured image provider",
                size=size,
            )
            image = self._image_generation_service.generate(
                {
                    "prompt": self._storage_query(prompt),
                    "size": size,
                }
            )
            self._progress(
                _progress,
                step_id="image_api",
                label="调用图片生成 API",
                status="completed",
                tool="generate_image",
                provider=image.get("provider"),
                model=image.get("model"),
                fallback_from_provider=image.get("fallback_from_provider"),
                source=image.get("source"),
                download_error=image.get("download_error"),
            )
            evidence_summary = summarize_evidence(evidence[:6])
            artifacts = self._artifacts(
                image=image,
                evidence=evidence[:6],
                evidence_summary=evidence_summary,
                rag_meta=evidence_result.get("meta", {}),
            )
            raw_context_used = self._raw_text_context_used(evidence_result)
            return ToolResult(
                success=True,
                data={
                    "image": image,
                    "image_plan": plan,
                    "image_prompt": prompt,
                    "intermediate_outputs": self._intermediate_outputs(
                        queries=self._normalized_search_queries(topic, search_queries),
                        evidence_result=evidence_result,
                        evidence_summary=evidence_summary,
                        plan=plan,
                        prompt=prompt,
                        image=image,
                    ),
                    "evidence": evidence[:6],
                    "evidence_summary": evidence_summary,
                    "rag_meta": evidence_result.get("meta", {}),
                    "artifacts": artifacts,
                    "tools_used": self._tools_used(evidence_result),
                    "safety": {
                        "raw_data_access": raw_context_used,
                        "cloud_api_used": True,
                        "relationship_evidence_used": bool(evidence or uses_provided_context),
                    },
                },
                metadata={
                    "tool": self.name,
                    "evidence_count": len(evidence[:6]),
                    "provider": image.get("provider"),
                    "model": image.get("model"),
                },
            )
        except Exception as exc:
            self._progress(
                _progress,
                step_id="image_api",
                label="图片生成流程失败",
                status="failed",
                error=f"{type(exc).__name__}: {exc}",
            )
            return ToolResult(
                success=False,
                error=f"Relationship visual generation failed: {type(exc).__name__}: {exc}",
                metadata={"tool": self.name, "exception": type(exc).__name__},
            )

    def _tools_used(self, evidence_result: dict[str, Any]) -> list[str]:
        retrieval_mode = str((evidence_result.get("meta") or {}).get("retrieval_mode") or "")
        if retrieval_mode == "provided_evidence_context":
            return ["build_visual_plan", "generate_image"]
        return ["search_chat_history", "build_visual_plan", "generate_image"]

    def _intermediate_outputs(
        self,
        *,
        queries: list[str],
        evidence_result: dict[str, Any],
        evidence_summary: dict[str, Any],
        plan: dict[str, Any],
        prompt: str,
        image: dict[str, Any],
    ) -> list[dict[str, Any]]:
        meta = evidence_result.get("meta") if isinstance(evidence_result.get("meta"), dict) else {}
        outputs: list[dict[str, Any]] = []
        if meta.get("retrieval_mode") != "provided_evidence_context":
            outputs.append(
                {
                    "type": "rag_queries",
                    "label": "RAG 检索词",
                    "content": {
                        "queries": queries,
                        "query_count": len(queries),
                        "retrieval_mode": meta.get("retrieval_mode"),
                    },
                }
            )
        outputs.append(
            {
                "type": "rag_evidence_summary",
                "label": "RAG 证据摘要",
                "content": evidence_summary,
            }
        )
        outputs.append(
            {
                "type": "visual_plan",
                "label": "视觉计划",
                "content": plan,
            }
        )
        if prompt.strip():
            outputs.append(
                {
                    "type": "image_prompt",
                    "label": "图片生成提示词",
                    "content": prompt,
                }
            )
        image_summary = {
            "provider": image.get("provider"),
            "model": image.get("model"),
            "size": image.get("size"),
            "image_url": image.get("image_url"),
        }
        if any(value for value in image_summary.values()):
            outputs.append(
                {
                    "type": "image_generation_summary",
                    "label": "图片生成结果",
                    "content": image_summary,
                }
            )
        return outputs

    def _progress(self, callback: ProgressCallback | None, **payload: Any) -> None:
        if callback is None:
            return
        callback(
            {
                "type": "progress",
                **{key: value for key, value in payload.items() if value is not None},
            }
        )

    def _query_evidence(self, topic: str, *, search_queries: list[str] | None = None) -> dict[str, Any]:
        queries = self._normalized_search_queries(topic, search_queries)
        if self._vector_index_loader is not None and self._rag_search_service is not None:
            meta, chunks, model_name, model = self._vector_index_loader()
            if len(queries) == 1:
                return self._with_raw_text_context(
                    self._rag_search_service.query_hybrid_vector_index(
                        meta,
                        chunks,
                        self._storage_query(queries[0]),
                        model_name=model_name,
                        model=model,
                        limit=6,
                        summary=self._summary,
                    )
                )
            results: list[dict[str, Any]] = []
            query_metas: list[dict[str, Any]] = []
            for query in queries:
                query_result = self._rag_search_service.query_hybrid_vector_index(
                    meta,
                    chunks,
                    self._storage_query(query),
                    model_name=model_name,
                    model=model,
                    limit=6,
                    summary=self._summary,
                )
                results.extend(query_result.get("results") or [])
                query_metas.append({"meta": query_result.get("meta", {})})
            return self._with_raw_text_context(
                {
                    "results": self._dedupe_evidence(results)[:6],
                    "meta": {
                        "retrieval_mode": "multi_query_hybrid_vector_keyword",
                        "query_count": len(queries),
                        "query_metas": query_metas,
                    },
                }
            )
        if not self._index_path.exists():
            return {
                "results": [],
                "meta": {"retrieval_mode": "skipped", "reason": f"missing vector index: {self._index_path}"},
            }

        from wechat_relationship_ai.rag.vector_rag import query_index

        if len(queries) == 1:
            return self._with_raw_text_context(query_index(self._index_path, self._storage_query(queries[0]), limit=6))
        results: list[dict[str, Any]] = []
        query_metas: list[dict[str, Any]] = []
        for query in queries:
            query_result = query_index(self._index_path, self._storage_query(query), limit=6)
            results.extend(query_result.get("results") or [])
            query_metas.append({"meta": query_result.get("meta", {})})
        return self._with_raw_text_context(
            {
                "results": self._dedupe_evidence(results)[:6],
                "meta": {
                    "retrieval_mode": "multi_query_vector",
                    "query_count": len(queries),
                    "query_metas": query_metas,
                },
            }
        )

    def _can_query_evidence(self) -> bool:
        if self._vector_index_loader is not None and self._rag_search_service is not None:
            return True
        return self._index_path.exists()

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

    def _normalized_search_queries(self, topic: str, search_queries: list[str] | None) -> list[str]:
        queries: list[str] = []
        if isinstance(search_queries, list):
            for item in search_queries:
                query = " ".join(str(item or "").split())
                if query and query not in queries:
                    queries.append(query[:240])
        if not queries:
            queries = [" ".join(str(topic or "").split())[:240]]
        return [query for query in queries if query][:5]

    def _dedupe_evidence(self, evidence: list[dict[str, Any]]) -> list[dict[str, Any]]:
        deduped: list[dict[str, Any]] = []
        seen: set[str] = set()
        for item in evidence:
            if not isinstance(item, dict):
                continue
            key = str(item.get("chunk_id") or item.get("doc_id") or "")
            if not key:
                key = repr(
                    (
                        item.get("session_id"),
                        item.get("start_time"),
                        item.get("end_time"),
                        item.get("text"),
                    )
                )
            if key in seen:
                continue
            seen.add(key)
            deduped.append(item)
        return deduped

    def _build_visual_plan(
        self,
        *,
        topic: str,
        evidence: list[dict[str, Any]],
        style: str,
        visual_prompt: str = "",
        evidence_context: str = "",
    ) -> dict[str, Any]:
        profile = profile_from_payload(self._summary)
        labels = self._narrative_labels(evidence)
        topic_label = " / ".join(labels) or "relationship"
        resolved_evidence_context = self._safe_evidence_context(evidence_context) or self._evidence_context_from_results(evidence)
        source = "hybrid_vector_keyword_evidence" if evidence else "provided_evidence_context" if resolved_evidence_context else "no_matching_evidence"
        return {
            "mode": "relationship_visual",
            "relationship_type": profile.relationship_type,
            "visual_brief": self._visual_brief(topic),
            "scene": f"relationship moment reconstructed from retrieved relationship evidence and {topic_label} context",
            "evidence_context": resolved_evidence_context,
            "characters": [
                {
                    "id": "USER_A",
                    "role": profile.participant_a_role,
                    "identity": "young adult man from southern China",
                    "visual": "consistent young adult man from southern China, everyday modern casual clothing, warm but non-photorealistic, no real-person likeness",
                },
                {
                    "id": "USER_B",
                    "role": profile.participant_b_role,
                    "identity": "young adult woman from southern China",
                    "visual": "consistent young adult woman from southern China, everyday modern casual clothing, warm but non-photorealistic, no real-person likeness",
                },
            ],
            "composition": self._composition(labels, topic),
            "model_visual_prompt": self._safe_model_visual_prompt(visual_prompt),
            "contrast": f"from {topic_label} tension to a clearer emotional state",
            "conclusion": "translate the evidence context into visible actions, objects, expressions, and setting cues",
            "style": self._style_prompt(style, topic),
            "negative_prompt": "no legible private content, no interface screenshots, no watermarks, no photorealistic likeness",
            "source": source,
        }

    def _visual_brief(self, topic: str) -> str:
        lowered = topic.lower()
        if "海报" in topic or "poster" in lowered or "封面" in topic or "cover" in lowered:
            return "relationship insight poster grounded in retrieved relationship evidence"
        if "表情包" in topic:
            return "relationship-themed expressive sticker grounded in retrieved relationship evidence"
        if "漫画" in topic or "分镜" in topic or "comic" in lowered:
            return "single relationship comic illustration grounded in retrieved relationship evidence"
        return "single relationship editorial illustration grounded in retrieved relationship evidence"

    def _style_prompt(self, style: str, topic: str) -> str:
        style = str(style or "").strip()
        lowered = topic.lower()
        if style and style != "modern_comic":
            return style.replace("_", " ")
        if "海报" in topic or "poster" in lowered:
            return "editorial poster, strong composition, restrained typography-free layout"
        if "表情包" in topic:
            return "expressive sticker illustration, simple shapes"
        if style == "modern_comic" or "漫画" in topic or "分镜" in topic or "comic" in lowered:
            return "single-panel modern comic illustration, expressive but respectful, cinematic framing"
        return "warm editorial illustration, grounded colors, clear focal point"

    def _composition(self, labels: list[str], topic: str) -> list[str]:
        lowered = topic.lower()
        if "漫画" in topic or "分镜" in topic or "comic" in lowered:
            if not labels:
                return [
                    "Single panel: two adult characters face a subtle relationship pressure.",
                    "Use body language, spatial distance, and concrete props to imply the emotional pattern.",
                    "Keep the ending calm and grounded in the retrieved relationship evidence.",
                ]
            opening = "emotional distance or misunderstanding" if {"coldness", "conflict"} & set(labels) else "a subtle relationship pressure"
            turning_point = (
                "explanation, support, and a repair attempt"
                if {"repair", "support"} & set(labels)
                else "a pause where both sides notice the emotional pattern"
            )
            ending = (
                "a calmer but still realistic reconnection"
                if "repair" in labels
                else "an open-ended conclusion that leaves room for follow-up communication"
            )
            return [
                f"Single panel: establish {opening} with two adult characters in a quiet everyday setting.",
                f"Show {turning_point} through body language, props, and the visible environment.",
                f"Suggest {ending}, keeping the emotional conclusion specific but not literal.",
            ]
        if not labels:
            return [
                "Main subject: two adult characters in a quiet everyday relationship moment anchored in the retrieved relationship evidence.",
                "Composition: clear focal point with specific objects, gestures, and setting cues.",
                "Mood: warm but realistic, not comedic unless the user explicitly asks.",
            ]
        opening = "emotional distance or misunderstanding" if {"coldness", "conflict"} & set(labels) else "a subtle relationship pressure"
        turning_point = (
            "explanation, support, and a repair attempt"
            if {"repair", "support"} & set(labels)
            else "a pause where both sides notice the emotional pattern"
        )
        ending = (
            "a calmer but still realistic reconnection"
            if "repair" in labels
            else "an open-ended conclusion that leaves room for follow-up communication"
        )
        return [
            f"Main subject: two adult characters in a quiet everyday setting, reflecting {opening} from the relationship evidence.",
            f"Visual tension: show {turning_point} through posture, distance, lighting, and concrete props.",
            f"Final mood: imply {ending}, keeping the image specific, grounded, and non-literal.",
        ]

    def _safe_model_visual_prompt(self, value: Any) -> str:
        prompt = self._strip_meta_visual_instructions(value)
        return prompt[:1200]

    def _evidence_detail_instruction(self) -> str:
        return (
            "Use the evidence cues as the primary source for concrete visual details. "
            "Translate the relationship evidence into visible people, gestures, objects, places, and emotional beats; "
            "exclude names, phone numbers, IDs, screenshots, watermarks, and legible private content."
        )

    def _safe_evidence_context(self, value: Any) -> str:
        return self._strip_meta_visual_instructions(value)[:3500]

    def _strip_meta_visual_instructions(self, value: Any) -> str:
        text = " ".join(str(value or "").replace("\n", " ").split())
        for pattern in META_VISUAL_INSTRUCTION_PATTERNS:
            text = pattern.sub(" ", text)
        return " ".join(text.split()).strip()

    def _evidence_context_from_results(self, evidence: list[dict[str, Any]]) -> str:
        lines: list[str] = []
        for index, item in enumerate(evidence[:6], start=1):
            if not isinstance(item, dict):
                continue
            parts = [
                f"Evidence {index}",
                f"session_id={item.get('session_id')}",
                f"time={item.get('start_time')} - {item.get('end_time')}",
                f"chunk_type={item.get('chunk_type')}",
                f"text={item.get('raw_text_context') or item.get('text')}",
            ]
            metadata = item.get("metadata")
            if isinstance(metadata, dict) and metadata:
                parts.append(f"metadata={metadata}")
            lines.append("; ".join(str(part) for part in parts if part is not None))
        return self._safe_evidence_context("\n".join(lines))

    def _narrative_labels(self, evidence: list[dict[str, Any]]) -> list[str]:
        aliases = {
            "coldness": ["cold", "冷淡", "冷战", "疏远", "不回"],
            "conflict": ["conflict", "吵架", "争吵", "冲突", "矛盾"],
            "repair": ["repair", "修复", "和好", "解释", "道歉", "缓和"],
            "support": ["support", "支持", "关心", "照顾", "帮助", "陪伴"],
            "boundary": ["boundary", "边界", "底线"],
            "commitment": ["commitment", "承诺", "约定", "确定"],
            "future plan": ["future_plan", "future", "未来", "计划", "见面"],
            "risk": ["risk", "风险"],
        }
        labels: list[str] = []
        for item in evidence[:6]:
            metadata = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
            haystack = " ".join(
                [
                    str(metadata.get("finding_type") or ""),
                    str(item.get("chunk_type") or ""),
                    str(item.get("raw_text_context") or ""),
                    str(item.get("text") or ""),
                ]
            ).lower()
            for label, label_aliases in aliases.items():
                if any(alias.lower() in haystack for alias in label_aliases):
                    labels.append(label)
        unique: list[str] = []
        for label in labels:
            if label not in unique:
                unique.append(label)
        return unique[:4] or ["relationship evidence"]

    def _compose_image_prompt(self, plan: dict[str, Any]) -> str:
        return "\n".join(
            [
                "Create a polished relationship visual from this structured plan.",
                f"Mode: {plan.get('mode')}",
                f"Visual brief: {plan.get('visual_brief')}",
                f"Scene: {plan.get('scene')}",
                f"Visual evidence cues: {plan.get('evidence_context')}",
                self._evidence_detail_instruction(),
                f"Characters: {plan.get('characters')}",
                f"Model-authored visual prompt: {plan.get('model_visual_prompt')}",
                "Composition plan:",
                *[f"- {item}" for item in plan.get("composition", [])],
                f"Contrast: {plan.get('contrast')}",
                f"Conclusion: {plan.get('conclusion')}",
                f"Style: {plan.get('style')}",
                f"Negative prompt: {plan.get('negative_prompt')}",
            ]
        )

    def _artifacts(
        self,
        *,
        image: dict[str, Any],
        evidence: list[dict[str, Any]],
        evidence_summary: dict[str, Any],
        rag_meta: dict[str, Any],
    ) -> list[dict[str, Any]]:
        artifacts = [
            {
                "artifact_type": "image",
                "title": "关系视觉图",
                "status": "completed",
                "content": {
                    "image_url": image.get("image_url"),
                    "image_path": image.get("image_path"),
                    "provider": image.get("provider"),
                    "model": image.get("model"),
                    "size": image.get("size"),
                    "source": image.get("source"),
                    "response_id": image.get("response_id"),
                },
                "metadata": {
                    "has_remote_image_url": bool(image.get("remote_image_url")),
                },
            }
        ]
        if evidence:
            artifacts.append(
                {
                    "artifact_type": "evidence_list",
                    "title": "检索证据",
                    "status": "completed",
                    "content": {
                        "results": evidence,
                        "count": len(evidence),
                        "evidence_summary": evidence_summary,
                        "rag_meta": rag_meta,
                    },
                    "metadata": {"count": len(evidence)},
                }
            )
        return artifacts
