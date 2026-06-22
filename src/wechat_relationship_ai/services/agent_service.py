from __future__ import annotations

import asyncio
import os
import re
from collections.abc import Callable
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

from wechat_relationship_ai.core.events import EventBus
from wechat_relationship_ai.domain.relationship_profile import profile_from_payload
from wechat_relationship_ai.services.rag_search_service import RagSearchService
from wechat_relationship_ai.services.raw_text_context_service import RawTextContextLoader
from wechat_relationship_ai.stores.artifact_stores import AgentArtifactStore
from wechat_relationship_ai.stores.run_stores import AgentRunStore


VectorIndexLoader = Callable[[], tuple[dict[str, Any], list[dict[str, Any]], str, Any]]
StorageQuery = Callable[[str], str]
PathProvider = Callable[[], Path]
ARTIFACT_TYPES = {
    "chart",
    "evidence_list",
    "image",
    "report",
    "comic_book",
    "slide_deck",
    "pptx_export",
}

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


def normalize_text_answer(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(str(item) for item in value if item is not None)
    if value is None:
        return ""
    return str(value)


def safe_agent_artifact_id(value: str) -> str:
    return "".join(char for char in value if char.isalnum() or char in {"_", "-"})


def agent_artifact_ref(artifact: dict[str, Any]) -> dict[str, Any]:
    return {
        "artifact_id": artifact.get("artifact_id"),
        "artifact_type": artifact.get("artifact_type"),
        "title": artifact.get("title"),
        "status": artifact.get("status"),
    }


def agent_artifacts_from_local_result(
    local_result: dict[str, Any],
    *,
    run_id: str | None = None,
) -> list[dict[str, Any]]:
    base_id = safe_agent_artifact_id(run_id or "agent_run") or "agent_run"
    artifacts: list[dict[str, Any]] = []

    explicit = local_result.get("artifacts")
    if isinstance(explicit, list):
        for index, item in enumerate(explicit, start=1):
            if not isinstance(item, dict) or item.get("artifact_type") not in ARTIFACT_TYPES:
                continue
            if not item.get("content") and not item.get("pages"):
                continue
            artifact = dict(item)
            artifact.setdefault("artifact_id", f"{base_id}_{artifact['artifact_type']}_{index}")
            artifact.setdefault("status", "completed")
            artifacts.append(artifact)

    charts = local_result.get("charts") if isinstance(local_result.get("charts"), list) else []
    chart = local_result.get("chart") if isinstance(local_result.get("chart"), dict) else None
    if chart and chart not in charts:
        charts = [chart, *charts]
    for index, chart_item in enumerate(charts, start=1):
        if not isinstance(chart_item, dict):
            continue
        artifacts.append(
            {
                "artifact_id": f"{base_id}_chart_{index}",
                "artifact_type": "chart",
                "title": str(chart_item.get("title") or "Agent 图表"),
                "status": "completed",
                "content": {"chart": chart_item},
                "metadata": {
                    "kind": chart_item.get("kind"),
                    "points_count": len(chart_item.get("points") or []),
                    "series_count": len(chart_item.get("series") or []),
                },
            }
        )

    images = local_result.get("images") if isinstance(local_result.get("images"), list) else []
    for index, image in enumerate(images, start=1):
        if not isinstance(image, dict):
            continue
        artifacts.append(
            {
                "artifact_id": f"{base_id}_image_{index}",
                "artifact_type": "image",
                "title": str(image.get("title") or "生成图片"),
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
        )

    evidence = local_result.get("evidence") if isinstance(local_result.get("evidence"), list) else []
    if evidence:
        artifacts.append(
            {
                "artifact_id": f"{base_id}_evidence_1",
                "artifact_type": "evidence_list",
                "title": "检索证据",
                "status": "completed",
                "content": {
                    "results": evidence,
                    "count": len(evidence),
                    "evidence_summary": local_result.get("evidence_summary") or {},
                    "rag_meta": local_result.get("rag_meta") or {},
                },
                "metadata": {
                    "count": len(evidence),
                },
            }
        )

    return dedupe_agent_artifacts(artifacts)


def dedupe_agent_artifacts(artifacts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    deduped: list[dict[str, Any]] = []
    seen: set[str] = set()
    for artifact in artifacts:
        key = str(artifact.get("artifact_id") or "") or repr(
            (artifact.get("artifact_type"), artifact.get("title"), artifact.get("content"))
        )
        if key in seen:
            continue
        seen.add(key)
        deduped.append(artifact)
    return deduped


def load_agent_artifacts(
    local_result: dict[str, Any],
    *,
    artifact_store: AgentArtifactStore | None = None,
    run_id: str | None = None,
) -> list[dict[str, Any]]:
    refs = local_result.get("artifacts") if isinstance(local_result.get("artifacts"), list) else []
    artifact_ids = local_result.get("artifact_ids") if isinstance(local_result.get("artifact_ids"), list) else []
    ids = [
        str(item)
        for item in artifact_ids
        if str(item).strip()
    ]
    ids.extend(
        str(item.get("artifact_id"))
        for item in refs
        if isinstance(item, dict) and item.get("artifact_id")
    )
    loaded: list[dict[str, Any]] = []
    if artifact_store is not None:
        for artifact_id in ids:
            try:
                loaded.append(artifact_store.read(artifact_id))
            except (FileNotFoundError, ValueError):
                continue
    if loaded:
        return dedupe_agent_artifacts(loaded)
    if artifact_store is not None and refs:
        return [item for item in refs if isinstance(item, dict)]
    return agent_artifacts_from_local_result(local_result, run_id=run_id)


def agent_run_response(
    record: dict[str, Any],
    *,
    artifact_store: AgentArtifactStore | None = None,
) -> dict[str, Any]:
    from wechat_relationship_ai.agent.local_agent import build_agent_chat_ack, build_agent_followups

    local_result = record.get("local_result") if isinstance(record.get("local_result"), dict) else {}
    llm_brief = record.get("llm_brief") if isinstance(record.get("llm_brief"), dict) else {}
    messages = record.get("messages") if isinstance(record.get("messages"), list) else []
    latest_assistant = next(
        (
            str(message.get("content") or "")
            for message in reversed(messages)
            if isinstance(message, dict) and message.get("role") == "assistant"
        ),
        "",
    )
    workspace_answer = normalize_text_answer(llm_brief.get("answer") or local_result.get("answer"))
    fallback_answer = build_agent_chat_ack(local_result)
    answer = latest_assistant if latest_assistant and len(latest_assistant) <= 80 and "\n" not in latest_assistant else fallback_answer
    display_messages: list[dict[str, Any]] = []
    followups = llm_brief.get("followups") or local_result.get("followups") or build_agent_followups(local_result)
    for message in messages:
        if not isinstance(message, dict):
            continue
        display_message = dict(message)
        if display_message.get("role") == "assistant":
            content = str(display_message.get("content") or "")
            if len(content) > 80 or "\n" in content:
                display_message["content"] = answer
            if followups and not display_message.get("followups"):
                display_message["followups"] = followups[:3]
        display_messages.append(display_message)
    source = str(
        record.get("source")
        or local_result.get("source")
        or ("image" if local_result.get("intent") == "image_generation" else "llm" if llm_brief else "local")
    )
    artifacts = load_agent_artifacts(
        local_result,
        artifact_store=artifact_store,
        run_id=str(record.get("run_id") or ""),
    )
    workspace_items = agent_workspace_items_from_record(
        record,
        artifact_store=artifact_store,
    )
    return {
        **record,
        "run_id": record.get("run_id"),
        "created_at": record.get("created_at"),
        "messages": display_messages,
        "source": source,
        "answer": answer,
        "workspace_answer": workspace_answer,
        "followups": followups,
        "caveats": llm_brief.get("caveats") or local_result.get("caveats") or [],
        "charts": local_result.get("charts") or ([] if not local_result.get("chart") else [local_result.get("chart")]),
        "images": local_result.get("images") or [],
        "artifacts": artifacts,
        "workspace_items": workspace_items,
        "evidence": local_result.get("evidence") or [],
        "evidence_summary": local_result.get("evidence_summary") or {},
        "tools_used": local_result.get("tools_used") or [],
        "safety": local_result.get("safety") or {},
        "rag_meta": local_result.get("rag_meta") or record.get("rag_meta") or {},
        "runtime_messages": record.get("runtime_messages") or local_result.get("runtime_messages") or [],
        "intermediate_outputs": record.get("intermediate_outputs")
        or local_result.get("intermediate_outputs")
        or (record.get("final_response") or {}).get("intermediate_outputs")
        or [],
        "activity": record.get("activity")
        or local_result.get("activity")
        or (record.get("final_response") or {}).get("activity")
        or agent_activity_from_local_result(local_result, source=source),
        "final_response": record.get("final_response") or {},
        "image_plan": local_result.get("image_plan"),
        "image_prompt": local_result.get("image_prompt"),
        "image_error": local_result.get("image_error"),
    }


def agent_workspace_items_from_record(
    record: dict[str, Any],
    *,
    artifact_store: AgentArtifactStore | None = None,
) -> list[dict[str, Any]]:
    raw_items = record.get("workspace_items") if isinstance(record.get("workspace_items"), list) else []
    items: list[dict[str, Any]] = []
    for index, item in enumerate(raw_items):
        if not isinstance(item, dict):
            continue
        payload = item.get("payload") if isinstance(item.get("payload"), dict) else {}
        local_like = dict(payload)
        artifacts = load_agent_artifacts(
            local_like,
            artifact_store=artifact_store,
            run_id=str(item.get("run_id") or record.get("run_id") or ""),
        )
        if artifacts:
            local_like["artifacts"] = artifacts
        items.append(
            {
                **item,
                "id": item.get("id") or f"{record.get('run_id') or 'agent_run'}_{index + 1}",
                "title": item.get("title") or f"工作区结果 {index + 1}",
                "status": item.get("status") or local_like.get("status") or "completed",
                "payload": local_like,
            }
        )
    return items


def agent_activity_from_local_result(local_result: dict[str, Any], *, source: str | None = None) -> list[dict[str, Any]]:
    activity: list[dict[str, Any]] = []
    error = local_result.get("image_error") or local_result.get("llm_error")
    activity.append(
        {
            "type": "thinking",
            "label": "开始运行 Agent",
            "status": "completed",
        }
    )
    for tool in local_result.get("tools_used") or []:
        tool_name = str(tool)
        if not tool_name:
            continue
        failed = bool(error and tool_name in {"generate_image", "vision_image_understanding"})
        activity.append(
            {
                "type": "tool_result",
                "label": f"{'工具失败' if failed else '完成工具'}：{tool_name}",
                "tool": tool_name,
                "status": "failed" if failed else "completed",
                "success": not failed,
            }
        )
    artifacts = local_result.get("artifacts") if isinstance(local_result.get("artifacts"), list) else []
    if artifacts:
        artifact_types = [
            str(item.get("artifact_type"))
            for item in artifacts
            if isinstance(item, dict) and item.get("artifact_type")
        ]
        activity.append(
            {
                "type": "artifact",
                "label": "生成工作区产物",
                "status": "completed",
                "artifact_count": len(artifacts),
                "artifact_types": artifact_types[:6],
            }
        )
    effective_source = str(source or local_result.get("source") or "")
    if "fallback" in effective_source:
        activity.append(
            {
                "type": "fallback",
                "label": "已使用 fallback 路径返回",
                "status": "completed",
                "source": effective_source,
            }
        )
    if error:
        activity.append(
            {
                "type": "error",
                "label": "运行过程中出现错误",
                "status": "failed",
                "error": str(error),
            }
        )
    return activity


class AgentService:
    def __init__(
        self,
        *,
        vector_index_loader: VectorIndexLoader,
        storage_query: StorageQuery,
        raw_output_dir: PathProvider,
        rag_search_service: RagSearchService,
        image_generation_service: Any | None = None,
        raw_text_context_loader: RawTextContextLoader | None = None,
        run_store: AgentRunStore | None = None,
        artifact_store: AgentArtifactStore | None = None,
        tool_registry_builder: Callable[[dict[str, Any]], Any] | None = None,
        event_bus: EventBus | None = None,
        executor_factory: Callable[[Any, Any, int, int, int], Any] | None = None,
        run_dir: PathProvider | None = None,
    ) -> None:
        self._vector_index_loader = vector_index_loader
        self._storage_query = storage_query
        self._raw_output_dir = raw_output_dir
        self._rag_search_service = rag_search_service
        self._image_generation_service = image_generation_service
        self._raw_text_context_loader = raw_text_context_loader
        self._tool_registry_builder = tool_registry_builder
        self._event_bus = event_bus or EventBus()
        self._executor_factory = executor_factory
        if run_store is None and run_dir is None:
            raise ValueError("run_store or run_dir is required")
        self._run_store = run_store or AgentRunStore(run_dir() if run_dir else None)
        self._artifact_store = artifact_store

    def run(self, payload: dict[str, Any], summary: dict[str, Any]) -> dict[str, Any]:
        from wechat_relationship_ai.agent.local_agent import build_agent_brief_with_llm_auto_fallback, infer_intent, run_local_agent
        from wechat_relationship_ai.pk.pk_simulator import simulate_pk

        task = str(payload.get("task") or payload.get("query") or "").strip()
        if not task:
            raise ValueError("task is required")
        intent = infer_intent(task)
        if intent == "image_generation":
            request_id = str(payload.get("run_id") or f"agent_image_{os.urandom(6).hex()}")
            image_context = self._prepare_image_generation_context(task, payload, summary)
            try:
                result = self._generate_image_result(
                    task,
                    payload,
                    request_id=request_id,
                    image_context=image_context,
                )
            except Exception as exc:
                result = self._image_generation_failure_result(
                    task,
                    payload,
                    exc,
                    request_id=request_id,
                    image_context=image_context,
                )
            result["rag_meta"] = image_context["rag_meta"]
            result["activity"] = agent_activity_from_local_result(result, source=result.get("source") or result.get("intent"))
            return result
        evidence_result = self._hybrid_evidence(task, payload, summary)
        evidence = evidence_result["results"]
        pk_result = simulate_pk(task, evidence, summary) if intent == "pk" else None
        result = run_local_agent(task, summary, evidence=evidence, pk_result=pk_result)
        result.setdefault("safety", {})["raw_data_access"] = self._raw_text_context_used(evidence_result)
        if payload.get("use_llm"):
            from wechat_relationship_ai.agent.config_files import model_selection

            config_provider, config_model = model_selection("agent")
            provider = payload.get("provider") or config_provider
            selected_model = payload.get("model") or config_model
            try:
                brief = build_agent_brief_with_llm_auto_fallback(
                    task=self._storage_query(task),
                    local_result=result,
                    provider=str(provider) if provider else None,
                    model=str(selected_model) if selected_model else None,
                    raw_output_dir=self._raw_output_dir(),
                )
                result["llm_brief"] = brief.model_dump()
                result["safety"]["cloud_api_used"] = True
            except Exception as exc:
                result["llm_error"] = str(exc)
        result["rag_meta"] = evidence_result.get("meta", {})
        result["activity"] = agent_activity_from_local_result(result, source="local")
        return result

    def list_runs(self, *, limit: int = 30) -> dict[str, Any]:
        return {"runs": self._run_store.list(limit=limit)}

    def run_detail(self, run_id: str) -> dict[str, Any] | None:
        try:
            record = self._run_store.read(run_id)
        except FileNotFoundError:
            return None
        return agent_run_response(record, artifact_store=self._artifact_store)

    def delete_run(self, run_id: str) -> bool:
        deleted = self._run_store.delete(run_id)
        if deleted and self._artifact_store is not None:
            for artifact in self._artifact_store.list(run_id=run_id, limit=500):
                artifact_id = artifact.get("artifact_id")
                if isinstance(artifact_id, str):
                    self._artifact_store.delete(artifact_id)
        return deleted

    def retry_comic_page(
        self,
        artifact_id: str,
        page_no: int,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if self._artifact_store is None:
            raise ValueError("agent artifact store is not configured")
        payload = payload or {}
        artifact = self._artifact_store.read(artifact_id)
        if artifact.get("artifact_type") != "comic_book":
            raise ValueError("artifact is not a comic_book")
        pages = artifact.get("pages") if isinstance(artifact.get("pages"), list) else []
        try:
            requested_page_no = int(page_no)
        except (TypeError, ValueError) as exc:
            raise ValueError("page_no must be an integer") from exc
        page_index = next(
            (
                index
                for index, page in enumerate(pages)
                if isinstance(page, dict) and int(page.get("page_no") or index + 1) == requested_page_no
            ),
            -1,
        )
        if page_index < 0:
            raise ValueError(f"comic page not found: {requested_page_no}")
        content = artifact.get("content") if isinstance(artifact.get("content"), dict) else {}
        plan = content.get("comic_plan") if isinstance(content.get("comic_plan"), dict) else {}
        plan_pages = plan.get("pages") if isinstance(plan.get("pages"), list) else []
        plan_page = next(
            (
                item
                for index, item in enumerate(plan_pages)
                if isinstance(item, dict) and int(item.get("page_no") or index + 1) == requested_page_no
            ),
            pages[page_index],
        )
        size = str(
            payload.get("size")
            or (pages[page_index].get("metadata") or {}).get("size")
            or "1024x1024"
        )
        prompt = self._compose_retry_comic_page_prompt(plan_page, plan)
        image_payload: dict[str, Any] = {
            "prompt": self._storage_query(prompt),
            "size": size,
            "request_id": f"{artifact_id}_page_{requested_page_no}_retry",
        }
        if payload.get("provider"):
            image_payload["provider"] = payload.get("provider")
        if payload.get("model"):
            image_payload["model"] = payload.get("model")

        try:
            image = self._image_service().generate(image_payload)
        except Exception as exc:
            public_error = self._public_error_message(exc)
            updated_page = {
                **pages[page_index],
                "status": "failed",
                "error": public_error,
                "metadata": {
                    **(pages[page_index].get("metadata") if isinstance(pages[page_index].get("metadata"), dict) else {}),
                    "retry_failed": True,
                },
            }
            pages[page_index] = updated_page
            updated = self._update_comic_artifact_after_page_retry(
                artifact,
                pages=pages,
                error=public_error,
            )
            return {
                "success": False,
                "artifact": updated,
                "page": updated_page,
                "activity": [
                    {"type": "thinking", "label": "开始重试漫画页", "status": "completed"},
                    {
                        "type": "tool_result",
                        "label": "工具失败：generate_image",
                        "tool": "generate_image",
                        "status": "failed",
                        "success": False,
                    },
                    {
                        "type": "error",
                        "label": "漫画页重试失败",
                        "status": "failed",
                        "error": public_error,
                    },
                ],
            }

        updated_page = {
            **pages[page_index],
            "status": "completed",
            "image_url": image.get("image_url"),
            "error": None,
            "metadata": {
                **(pages[page_index].get("metadata") if isinstance(pages[page_index].get("metadata"), dict) else {}),
                "image_path": image.get("image_path"),
                "provider": image.get("provider"),
                "model": image.get("model"),
                "size": image.get("size"),
                "source": image.get("source"),
                "response_id": image.get("response_id"),
                "retried": True,
            },
        }
        pages[page_index] = updated_page
        updated = self._update_comic_artifact_after_page_retry(artifact, pages=pages, error=None)
        return {
            "success": True,
            "artifact": updated,
            "page": updated_page,
            "activity": [
                {"type": "thinking", "label": "开始重试漫画页", "status": "completed"},
                {
                    "type": "tool_result",
                    "label": "完成工具：generate_image",
                    "tool": "generate_image",
                    "status": "completed",
                    "success": True,
                },
                {
                    "type": "artifact",
                    "label": "更新漫画书页面",
                    "status": updated.get("status") or "completed",
                    "artifact_id": updated.get("artifact_id"),
                    "artifact_type": updated.get("artifact_type"),
                },
            ],
        }

    def _compose_retry_comic_page_prompt(self, page: dict[str, Any], plan: dict[str, Any]) -> str:
        return "\n".join(
            [
                "Create one page of a relationship comic book from this structured plan.",
                f"Book title: {plan.get('title')}",
                f"Relationship type: {plan.get('relationship_type')}",
                f"Page number: {page.get('page_no')} of {plan.get('page_count')}",
                f"Page title: {page.get('title')}",
                f"Scene: {page.get('scene')}",
                f"Caption intent: {page.get('caption')}",
                f"Visual goal: {page.get('visual_goal')}",
                f"Characters: {plan.get('characters')}",
                f"Style: {plan.get('style')}",
                f"Negative prompt: {plan.get('negative_prompt')}",
            ]
        )

    def _update_comic_artifact_after_page_retry(
        self,
        artifact: dict[str, Any],
        *,
        pages: list[dict[str, Any]],
        error: str | None,
    ) -> dict[str, Any]:
        if self._artifact_store is None:
            raise ValueError("agent artifact store is not configured")
        completed_pages = sum(1 for page in pages if page.get("status") == "completed")
        failed_pages = sum(1 for page in pages if page.get("status") == "failed")
        content = artifact.get("content") if isinstance(artifact.get("content"), dict) else {}
        content = {
            **content,
            "page_count": len(pages),
            "completed_pages": completed_pages,
            "failed_pages": failed_pages,
            "cover_image_url": next((page.get("image_url") for page in pages if page.get("image_url")), None),
        }
        updated_artifact = {
            **artifact,
            "status": "failed" if failed_pages and completed_pages == 0 else "completed",
            "error": error if failed_pages else None,
            "content": content,
            "pages": pages,
        }
        return self._artifact_store.update(str(artifact["artifact_id"]), updated_artifact)

    def _use_v2_chat(self, payload: dict[str, Any], *, has_attachments: bool = False) -> bool:
        if self._tool_registry_builder is None:
            return False
        if payload.get("use_v2") is True:
            return True
        if payload.get("use_v2") is False:
            return False
        env_value = os.environ.get("WECHAT_AI_AGENT_CHAT_V2", "").strip().lower()
        return env_value not in {"0", "false", "no", "off", "legacy"}

    def _build_v2_runtime(self) -> Any:
        from wechat_relationship_ai.agent.runtime import AgentRuntime

        if self._tool_registry_builder is None:
            raise ValueError("v2 agent runtime is not configured")
        return AgentRuntime(
            tool_registry_builder=self._tool_registry_builder,
            agent_raw_output_dir=self._raw_output_dir,
            event_bus=self._event_bus,
            artifact_store=self._artifact_store,
            executor_factory=self._executor_factory,
        )

    def _run_async(self, awaitable: Any) -> Any:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(awaitable)
        raise RuntimeError("AgentService.chat(use_v2=True) cannot run inside an active event loop")

    def _chat_v2(
        self,
        payload: dict[str, Any],
        summary: dict[str, Any],
        *,
        task: str,
        messages: list[dict[str, Any]],
        attachments: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        run_id = safe_agent_artifact_id(str(payload.get("run_id") or "")) or os.urandom(6).hex()
        runtime_payload = {
            **{key: value for key, value in payload.items() if key not in {"messages", "attachments"}},
            "input": task,
            "run_id": run_id,
        }
        if attachments:
            runtime_payload["attachments"] = attachments
        final = self._run_async(
            self._build_v2_runtime().run_final(
                runtime_payload,
                summary,
                messages=messages,
            )
        )
        local_result = self._v2_local_result(final)
        llm_brief = {
            "answer": final.get("workspace_answer") or final.get("answer") or "",
            "followups": final.get("followups") or [],
            "caveats": final.get("caveats") or [],
        }
        self._run_store.create(
            messages=final.get("messages") or messages,
            local_result=local_result,
            llm_brief=llm_brief,
            run_id=run_id,
            source=final.get("source") or "v2",
            runtime_messages=final.get("runtime_messages") or [],
            activity=final.get("activity") or [],
            final_response=final,
        )
        return {
            "run_id": run_id,
            "source": final.get("source") or "v2",
            "answer": final.get("answer") or "",
            "workspace_answer": final.get("workspace_answer") or final.get("answer") or "",
            "messages": final.get("messages") or [],
            "followups": final.get("followups") or [],
            "caveats": final.get("caveats") or [],
            "charts": final.get("charts") or [],
            "images": final.get("images") or [],
            "artifacts": final.get("artifacts") or [],
            "evidence": final.get("evidence") or [],
            "evidence_summary": final.get("evidence_summary") or {},
            "tools_used": final.get("tools_used") or [],
            "intent": "v2",
            "available_tools": [],
            "unsupported_request": False,
            "safety": final.get("safety") or {},
            "provider": payload.get("provider"),
            "model": payload.get("model"),
            "rag_meta": final.get("rag_meta") or {},
            "intermediate_outputs": final.get("intermediate_outputs") or [],
            "activity": final.get("activity") or [],
            "status": final.get("status") or "completed",
            "error": final.get("error"),
            "schema_version": final.get("schema_version"),
        }

    async def chat_events(self, payload: dict[str, Any], summary: dict[str, Any]) -> AsyncIterator[dict[str, Any]]:
        from wechat_relationship_ai.agent.local_agent import build_agent_task_from_messages

        messages = payload.get("messages") or []
        if not isinstance(messages, list):
            raise ValueError("messages must be a list")
        task = build_agent_task_from_messages(messages, payload.get("task"))
        if not task:
            raise ValueError("task or user message is required")
        if self._needs_long_task_confirmation(task, payload):
            yield {
                "event": "agent.final",
                "request_id": None,
                "final": self._long_task_confirmation_result(task),
            }
            return
        attachments = self._image_attachments(payload.get("attachments"))
        if not self._use_v2_chat(payload, has_attachments=bool(attachments)):
            raise ValueError("v2 agent runtime is not configured")

        sanitized_messages = self._sanitize_messages(messages)
        run_id = safe_agent_artifact_id(str(payload.get("run_id") or "")) or os.urandom(6).hex()
        runtime_payload = {
            **{key: value for key, value in payload.items() if key not in {"messages", "attachments"}},
            "input": task,
            "run_id": run_id,
        }
        if attachments:
            runtime_payload["attachments"] = attachments
        runtime = self._build_v2_runtime()
        events: list[dict[str, Any]] = []
        async for event in runtime.run_events(runtime_payload, summary):
            events.append(event)
            yield event

        final_model = runtime._final_response_from_events(  # noqa: SLF001 - service owns the runtime boundary here.
            events,
            user_input=task,
            messages=sanitized_messages,
        )
        final = final_model.model_dump(mode="json", exclude_none=True)
        local_result = self._v2_local_result(final)
        llm_brief = {
            "answer": final.get("workspace_answer") or final.get("answer") or "",
            "followups": final.get("followups") or [],
            "caveats": final.get("caveats") or [],
        }
        self._run_store.create(
            messages=final.get("messages") or sanitized_messages,
            local_result=local_result,
            llm_brief=llm_brief,
            run_id=run_id,
            source=final.get("source") or "v2",
            runtime_messages=final.get("runtime_messages") or [],
            activity=final.get("activity") or [],
            final_response=final,
        )
        yield {
            "event": "agent.final",
            "request_id": run_id,
            "final": final,
        }

    def _v2_local_result(self, final: dict[str, Any]) -> dict[str, Any]:
        artifacts = [agent_artifact_ref(item) for item in final.get("artifacts") or [] if isinstance(item, dict)]
        return {
            "task": "",
            "intent": "v2",
            "source": final.get("source") or "v2",
            "answer": [final.get("workspace_answer") or final.get("answer") or ""],
            "charts": final.get("charts") or [],
            "images": final.get("images") or [],
            "artifacts": artifacts,
            "artifact_ids": [
                artifact["artifact_id"]
                for artifact in artifacts
                if isinstance(artifact, dict) and artifact.get("artifact_id")
            ],
            "evidence": final.get("evidence") or [],
            "evidence_summary": final.get("evidence_summary") or {},
            "tools_used": final.get("tools_used") or [],
            "available_tools": [],
            "unsupported_request": False,
            "safety": final.get("safety") or {},
            "rag_meta": final.get("rag_meta") or {},
            "runtime_messages": final.get("runtime_messages") or [],
            "intermediate_outputs": final.get("intermediate_outputs") or [],
            "activity": final.get("activity") or [],
            "status": final.get("status") or "completed",
            "error": final.get("error"),
            "followups": final.get("followups") or [],
        }

    def chat(self, payload: dict[str, Any], summary: dict[str, Any]) -> dict[str, Any]:
        from wechat_relationship_ai.agent.local_agent import (
            attachment_display_items,
            build_agent_chat_ack,
            build_agent_chat_answer,
            build_agent_followups,
            build_agent_task_from_messages,
            build_agent_vision_answer,
            infer_intent,
            latest_user_message,
            run_local_agent,
        )
        from wechat_relationship_ai.agent.config_files import model_selection
        from wechat_relationship_ai.pk.pk_simulator import simulate_pk

        messages = payload.get("messages") or []
        if not isinstance(messages, list):
            raise ValueError("messages must be a list")
        task = build_agent_task_from_messages(messages, payload.get("task"))
        display_task = latest_user_message(messages) or task
        if not task:
            raise ValueError("task or user message is required")
        if self._needs_long_task_confirmation(task, payload):
            return self._long_task_confirmation_result(task)
        run_id = str(payload.get("run_id") or os.urandom(6).hex())
        attachments = self._image_attachments(payload.get("attachments"))
        sanitized_messages = self._sanitize_messages(messages)
        if self._use_v2_chat(payload, has_attachments=bool(attachments)):
            return self._chat_v2(
                payload,
                summary,
                task=task,
                messages=sanitized_messages,
                attachments=attachments,
            )
        intent = infer_intent(task)
        if intent == "image_generation":
            return self._chat_image(
                payload,
                sanitized_messages,
                prompt=display_task or task,
                evidence_task=task,
                summary=summary,
                run_id=run_id,
            )
        if attachments:
            config_provider, config_model = model_selection("agent")
            provider = payload.get("provider") or config_provider
            selected_model = payload.get("model") or config_model
            try:
                brief = build_agent_vision_answer(
                    task=self._storage_query(task),
                    messages=sanitized_messages,
                    attachments=attachments,
                    provider=str(provider) if provider else None,
                    model=str(selected_model) if selected_model else None,
                    raw_output_dir=self._raw_output_dir(),
                    run_id=run_id,
                    profile_payload=summary.get("relationship_profile") if isinstance(summary, dict) else None,
                )
                llm_brief = brief.model_dump()
                followups = llm_brief.get("followups") or ["继续追问这张图", "把图片里的重点转成行动建议", "结合聊天记录再分析一遍"]
                local_result = self._image_understanding_result(
                    task=display_task or task,
                    attachments=attachment_display_items(attachments),
                    llm_brief=llm_brief,
                )
                local_result["followups"] = followups
                artifacts = self._attach_artifacts(local_result, run_id=run_id)
                activity = agent_activity_from_local_result(local_result, source="vision")
                assistant_message: dict[str, Any] = {
                    "role": "assistant",
                    "content": "看到了，图片分析放工作区了。",
                    "followups": followups,
                }
                run_record = self._run_store.create(
                    messages=[*sanitized_messages, assistant_message],
                    local_result=local_result,
                    llm_brief=llm_brief,
                    run_id=run_id,
                    source="vision",
                    activity=activity,
                )
                return {
                    "run_id": run_record["run_id"],
                    "source": "vision",
                    "answer": assistant_message["content"],
                    "workspace_answer": llm_brief.get("answer", ""),
                    "messages": run_record.get("messages", []),
                    "followups": followups,
                    "caveats": llm_brief.get("caveats", []),
                    "charts": [],
                    "artifacts": artifacts,
                    "evidence": [],
                    "evidence_summary": local_result.get("evidence_summary", {}),
                    "tools_used": local_result.get("tools_used", []),
                    "intent": local_result.get("intent"),
                    "available_tools": local_result.get("available_tools", []),
                    "unsupported_request": False,
                    "safety": local_result.get("safety", {}),
                    "provider": provider,
                    "model": selected_model,
                    "rag_meta": self._skipped_evidence("image_attachment")["meta"],
                    "activity": activity,
                }
            except Exception as exc:
                local_result = self._image_understanding_result(
                    task=display_task or task,
                    attachments=attachment_display_items(attachments),
                    llm_error=str(exc),
                )
                followups = ["换一个支持视觉的 Agent 模型", "只根据图片文字描述再问一次", "重新上传更清晰的图片"]
                assistant_message = {
                    "role": "assistant",
                    "content": "图片已收到，但当前模型没有成功理解图片。",
                    "followups": followups,
                }
                artifacts = self._attach_artifacts(local_result, run_id=run_id)
                activity = agent_activity_from_local_result(local_result, source="vision_fallback")
                run_record = self._run_store.create(
                    messages=[*sanitized_messages, assistant_message],
                    local_result=local_result,
                    llm_brief=None,
                    run_id=run_id,
                    source="vision_fallback",
                    activity=activity,
                )
                return {
                    "run_id": run_record["run_id"],
                    "source": "vision_fallback",
                    "answer": assistant_message["content"],
                    "workspace_answer": "\n".join(local_result.get("answer", [])),
                    "messages": run_record.get("messages", []),
                    "followups": followups,
                    "caveats": ["当前 Agent 文本模型可能不支持图片输入，或图片过大/格式不受支持。"],
                    "charts": [],
                    "artifacts": artifacts,
                    "evidence": [],
                    "evidence_summary": local_result.get("evidence_summary", {}),
                    "tools_used": local_result.get("tools_used", []),
                    "intent": local_result.get("intent"),
                    "available_tools": local_result.get("available_tools", []),
                    "unsupported_request": False,
                    "safety": local_result.get("safety", {}),
                    "provider": provider,
                    "model": selected_model,
                    "rag_meta": self._skipped_evidence("image_attachment")["meta"],
                    "activity": activity,
                }
        evidence_result = self._hybrid_evidence(task, payload, summary)
        evidence = evidence_result["results"]
        pk_result = simulate_pk(task, evidence, summary) if intent == "pk" else None
        local_result = run_local_agent(task, summary, evidence=evidence, pk_result=pk_result)
        local_result.setdefault("safety", {})["raw_data_access"] = self._raw_text_context_used(evidence_result)
        local_result["rag_meta"] = evidence_result.get("meta", {})

        config_provider, config_model = model_selection("agent")
        provider = payload.get("provider") or config_provider
        selected_model = payload.get("model") or config_model
        llm_brief: dict[str, Any] | None = None
        source = "local"
        if payload.get("use_llm", True):
            try:
                brief = build_agent_chat_answer(
                    task=self._storage_query(task),
                    messages=sanitized_messages,
                    local_result=local_result,
                    provider=str(provider) if provider else None,
                    model=str(selected_model) if selected_model else None,
                    raw_output_dir=self._raw_output_dir(),
                    run_id=run_id,
                )
                llm_brief = brief.model_dump()
                local_result["safety"]["cloud_api_used"] = True
                source = "llm"
            except Exception as exc:
                local_result["llm_error"] = str(exc)
                source = "local_fallback"
        workspace_answer = llm_brief.get("answer") if llm_brief else "\n".join(local_result.get("answer", []))
        answer = build_agent_chat_ack(local_result)
        followups = (llm_brief or {}).get("followups") or build_agent_followups(local_result)
        local_result["followups"] = followups
        artifacts = self._attach_artifacts(local_result, run_id=run_id)
        activity = agent_activity_from_local_result(local_result, source=source)
        assistant_message: dict[str, Any] = {"role": "assistant", "content": answer, "followups": followups}
        stored_messages = sanitized_messages or [{"role": "user", "content": display_task}]
        stored_messages = [*stored_messages, assistant_message]
        run_record = self._run_store.create(
            messages=stored_messages,
            local_result=local_result,
            llm_brief=llm_brief,
            run_id=run_id,
            source=source,
            activity=activity,
        )
        return {
            "run_id": run_record["run_id"],
            "source": source,
            "answer": answer,
            "workspace_answer": workspace_answer,
            "messages": run_record.get("messages", []),
            "followups": followups,
            "caveats": (llm_brief or {}).get("caveats", []),
            "charts": local_result.get("charts", []),
            "artifacts": artifacts,
            "evidence": local_result.get("evidence", []),
            "evidence_summary": local_result.get("evidence_summary", {}),
            "tools_used": local_result.get("tools_used", []),
            "intent": local_result.get("intent"),
            "available_tools": local_result.get("available_tools", []),
            "unsupported_request": local_result.get("unsupported_request", False),
            "safety": local_result.get("safety", {}),
            "provider": provider,
            "model": selected_model,
            "rag_meta": evidence_result.get("meta", {}),
            "activity": activity,
        }

    def _chat_image(
        self,
        payload: dict[str, Any],
        messages: list[dict[str, Any]],
        *,
        prompt: str,
        evidence_task: str,
        summary: dict[str, Any],
        run_id: str,
    ) -> dict[str, Any]:
        image_context = self._prepare_image_generation_context(evidence_task, payload, summary)
        try:
            local_result = self._generate_image_result(
                prompt,
                payload,
                request_id=run_id,
                image_context=image_context,
            )
            source = "image"
            assistant_content = "图片生成好了，放工作区了。"
            caveats: list[str] = []
            followups = [
                "换一个风格再生成",
                "把这个画面拆成三格分镜",
                "基于这张图写一段说明",
            ]
        except Exception as exc:
            local_result = self._image_generation_failure_result(
                prompt,
                payload,
                exc,
                request_id=run_id,
                image_context=image_context,
            )
            source = "image_fallback"
            assistant_content = "图片生成失败，原因和检查项放工作区了。"
            caveats = ["图片生成调用失败；这通常是图片模型、Provider、API Key 或兼容接口不支持导致的。"]
            followups = [
                "检查图片生成模型配置",
                "换一个图片模型再试",
                "把漫画需求改成分镜脚本",
            ]
        local_result["followups"] = followups
        artifacts = self._attach_artifacts(local_result, run_id=run_id)
        activity = agent_activity_from_local_result(local_result, source=source)
        assistant_message: dict[str, Any] = {
            "role": "assistant",
            "content": assistant_content,
            "followups": followups,
        }
        stored_messages = [*messages, assistant_message]
        run_record = self._run_store.create(
            messages=stored_messages,
            local_result=local_result,
            llm_brief=None,
            run_id=run_id,
            source=source,
            activity=activity,
        )
        return {
            "run_id": run_record["run_id"],
            "source": source,
            "answer": assistant_message["content"],
            "workspace_answer": "\n".join(local_result.get("answer", [])),
            "messages": run_record.get("messages", []),
            "followups": followups,
            "caveats": caveats,
            "charts": [],
            "images": local_result.get("images", []),
            "artifacts": artifacts,
            "evidence": local_result.get("evidence", []),
            "evidence_summary": local_result.get("evidence_summary", {}),
            "tools_used": local_result.get("tools_used", []),
            "intent": local_result.get("intent"),
            "available_tools": local_result.get("available_tools", []),
            "unsupported_request": False,
            "safety": local_result.get("safety", {}),
            "provider": (local_result.get("images") or [{}])[0].get("provider") or local_result.get("provider"),
            "model": (local_result.get("images") or [{}])[0].get("model") or local_result.get("model"),
            "image_error": local_result.get("image_error"),
            "image_plan": local_result.get("image_plan"),
            "rag_meta": local_result.get("rag_meta", {}),
            "activity": activity,
        }

    def _generate_image_result(
        self,
        prompt: str,
        payload: dict[str, Any],
        *,
        request_id: str,
        image_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        from wechat_relationship_ai.agent.local_agent import AGENT_AVAILABLE_TOOLS

        image_context = image_context or self._empty_image_generation_context(prompt)
        image_payload: dict[str, Any] = {
            "prompt": self._storage_query(str(image_context["generation_prompt"])),
            "request_id": request_id,
        }
        size = payload.get("image_size") or payload.get("size")
        if size:
            image_payload["size"] = size
        if payload.get("provider"):
            image_payload["provider"] = payload.get("provider")
        if payload.get("model"):
            image_payload["model"] = payload.get("model")

        image = self._image_service().generate(image_payload)
        return {
            "task": prompt,
            "intent": "image_generation",
            "tools_used": image_context["tools_used"],
            "answer": [
                "图片已生成。",
                self._image_context_answer_line(image_context),
                f"模型：{image.get('provider') or '--'} / {image.get('model') or '--'}。",
            ],
            "chart": None,
            "charts": [],
            "images": [image],
            "image_plan": image_context["image_plan"],
            "image_prompt": image_context["generation_prompt"],
            "evidence_summary": image_context["evidence_summary"],
            "evidence": image_context["evidence"],
            "pk": None,
            "available_tools": AGENT_AVAILABLE_TOOLS,
            "unsupported_request": False,
            "safety": {
                "raw_data_access": self._image_context_uses_raw_text(image_context),
                "private_file_write": False,
                "cloud_api_used": True,
                "relationship_evidence_used": bool(image_context["evidence"]),
            },
            "rag_meta": image_context["rag_meta"],
        }

    def _image_generation_failure_result(
        self,
        prompt: str,
        payload: dict[str, Any],
        error: Exception,
        *,
        request_id: str,
        image_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        from wechat_relationship_ai.agent.config_files import model_selection
        from wechat_relationship_ai.agent.local_agent import AGENT_AVAILABLE_TOOLS

        image_context = image_context or self._empty_image_generation_context(prompt)
        provider, config_model = model_selection("image")
        selected_provider = str(payload.get("provider") or provider or "auto")
        selected_model = str(payload.get("model") or config_model or "").strip()
        public_error = self._public_error_message(error)
        return {
            "task": prompt,
            "intent": "image_generation",
            "tools_used": image_context["tools_used"],
            "answer": [
                "图片生成失败，后端已拦截异常，没有继续让 Agent 数据流中断。",
                self._image_context_answer_line(image_context),
                f"失败原因：{public_error}",
                "请检查配置页的图片生成 Provider/模型、对应 API Key，以及该 Provider 是否支持 OpenAI-compatible 的 /images/generations 接口。",
            ],
            "chart": None,
            "charts": [],
            "images": [],
            "image_plan": image_context["image_plan"],
            "image_prompt": image_context["generation_prompt"],
            "evidence_summary": image_context["evidence_summary"],
            "evidence": image_context["evidence"],
            "pk": None,
            "available_tools": AGENT_AVAILABLE_TOOLS,
            "unsupported_request": False,
            "image_error": public_error,
            "provider": selected_provider,
            "model": selected_model,
            "request_id": request_id,
            "safety": {
                "raw_data_access": self._image_context_uses_raw_text(image_context),
                "private_file_write": False,
                "cloud_api_used": True,
                "image_generation_failed": True,
                "relationship_evidence_used": bool(image_context["evidence"]),
            },
            "rag_meta": image_context["rag_meta"],
        }

    def _needs_long_task_confirmation(self, task: str, payload: dict[str, Any]) -> bool:
        if payload.get("confirm_long_task") is True:
            return False
        lowered = str(task or "").lower()
        terms = [
            "漫画书",
            "绘本",
            "多页",
            "可翻页",
            "连续剧情",
            "分镜书",
            "故事册",
            "slide",
            "slides",
            "slide deck",
            "ppt",
            "pptx",
            "幻灯片",
            "演示文稿",
        ]
        return any(term in task or term in lowered for term in terms)

    def _long_task_confirmation_result(self, task: str) -> dict[str, Any]:
        return {
            "run_id": None,
            "source": "confirmation_required",
            "answer": "这个任务可能会调用多次工具或生成多张图片，请确认后继续。",
            "workspace_answer": (
                "检测到多页漫画书、PPT 或类似长任务。为了避免意外消耗图片生成额度，"
                "请确认后再执行；确认后本轮会继续使用受限工具和页数上限。"
            ),
            "messages": [{"role": "assistant", "content": "这个任务需要确认后再执行。"}],
            "followups": ["确认执行长任务", "改成单张图", "先生成分镜脚本"],
            "caveats": ["确认前不会调用图片生成或长任务工具。"],
            "charts": [],
            "images": [],
            "artifacts": [],
            "evidence": [],
            "evidence_summary": {"matched_chunks": 0, "matched_sessions": 0, "session_ids": []},
            "tools_used": [],
            "intent": "confirmation_required",
            "available_tools": [],
            "unsupported_request": False,
            "safety": {
                "raw_data_access": False,
                "private_file_write": False,
                "cloud_api_used": False,
                "confirmation_required": True,
                "long_task": True,
            },
            "rag_meta": self._skipped_evidence("long_task_confirmation_required")["meta"],
            "activity": [
                {
                    "type": "thinking",
                    "label": "检测到长任务",
                    "status": "completed",
                },
                {
                    "type": "confirmation",
                    "label": "等待用户确认后执行",
                    "status": "running",
                },
            ],
            "requires_confirmation": True,
            "confirmation_type": "long_task",
            "pending_task": task,
        }

    def _prepare_image_generation_context(
        self,
        task: str,
        payload: dict[str, Any],
        summary: dict[str, Any],
    ) -> dict[str, Any]:
        if not self._image_request_needs_relationship_context(task):
            return self._empty_image_generation_context(task, reason="general_image_request")
        evidence_result = self._hybrid_evidence(task, payload, summary)
        evidence = evidence_result.get("results") or []
        return self._build_image_generation_context(
            task=task,
            summary=summary,
            evidence=evidence,
            rag_meta=evidence_result.get("meta", {}),
        )

    def _empty_image_generation_context(self, task: str, *, reason: str = "no_relationship_context") -> dict[str, Any]:
        image_plan = {
            "mode": "general_image",
            "visual_brief": self._image_visual_brief(task, mode="general_image"),
            "scene": self._clean_image_request(task),
            "evidence_context": "",
            "characters": [],
            "composition": [],
            "contrast": "",
            "conclusion": "",
            "style": self._infer_image_style(task),
            "negative_prompt": self._image_negative_prompt(),
            "source": reason,
        }
        generation_prompt = self._compose_image_generation_prompt(
            image_plan=image_plan,
        )
        return {
            "evidence": [],
            "evidence_summary": {"matched_chunks": 0, "matched_sessions": 0, "session_ids": []},
            "rag_meta": self._skipped_evidence(reason)["meta"],
            "image_plan": image_plan,
            "generation_prompt": generation_prompt,
            "tools_used": ["build_image_prompt", "generate_image"],
        }

    def _build_image_generation_context(
        self,
        *,
        task: str,
        summary: dict[str, Any],
        evidence: list[dict[str, Any]],
        rag_meta: dict[str, Any],
    ) -> dict[str, Any]:
        from wechat_relationship_ai.agent.local_agent import summarize_evidence

        selected_evidence = evidence[:6]
        profile = profile_from_payload(summary)
        characters = [
            {
                "id": "USER_A",
                "label": profile.participant_a_label,
                "role": profile.participant_a_role,
                "identity": "young adult man from southern China",
                "visual": (
                    "consistent young adult man from southern China, everyday modern casual clothing, "
                    "warm but non-photorealistic, no real-person likeness"
                ),
            },
            {
                "id": "USER_B",
                "label": profile.participant_b_label,
                "role": profile.participant_b_role,
                "identity": "young adult woman from southern China",
                "visual": (
                    "consistent young adult woman from southern China, everyday modern casual clothing, "
                    "warm but non-photorealistic, no real-person likeness"
                ),
            },
        ]
        storyline = self._image_storyline_from_evidence(selected_evidence)
        image_plan = {
            "mode": "relationship_visual",
            "relationship_type": profile.relationship_type,
            "visual_brief": self._image_visual_brief(task, mode="relationship_visual"),
            "scene": storyline["scene"],
            "evidence_context": self._image_evidence_context(selected_evidence),
            "characters": characters,
            "composition": storyline["composition"],
            "contrast": storyline["contrast"],
            "conclusion": storyline["conclusion"],
            "style": self._infer_image_style(task),
            "negative_prompt": self._image_negative_prompt(),
            "source": "hybrid_vector_keyword_evidence",
        }
        generation_prompt = self._compose_image_generation_prompt(
            image_plan=image_plan,
        )
        return {
            "evidence": selected_evidence,
            "evidence_summary": summarize_evidence(selected_evidence),
            "rag_meta": rag_meta,
            "image_plan": image_plan,
            "generation_prompt": generation_prompt,
            "tools_used": ["search_chat_history", "build_image_prompt", "generate_image"],
        }

    def _image_request_needs_relationship_context(self, task: str) -> bool:
        lowered = task.lower()
        relationship_terms = [
            "我们",
            "我俩",
            "关系",
            "聊天",
            "对话",
            "吵架",
            "争吵",
            "冲突",
            "冷淡",
            "冷战",
            "修复",
            "和好",
            "道歉",
            "支持",
            "关心",
            "陪伴",
            "暧昧",
            "亲密",
            "朋友",
            "友情",
            "情侣",
            "恋爱",
            "relationship",
            "argument",
            "conflict",
        ]
        return any(term in task or term in lowered for term in relationship_terms)

    def _image_storyline_from_evidence(self, evidence: list[dict[str, Any]]) -> dict[str, Any]:
        if not evidence:
            return {
                "scene": "abstract relationship moment",
                "composition": [
                    "Main subject: two characters face a subtle relationship pressure.",
                    "Use posture, distance, and lighting to imply a pause for each other's feelings.",
                    "Keep the image calm and realistic.",
                ],
                "contrast": "from tension to repair",
                "conclusion": "keep the ending restrained, warm, and grounded in concrete visible details.",
            }
        labels = self._image_narrative_labels_from_evidence(evidence)
        topic_text = " / ".join(labels)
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
        return {
            "scene": f"relationship moment reconstructed from retrieved relationship evidence and {topic_text} context",
            "composition": [
                f"Main subject: two adult characters in a quiet everyday setting, reflecting {opening} from the relationship evidence.",
                f"Visual tension: show {turning_point} through body language, objects, and the visible environment.",
                f"Final mood: imply {ending}, keeping the emotional conclusion specific but not literal.",
            ],
            "contrast": f"visual contrast from {topic_text} tension to a clearer emotional state",
            "conclusion": "translate the evidence into visible actions, objects, expressions, and setting cues.",
        }

    def _image_narrative_labels_from_evidence(self, evidence: list[dict[str, Any]]) -> list[str]:
        label_aliases = {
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
                    str(item.get("text") or ""),
                ]
            ).lower()
            for label, aliases in label_aliases.items():
                if any(alias.lower() in haystack for alias in aliases):
                    labels.append(label)
        unique: list[str] = []
        for label in labels:
            if label not in unique:
                unique.append(label)
        return unique[:4] or ["relationship evidence"]

    def _compose_image_generation_prompt(
        self,
        *,
        image_plan: dict[str, Any],
    ) -> str:
        prompt_parts = [
            "Create a polished image from this structured visual plan.",
            f"Mode: {image_plan.get('mode')}",
            f"Visual brief: {image_plan.get('visual_brief')}",
            f"Scene: {image_plan.get('scene')}",
            f"Visual evidence cues: {image_plan.get('evidence_context')}",
            self._image_context_instruction(image_plan.get("evidence_context")),
            f"Characters: {image_plan.get('characters')}",
            "Composition plan:",
            *[f"- {item}" for item in image_plan.get("composition", [])],
            f"Contrast: {image_plan.get('contrast')}",
            f"Conclusion: {image_plan.get('conclusion')}",
            f"Style: {image_plan.get('style')}",
            f"Negative prompt: {image_plan.get('negative_prompt')}",
        ]
        return "\n".join(part for part in prompt_parts if part)

    def _image_context_instruction(self, evidence_context: Any) -> str:
        has_context = bool(str(evidence_context or "").strip())
        base = (
            "Use the evidence cues as the primary source for concrete visual details. "
            "Translate them into visible people, gestures, objects, places, and emotional beats; "
            "exclude names, phone numbers, IDs, screenshots, watermarks, and legible private content."
        )
        if has_context:
            return base
        return base + " If the evidence cues are sparse, infer only from the retrieved relationship pattern."

    def _image_evidence_context(self, evidence: list[dict[str, Any]]) -> str:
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
        return self._strip_meta_visual_instructions("\n".join(lines))[:3500]

    def _image_visual_brief(self, task: str, *, mode: str) -> str:
        lowered = task.lower()
        if mode == "relationship_visual":
            if "海报" in task or "poster" in lowered or "封面" in task or "cover" in lowered:
                return "relationship insight poster grounded in retrieved relationship evidence"
            if "表情包" in task:
                return "relationship-themed expressive sticker grounded in retrieved relationship evidence"
            if "漫画" in task or "分镜" in task or "comic" in lowered:
                return "single relationship comic illustration grounded in retrieved relationship evidence"
            return "single relationship editorial illustration grounded in retrieved relationship evidence"
        cleaned = self._clean_image_request(task)
        return cleaned or "general illustration"

    def _clean_image_request(self, task: str) -> str:
        cleaned = str(task or "").strip()
        for token in [
            "帮我",
            "请",
            "生成一张",
            "生成一个",
            "生成个",
            "生成",
            "画一张",
            "画一个",
            "画个",
            "画",
            "做一张",
            "做一个",
            "做个",
            "制作",
            "create",
            "generate",
            "draw",
        ]:
            cleaned = cleaned.replace(token, " ")
        return " ".join(cleaned.replace("，", " ").replace(",", " ").split())[:220]

    def _infer_image_style(self, task: str) -> str:
        lowered = task.lower()
        if "图标" in task or "icon" in lowered:
            return "minimal icon, clean geometry, centered composition, white background"
        if "海报" in task or "poster" in lowered or "封面" in task or "cover" in lowered:
            return "editorial poster, strong composition, restrained typography-free layout"
        if "表情包" in task:
            return "expressive sticker illustration, simple shapes"
        if "漫画" in task or "分镜" in task or "comic" in lowered:
            return "single-panel modern comic illustration, expressive but respectful, cinematic framing"
        return "warm editorial illustration, grounded colors, clear focal point"

    def _image_negative_prompt(self) -> str:
        return "no photorealistic likeness, no interface screenshots, no watermarks"

    def _strip_meta_visual_instructions(self, value: Any) -> str:
        text = " ".join(str(value or "").replace("\n", " ").split())
        for pattern in META_VISUAL_INSTRUCTION_PATTERNS:
            text = pattern.sub(" ", text)
        return " ".join(text.split()).strip()

    def _image_context_answer_line(self, image_context: dict[str, Any]) -> str:
        summary = image_context.get("evidence_summary") or {}
        matched = int(summary.get("matched_chunks") or 0)
        if matched:
            sessions = int(summary.get("matched_sessions") or 0)
            return f"已先检索脱敏上下文，并用 {matched} 个证据片段/{sessions} 个 session 组装分镜提示词。"
        return "已将请求整理为结构化图片提示词；本轮未使用关系证据。"

    def _public_error_message(self, error: Exception) -> str:
        message = str(error).strip() or error.__class__.__name__
        for key in ("Authorization", "api_key", "API_KEY", "Bearer "):
            message = message.replace(key, "[redacted]")
        return message[:600]

    def _image_attachments(self, attachments: Any) -> list[dict[str, Any]]:
        if not isinstance(attachments, list):
            return []
        images: list[dict[str, Any]] = []
        for attachment in attachments[:4]:
            if not isinstance(attachment, dict):
                continue
            data_url = str(attachment.get("data_url") or "")
            media_type = str(attachment.get("type") or "")
            size = int(attachment.get("size") or 0)
            if not data_url.startswith("data:image/") or ";base64," not in data_url:
                continue
            if media_type and not media_type.startswith("image/"):
                continue
            if size > 6 * 1024 * 1024 or len(data_url) > 9_000_000:
                continue
            images.append(
                {
                    "name": str(attachment.get("name") or "图片附件")[:180],
                    "type": media_type or data_url[5 : data_url.find(";")],
                    "size": size,
                    "data_url": data_url,
                }
            )
        return images

    def _sanitize_messages(self, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        from wechat_relationship_ai.agent.local_agent import attachment_display_items

        sanitized: list[dict[str, Any]] = []
        for message in messages:
            if not isinstance(message, dict):
                continue
            item = {key: value for key, value in message.items() if key != "attachments"}
            attachments = attachment_display_items(message.get("attachments"))
            if attachments:
                item["attachments"] = attachments
            sanitized.append(item)
        return sanitized

    def _image_understanding_result(
        self,
        *,
        task: str,
        attachments: list[dict[str, Any]],
        llm_brief: dict[str, Any] | None = None,
        llm_error: str | None = None,
    ) -> dict[str, Any]:
        from wechat_relationship_ai.agent.local_agent import AGENT_AVAILABLE_TOOLS

        answer = [
            "已收到图片并尝试调用 Agent 视觉理解。",
            f"附件：{', '.join(str(item.get('name') or '图片附件') for item in attachments) or '图片附件'}。",
        ]
        if llm_brief and llm_brief.get("answer"):
            answer = [str(llm_brief["answer"])]
        if llm_error:
            answer.append(f"视觉模型调用失败：{llm_error}")
        return {
            "task": task,
            "intent": "image_understanding",
            "tools_used": ["vision_image_understanding"],
            "answer": answer,
            "chart": None,
            "charts": [],
            "images": [],
            "attachments": attachments,
            "evidence_summary": {"matched_chunks": 0, "matched_sessions": 0, "session_ids": []},
            "evidence": [],
            "pk": None,
            "available_tools": AGENT_AVAILABLE_TOOLS,
            "unsupported_request": False,
            "safety": {
                "raw_data_access": False,
                "private_file_write": False,
                "cloud_api_used": bool(llm_brief),
                "user_uploaded_images": len(attachments),
            },
            **({"llm_error": llm_error} if llm_error else {}),
        }

    def _attach_artifacts(self, local_result: dict[str, Any], *, run_id: str) -> list[dict[str, Any]]:
        artifacts = agent_artifacts_from_local_result(local_result, run_id=run_id)
        if not artifacts:
            local_result["artifacts"] = []
            local_result["artifact_ids"] = []
            return []
        if self._artifact_store is None:
            refs = [agent_artifact_ref(artifact) for artifact in artifacts]
            local_result["artifacts"] = refs
            local_result["artifact_ids"] = [
                str(ref["artifact_id"])
                for ref in refs
                if ref.get("artifact_id")
            ]
            return artifacts

        persisted: list[dict[str, Any]] = []
        for artifact in artifacts:
            persisted.append(self._artifact_store.create(artifact, run_id=run_id))
        refs = [agent_artifact_ref(artifact) for artifact in persisted]
        local_result["artifacts"] = refs
        local_result["artifact_ids"] = [
            str(ref["artifact_id"])
            for ref in refs
            if ref.get("artifact_id")
        ]
        return persisted

    def _image_service(self) -> Any:
        if self._image_generation_service is not None:
            return self._image_generation_service
        from wechat_relationship_ai.services.image_generation_service import ImageGenerationService

        self._image_generation_service = ImageGenerationService()
        return self._image_generation_service

    def _skipped_evidence(self, reason: str) -> dict[str, Any]:
        return {
            "results": [],
            "meta": {
                "retrieval_mode": "skipped",
                "reason": reason,
            },
        }

    def _hybrid_evidence(self, task: str, payload: dict[str, Any], summary: dict[str, Any]) -> dict[str, Any]:
        limit = max(1, min(int(payload.get("limit", 8)), 20))
        meta, chunks, model_name, model = self._vector_index_loader()
        return self._with_raw_text_context(
            self._rag_search_service.query_hybrid_vector_index(
                meta,
                chunks,
                self._storage_query(task),
                model_name=model_name,
                model=model,
                limit=limit,
                summary=summary,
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

    def _image_context_uses_raw_text(self, image_context: dict[str, Any]) -> bool:
        rag_meta = image_context.get("rag_meta") if isinstance(image_context.get("rag_meta"), dict) else {}
        return bool(rag_meta.get("raw_text_context_count"))
