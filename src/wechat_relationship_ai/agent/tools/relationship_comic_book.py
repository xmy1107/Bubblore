"""Composite relationship comic book generation tool."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from wechat_relationship_ai.agent.local_agent import summarize_evidence
from wechat_relationship_ai.agent.tools.base import ToolParameter, ToolResult
from wechat_relationship_ai.agent.tools.relationship_visual import RelationshipVisualTool, StorageQuery, VectorIndexLoader
from wechat_relationship_ai.services.raw_text_context_service import RawTextContextLoader


class RelationshipComicBookTool(RelationshipVisualTool):
    """Generate a small multi-page relationship comic artifact through a fixed pipeline."""

    def __init__(
        self,
        summary: dict[str, Any],
        *,
        vector_index_path: Path | str | None = None,
        vector_index_loader: VectorIndexLoader | None = None,
        rag_search_service: Any | None = None,
        storage_query: StorageQuery | None = None,
        raw_text_context_loader: RawTextContextLoader | None = None,
        image_generation_service: Any | None = None,
        max_pages: int = 4,
    ) -> None:
        super().__init__(
            summary,
            vector_index_path=vector_index_path,
            vector_index_loader=vector_index_loader,
            rag_search_service=rag_search_service,
            storage_query=storage_query,
            raw_text_context_loader=raw_text_context_loader,
            image_generation_service=image_generation_service,
        )
        self._max_pages = max(1, min(int(max_pages), 8))

    @property
    def name(self) -> str:
        return "create_relationship_comic_book"

    @property
    def description(self) -> str:
        return (
            "基于脱敏关系证据生成一本可翻页的多页关系漫画书 artifact。"
            "适合用户要求漫画书、多页分镜、绘本、关系故事、连续剧情、可翻页图册等请求。"
            "工具会先检索 RAG，再把脱敏聊天细节写进页级分镜和逐页图片提示词。"
            "page_prompts 可由文本模型为每页预先写好，用来控制每页画面。"
        )

    def get_parameters(self) -> dict[str, ToolParameter]:
        return {
            "topic": ToolParameter(
                type="string",
                description="漫画书主题，例如「冷淡到修复的过程」或「最近一次争吵后的关系故事」。",
                required=True,
            ),
            "pages": ToolParameter(
                type="integer",
                description=f"页数，范围 1-{self._max_pages}，默认 3。",
                required=False,
            ),
            "page_prompts": ToolParameter(
                type="array",
                description="文本模型为每页写好的画面提示词列表。每项应结合该页的场景、构图、动作、情绪、画风和脱敏聊天细节。",
                items={"type": "string"},
                required=False,
            ),
            "style": ToolParameter(
                type="string",
                description="统一画风，例如 modern_comic、watercolor、minimal_sticker。",
                required=False,
            ),
            "size": ToolParameter(
                type="string",
                description="每页图片尺寸，例如 1024x1024、1024x1536 或 1536x1024。",
                required=False,
            ),
        }

    async def execute(
        self,
        topic: str,
        pages: int = 3,
        page_prompts: list[str] | None = None,
        style: str = "modern_comic",
        size: str = "1024x1024",
        _progress: Any | None = None,
        **_: Any,
    ) -> ToolResult:
        try:
            topic = str(topic or "").strip()
            if not topic:
                return ToolResult(success=False, error="topic is required", metadata={"tool": self.name})
            page_count = self._page_count(pages)
            self._progress(
                _progress,
                step_id="rag",
                label="检索漫画书关系证据",
                status="running",
                tool="search_chat_history",
                detail=f"准备生成 {page_count} 页漫画书",
            )
            evidence_result = self._query_evidence(topic)
            evidence = evidence_result.get("results") or []
            evidence_summary = summarize_evidence(evidence[:6])
            self._progress(
                _progress,
                step_id="rag",
                label="检索漫画书关系证据",
                status="completed",
                tool="search_chat_history",
                matched_chunks=len(evidence),
                retrieval_mode=(evidence_result.get("meta") or {}).get("retrieval_mode"),
            )
            self._progress(
                _progress,
                step_id="storyboard",
                label="生成漫画书分镜",
                status="running",
                tool="build_comic_storyboard",
                page_count=page_count,
                style=style,
            )
            plan = self._build_comic_plan(
                topic=topic,
                evidence=evidence,
                style=style,
                page_count=page_count,
                page_prompts=page_prompts,
            )
            self._progress(
                _progress,
                step_id="storyboard",
                label="生成漫画书分镜",
                status="completed",
                tool="build_comic_storyboard",
                page_count=page_count,
                title=plan.get("title"),
            )
            generated_pages = []
            errors: list[str] = []
            for page in plan["pages"]:
                generated_pages.append(
                    self._generate_page(
                        page,
                        plan=plan,
                        size=size,
                        evidence_summary=evidence_summary,
                        errors=errors,
                        progress=_progress,
                    )
                )
            status = "failed" if generated_pages and all(page["status"] == "failed" for page in generated_pages) else "completed"
            artifact = self._comic_artifact(
                plan=plan,
                pages=generated_pages,
                evidence=evidence[:6],
                evidence_summary=evidence_summary,
                rag_meta=evidence_result.get("meta", {}),
                status=status,
                errors=errors,
            )
            artifacts = [artifact]
            if evidence:
                artifacts.append(self._evidence_artifact(evidence[:6], evidence_summary, evidence_result.get("meta", {})))
            page_prompts_output = [
                {
                    "page_no": page.get("page_no"),
                    "title": page.get("title"),
                    "prompt": ((page.get("metadata") or {}).get("image_prompt") if isinstance(page.get("metadata"), dict) else ""),
                }
                for page in generated_pages
                if isinstance(page, dict) and isinstance(page.get("metadata"), dict) and (page.get("metadata") or {}).get("image_prompt")
            ]
            intermediate_outputs = self._intermediate_outputs(
                queries=self._normalized_search_queries(topic, None),
                evidence_result=evidence_result,
                evidence_summary=evidence_summary,
                plan=plan,
                prompt="",
                image={},
            )
            if page_prompts_output:
                intermediate_outputs.append(
                    {
                        "type": "comic_page_prompts",
                        "label": "逐页图片提示词",
                        "content": {"page_prompts": page_prompts_output},
                    }
                )
            return ToolResult(
                success=True,
                data={
                    "comic_plan": plan,
                    "comic_page_prompts": page_prompts_output,
                    "intermediate_outputs": intermediate_outputs,
                    "pages": generated_pages,
                    "evidence": evidence[:6],
                    "evidence_summary": evidence_summary,
                    "rag_meta": evidence_result.get("meta", {}),
                    "artifacts": artifacts,
                    "tools_used": ["search_chat_history", "build_comic_storyboard", "generate_image"],
                    "safety": {
                        "raw_data_access": self._raw_text_context_used(evidence_result),
                        "cloud_api_used": True,
                        "relationship_evidence_used": bool(evidence),
                    },
                },
                error=None,
                metadata={
                    "tool": self.name,
                    "page_count": page_count,
                    "evidence_count": len(evidence[:6]),
                    "failed_pages": sum(1 for page in generated_pages if page["status"] == "failed"),
                },
            )
        except Exception as exc:
            self._progress(
                _progress,
                step_id="comic_book",
                label="漫画书生成失败",
                status="failed",
                error=f"{type(exc).__name__}: {exc}",
            )
            return ToolResult(
                success=False,
                error=f"Relationship comic book generation failed: {type(exc).__name__}: {exc}",
                metadata={"tool": self.name, "exception": type(exc).__name__},
            )

    def _page_count(self, pages: Any) -> int:
        try:
            requested = int(pages)
        except (TypeError, ValueError):
            requested = 3
        return max(1, min(requested, self._max_pages))

    def _build_comic_plan(
        self,
        *,
        topic: str,
        evidence: list[dict[str, Any]],
        style: str,
        page_count: int,
        page_prompts: list[str] | None = None,
    ) -> dict[str, Any]:
        base_plan = self._build_visual_plan(topic=topic, evidence=evidence, style=style)
        labels = self._narrative_labels(evidence)
        beats = self._comic_beats(labels, page_count)
        safe_page_prompts = self._safe_page_prompts(page_prompts)
        return {
            **base_plan,
            "mode": "relationship_comic_book",
            "title": self._comic_title(labels),
            "page_count": page_count,
            "pages": [
                {
                    "page_no": index,
                    "title": beat["title"],
                    "scene": beat["scene"],
                    "caption": beat["caption"],
                    "visual_goal": beat["visual_goal"],
                    "model_visual_prompt": safe_page_prompts[index - 1] if index <= len(safe_page_prompts) else "",
                }
                for index, beat in enumerate(beats, start=1)
            ],
            "page_instructions": self._comic_page_instructions(base_plan.get("evidence_context") or ""),
        }

    def _safe_page_prompts(self, value: Any) -> list[str]:
        if not isinstance(value, list):
            return []
        prompts: list[str] = []
        for item in value[: self._max_pages]:
            prompt = self._strip_meta_visual_instructions(item)
            if prompt:
                prompts.append(prompt[:1200])
        return prompts

    def _comic_beats(self, labels: list[str], page_count: int) -> list[dict[str, str]]:
        if {"coldness", "conflict"} & set(labels):
            beats = [
                ("距离感", "two adult characters in the same everyday space but emotionally distant", "有些话没有说出口。"),
                ("转折", "a quiet pause where both characters notice the pattern through body language", "停下来之后，情绪才开始被看见。"),
                ("修复", "a warmer conversation shown through posture, light, and shared space", "一次更温和的解释，打开了新的空间。"),
                ("余温", "the scene ends realistic and calm, with room for future communication", "关系没有被美化，只是多了一点可继续的余地。"),
            ]
        else:
            beats = [
                ("日常", "two adult characters sharing a small ordinary moment", "关系常常藏在细小的日常里。"),
                ("看见", "one character notices the other's feeling and responds gently", "被看见，是靠近的一种方式。"),
                ("靠近", "both characters move into a clearer shared rhythm", "理解不是突然发生的。"),
                ("继续", "an open-ended calm ending focused on gesture and atmosphere", "接下来还有很多可以好好说的话。"),
            ]
        return [
            {
                "title": title,
                "scene": scene,
                "caption": caption,
                "visual_goal": "cinematic comic page, expressive body language",
            }
            for title, scene, caption in beats[:page_count]
        ]

    def _comic_page_instructions(self, evidence_context: str) -> str:
        resolved = self._safe_evidence_context(evidence_context)
        instruction = (
            "Use the evidence cues as the primary source for each page's visual details. "
            "Turn the conversation into specific scenes, gestures, objects, settings, and emotional beats; "
            "exclude names, phone numbers, IDs, screenshots, watermarks, and legible private content."
        )
        if resolved:
            instruction += f" Visual evidence cues: {resolved}"
        return instruction

    def _comic_title(self, labels: list[str]) -> str:
        if {"coldness", "conflict"} & set(labels):
            return "关系里的距离与修复"
        if "support" in labels:
            return "被支持的日常"
        return "关系故事漫画书"

    def _generate_page(
        self,
        page: dict[str, Any],
        *,
        plan: dict[str, Any],
        size: str,
        evidence_summary: dict[str, Any],
        errors: list[str],
        progress: Any | None,
    ) -> dict[str, Any]:
        prompt = self._compose_page_prompt(page, plan)
        page_no = int(page.get("page_no") or 0)
        self._progress(
            progress,
            step_id=f"image_api_page_{page_no}",
            label=f"调用图片生成 API：第 {page_no} 页",
            status="running",
            tool="generate_image",
            page_no=page_no,
            page_count=plan.get("page_count"),
            size=size,
        )
        try:
            image = self._image_generation_service.generate(
                {
                    "prompt": self._storage_query(prompt),
                    "size": size,
                }
            )
            self._progress(
                progress,
                step_id=f"image_api_page_{page_no}",
                label=f"调用图片生成 API：第 {page_no} 页",
                status="completed",
                tool="generate_image",
                page_no=page_no,
                page_count=plan.get("page_count"),
                provider=image.get("provider"),
                model=image.get("model"),
                fallback_from_provider=image.get("fallback_from_provider"),
                source=image.get("source"),
                download_error=image.get("download_error"),
            )
            return {
                "page_no": page["page_no"],
                "title": page.get("title"),
                "status": "completed",
                "image_url": image.get("image_url"),
                "caption": page.get("caption"),
                "evidence_summary": evidence_summary,
                "metadata": {
                    "image_path": image.get("image_path"),
                    "provider": image.get("provider"),
                    "model": image.get("model"),
                    "size": image.get("size"),
                    "source": image.get("source"),
                    "response_id": image.get("response_id"),
                    "image_prompt": prompt,
                },
            }
        except Exception as exc:
            message = f"page {page['page_no']}: {type(exc).__name__}: {exc}"
            errors.append(message)
            self._progress(
                progress,
                step_id=f"image_api_page_{page_no}",
                label=f"调用图片生成 API：第 {page_no} 页",
                status="failed",
                tool="generate_image",
                page_no=page_no,
                page_count=plan.get("page_count"),
                error=message,
            )
            return {
                "page_no": page["page_no"],
                "title": page.get("title"),
                "status": "failed",
                "caption": page.get("caption"),
                "error": message,
                "evidence_summary": evidence_summary,
                "metadata": {},
            }

    def _compose_page_prompt(self, page: dict[str, Any], plan: dict[str, Any]) -> str:
        return "\n".join(
            [
                "Create one page of a relationship comic book from this structured plan.",
                f"Book title: {plan.get('title')}",
                f"Relationship type: {plan.get('relationship_type')}",
                f"Page number: {page.get('page_no')} of {plan.get('page_count')}",
                f"Page title: {page.get('title')}",
                f"Model-authored page prompt: {page.get('model_visual_prompt')}",
                f"Scene: {page.get('scene')}",
                f"Visual evidence cues: {plan.get('evidence_context')}",
                plan.get("page_instructions"),
                f"Caption intent: {page.get('caption')}",
                f"Visual goal: {page.get('visual_goal')}",
                f"Characters: {plan.get('characters')}",
                f"Style: {plan.get('style')}",
                f"Negative prompt: {plan.get('negative_prompt')}",
            ]
        )

    def _comic_artifact(
        self,
        *,
        plan: dict[str, Any],
        pages: list[dict[str, Any]],
        evidence: list[dict[str, Any]],
        evidence_summary: dict[str, Any],
        rag_meta: dict[str, Any],
        status: str,
        errors: list[str],
    ) -> dict[str, Any]:
        return {
            "artifact_type": "comic_book",
            "title": plan.get("title") or "关系故事漫画书",
            "status": status,
            "error": "; ".join(errors) if errors else None,
            "content": {
                "page_count": len(pages),
                "completed_pages": sum(1 for page in pages if page.get("status") == "completed"),
                "failed_pages": sum(1 for page in pages if page.get("status") == "failed"),
                "cover_image_url": next((page.get("image_url") for page in pages if page.get("image_url")), None),
                "comic_plan": plan,
                "evidence_summary": evidence_summary,
                "rag_meta": rag_meta,
            },
            "pages": pages,
            "safety": {
                "raw_data_access": False,
                "cloud_api_used": True,
                "relationship_evidence_used": bool(evidence),
            },
            "metadata": {
                "page_count": len(pages),
                "source": plan.get("source"),
            },
        }

    def _evidence_artifact(
        self,
        evidence: list[dict[str, Any]],
        evidence_summary: dict[str, Any],
        rag_meta: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "artifact_type": "evidence_list",
            "title": "漫画书检索证据",
            "status": "completed",
            "content": {
                "results": evidence,
                "count": len(evidence),
                "evidence_summary": evidence_summary,
                "rag_meta": rag_meta,
            },
            "metadata": {"count": len(evidence)},
        }
