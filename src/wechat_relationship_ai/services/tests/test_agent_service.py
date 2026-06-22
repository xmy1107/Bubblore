from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from wechat_relationship_ai.agent.executor import AgentMessage
from wechat_relationship_ai.agent.tools.base import ToolResult
from wechat_relationship_ai.domain.relationship_profile import profile_for_type
from wechat_relationship_ai.services.agent_service import AgentService
from wechat_relationship_ai.services.rag_search_service import RagSearchService
from wechat_relationship_ai.rag.vector_rag import hashing_embedding
from wechat_relationship_ai.stores.artifact_stores import AgentArtifactStore


async def _collect_async(iterator: Any) -> list[Any]:
    return [item async for item in iterator]


def summary_fixture() -> dict[str, Any]:
    return {
        "relationship_profile": profile_for_type("friends").model_dump(),
        "sessions": [
            {
                "session_id": 1,
                "start_time": "2025-01-01T10:00:00",
                "end_time": "2025-01-01T11:00:00",
                "message_count": 4,
                "sweetness_score": 70,
                "care_score": 65,
                "coldness_score": 20,
                "user_a_emotion_score": 60,
                "user_b_emotion_score": 58,
                "flags": ["support", "repair"],
            },
            {
                "session_id": 2,
                "start_time": "2025-01-02T10:00:00",
                "end_time": "2025-01-02T11:00:00",
                "message_count": 3,
                "sweetness_score": 45,
                "care_score": 45,
                "coldness_score": 65,
                "user_a_emotion_score": 40,
                "user_b_emotion_score": 42,
                "flags": ["cold"],
            },
        ],
        "merged_lowfreq_events": [
            {
                "event_id": "e1",
                "session_ids": [2],
                "finding_type": "cold",
                "title": "一次冷淡",
                "summary": "对话变少后又重新解释。",
                "severity": 70,
            }
        ],
        "average_scores": {"coldness_score": 42, "sweetness_score": 58, "care_score": 55},
    }


def session_loader_fixture() -> dict[int, dict[str, Any]]:
    return {
        1: {
            "session_id": 1,
            "start_time": "2025-01-01T10:00:00",
            "end_time": "2025-01-01T11:00:00",
            "message_count": 2,
            "messages": [
                {"message_id": "m1", "time": "2025-01-01T10:10:00", "sender": "USER_A", "text": "synthetic relationship evidence line one"},
                {"message_id": "m2", "time": "2025-01-01T10:20:00", "sender": "USER_B", "text": "synthetic relationship evidence line two"},
            ],
        }
    }


def vector_loader_fixture() -> tuple[dict[str, Any], list[dict[str, Any]], str, Any]:
    text = "synthetic retrieved evidence describing a relationship moment"
    return (
        {"embedding_model": "hashing"},
        [
            {
                "chunk_id": "finding:1",
                "chunk_type": "finding",
                "session_id": 2,
                "start_time": "2025-01-02T10:00:00",
                "end_time": "2025-01-02T11:00:00",
                "message_ids": ["m3"],
                "text": text,
                "metadata": {"finding_type": "cold", "severity": 70},
                "embedding": hashing_embedding(text),
            }
        ],
        "hashing",
        None,
    )


class StubImageGenerationService:
    def __init__(self) -> None:
        self.payloads: list[dict[str, Any]] = []

    def generate(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.payloads.append(dict(payload))
        return {
            "provider": payload.get("provider") or "autocode",
            "model": payload.get("model") or "gpt-image-2",
            "prompt": payload["prompt"],
            "size": payload.get("size") or "1024x1024",
            "image_path": "tmp/generated_images/stub.png",
            "image_url": "/api/agent/images/stub.png",
            "source": "b64_json",
        }


class FailingImageGenerationService:
    def generate(self, payload: dict[str, Any]) -> dict[str, Any]:
        raise RuntimeError("image provider does not support /images/generations")


class StubV2Registry:
    def __len__(self) -> int:
        return 1

    def to_openai_function_schemas(self) -> list[dict[str, Any]]:
        return []

    def list_tool_names(self) -> list[str]:
        return ["draw_line_chart"]

    def has(self, name: str) -> bool:
        return name == "draw_line_chart"

    async def execute(self, name: str, **kwargs: Any) -> ToolResult:
        return ToolResult(success=True, data={})


class StubV2Executor:
    seen_contexts: list[dict[str, Any]] = []
    include_intermediate_outputs = False
    intermediate_prompt = "Fixture image prompt retained from process output."

    def __init__(self, client: Any, registry: StubV2Registry, max_iterations: int) -> None:
        self.client = client
        self.registry = registry
        self.max_iterations = max_iterations

    async def run(self, task: str, context: dict[str, Any]):
        type(self).seen_contexts.append(context)
        data: dict[str, Any] = {
            "kind": "line",
            "title": "冷淡趋势",
            "points": [{"label": "2025-01", "value": 20}],
        }
        if type(self).include_intermediate_outputs:
            data["intermediate_outputs"] = [
                {
                    "type": "image_prompt",
                    "label": "图片生成提示词",
                    "content": type(self).intermediate_prompt,
                }
            ]
        yield AgentMessage(
            type="tool_result",
            content={
                "tool": "draw_line_chart",
                "success": True,
                "data": data,
                "error": None,
            },
        )
        yield AgentMessage(type="text", content="v2 最终分析")


def make_service(tmp_path: Path) -> AgentService:
    return AgentService(
        vector_index_loader=vector_loader_fixture,
        storage_query=lambda text: text,
        raw_output_dir=lambda: tmp_path / "raw_agent",
        run_dir=lambda: tmp_path / "agent_runs",
        artifact_store=AgentArtifactStore(tmp_path / "agent_artifacts"),
        rag_search_service=RagSearchService(session_loader=session_loader_fixture),
        image_generation_service=StubImageGenerationService(),
    )


def make_service_with_image_service(tmp_path: Path, image_service: Any) -> AgentService:
    return AgentService(
        vector_index_loader=vector_loader_fixture,
        storage_query=lambda text: text,
        raw_output_dir=lambda: tmp_path / "raw_agent",
        run_dir=lambda: tmp_path / "agent_runs",
        artifact_store=AgentArtifactStore(tmp_path / "agent_artifacts"),
        rag_search_service=RagSearchService(session_loader=session_loader_fixture),
        image_generation_service=image_service,
    )


def make_service_with_v2(tmp_path: Path) -> AgentService:
    return AgentService(
        vector_index_loader=vector_loader_fixture,
        storage_query=lambda text: text,
        raw_output_dir=lambda: tmp_path / "raw_agent",
        run_dir=lambda: tmp_path / "agent_runs",
        artifact_store=AgentArtifactStore(tmp_path / "agent_artifacts"),
        rag_search_service=RagSearchService(session_loader=session_loader_fixture),
        image_generation_service=StubImageGenerationService(),
        tool_registry_builder=lambda summary: StubV2Registry(),
        executor_factory=lambda client, registry, max_iterations, max_tool_calls, max_images_per_run: StubV2Executor(
            client,
            registry,
            max_iterations,
        ),
    )


def test_run_uses_hybrid_evidence_without_llm(tmp_path: Path) -> None:
    result = make_service(tmp_path).run({"task": "冷淡趋势图", "limit": 2}, summary_fixture())

    assert result["task"] == "冷淡趋势图"
    assert result["intent"] == "trend"
    assert result["charts"]
    assert result["rag_meta"]["retrieval_mode"] == "hybrid_vector_keyword"
    assert result["safety"]["cloud_api_used"] is False


def test_chat_image_request_retrieves_evidence_and_builds_storyboard_prompt(tmp_path: Path) -> None:
    image_service = StubImageGenerationService()
    chat = make_service_with_image_service(tmp_path, image_service).chat(
        {
            "messages": [{"role": "user", "content": "relationship visual request"}],
            "run_id": "comic_agent_tool",
            "use_llm": True,
        },
        summary_fixture(),
    )

    assert chat["intent"] == "image_generation"
    assert chat["unsupported_request"] is False
    assert chat["charts"] == []
    assert chat["evidence"]
    assert chat["evidence_summary"]["matched_chunks"] >= 1
    assert chat["images"][0]["image_url"] == "/api/agent/images/stub.png"
    assert chat["tools_used"] == ["search_chat_history", "build_image_prompt", "generate_image"]
    assert chat["rag_meta"]["retrieval_mode"] == "hybrid_vector_keyword"
    assert chat["image_plan"]["mode"] == "relationship_visual"
    assert [artifact["artifact_type"] for artifact in chat["artifacts"]] == ["image", "evidence_list"]
    assert chat["artifacts"][0]["content"]["image_url"] == "/api/agent/images/stub.png"
    assert "structured visual plan" in image_service.payloads[0]["prompt"]
    assert "single relationship editorial illustration grounded in retrieved relationship evidence" in image_service.payloads[0]["prompt"]
    assert "young adult man from southern China" in image_service.payloads[0]["prompt"]
    assert "young adult woman from southern China" in image_service.payloads[0]["prompt"]
    assert "relationship visual request" not in image_service.payloads[0]["prompt"]
    assert "synthetic retrieved evidence describing a relationship moment" in image_service.payloads[0]["prompt"]
    assert "Visual evidence cues:" in image_service.payloads[0]["prompt"]
    assert "translate the evidence into visible actions" in image_service.payloads[0]["prompt"]
    assert "图片已生成" in chat["workspace_answer"]
    assert "已先检索脱敏上下文" in chat["workspace_answer"]
    assert any(tool["name"] == "simulate_pk_outcome" for tool in chat["available_tools"])
    assert any(tool["name"] == "generate_image" for tool in chat["available_tools"])
    assert any(tool["name"] == "build_image_prompt" for tool in chat["available_tools"])
    assert chat["source"] == "image"
    assert chat["safety"]["cloud_api_used"] is True
    assert chat["safety"]["relationship_evidence_used"] is True
    assert chat["activity"][0]["type"] == "thinking"
    assert any(item.get("tool") == "generate_image" for item in chat["activity"])
    assert "relationship visual request" not in str(chat["activity"])


def test_chat_long_task_requires_confirmation_before_tools(tmp_path: Path) -> None:
    image_service = StubImageGenerationService()
    chat = make_service_with_image_service(tmp_path, image_service).chat(
        {
            "messages": [{"role": "user", "content": "做一本我们冷淡后修复的漫画书"}],
            "run_id": "long_task_pending",
            "use_llm": True,
        },
        summary_fixture(),
    )

    assert chat["source"] == "confirmation_required"
    assert chat["requires_confirmation"] is True
    assert chat["safety"]["cloud_api_used"] is False
    assert chat["tools_used"] == []
    assert image_service.payloads == []
    assert chat["activity"][1]["type"] == "confirmation"


def test_chat_generate_one_icon_routes_to_image_generation_without_relationship_context(tmp_path: Path) -> None:
    image_service = StubImageGenerationService()
    chat = make_service_with_image_service(tmp_path, image_service).chat(
        {
            "messages": [{"role": "user", "content": "生成一张极简红苹果图标，白底"}],
            "run_id": "icon_agent_tool",
            "use_llm": False,
        },
        summary_fixture(),
    )

    assert chat["intent"] == "image_generation"
    assert chat["images"][0]["image_url"] == "/api/agent/images/stub.png"
    assert chat["evidence"] == []
    assert chat["image_plan"]["mode"] == "general_image"
    assert [artifact["artifact_type"] for artifact in chat["artifacts"]] == ["image"]
    assert chat["tools_used"] == ["build_image_prompt", "generate_image"]
    assert chat["rag_meta"] == {"retrieval_mode": "skipped", "reason": "general_image_request"}
    assert "structured visual plan" in image_service.payloads[0]["prompt"]
    assert "极简红苹果图标 白底" in image_service.payloads[0]["prompt"]
    assert "synthetic retrieved evidence describing a relationship moment" not in image_service.payloads[0]["prompt"]
    assert chat["safety"]["relationship_evidence_used"] is False


def test_chat_image_request_returns_fallback_when_generation_fails(tmp_path: Path) -> None:
    service = make_service_with_image_service(tmp_path, FailingImageGenerationService())
    chat = service.chat(
        {
            "messages": [{"role": "user", "content": "relationship visual request"}],
            "run_id": "comic_failure",
            "use_llm": True,
        },
        summary_fixture(),
    )

    assert chat["source"] == "image_fallback"
    assert chat["intent"] == "image_generation"
    assert chat["images"] == []
    assert chat["charts"] == []
    assert chat["evidence"]
    assert chat["tools_used"] == ["search_chat_history", "build_image_prompt", "generate_image"]
    assert chat["rag_meta"]["retrieval_mode"] == "hybrid_vector_keyword"
    assert chat["safety"]["image_generation_failed"] is True
    assert chat["safety"]["relationship_evidence_used"] is True
    assert "does not support" in chat["image_error"]
    assert "图片生成失败" in chat["workspace_answer"]
    assert "已先检索脱敏上下文" in chat["workspace_answer"]
    assert chat["messages"][-1]["content"] == "图片生成失败，原因和检查项放工作区了。"
    assert any(item["type"] == "fallback" for item in chat["activity"])
    assert any(item["type"] == "error" for item in chat["activity"])
    assert service.run_detail("comic_failure") is not None


def test_retry_comic_page_updates_only_failed_page(tmp_path: Path) -> None:
    image_service = StubImageGenerationService()
    service = make_service_with_image_service(tmp_path, image_service)
    assert service._artifact_store is not None
    artifact = service._artifact_store.create(
        {
            "artifact_type": "comic_book",
            "title": "关系故事漫画书",
            "status": "failed",
            "error": "page 2 failed",
            "content": {
                "page_count": 2,
                "completed_pages": 1,
                "failed_pages": 1,
                "cover_image_url": "/api/agent/images/page1.png",
                "comic_plan": {
                    "title": "关系故事漫画书",
                    "relationship_type": "friends",
                    "page_count": 2,
                    "characters": [
                        {"id": "USER_A", "identity": "young adult man from southern China"},
                        {"id": "USER_B", "identity": "young adult woman from southern China"},
                    ],
                    "style": "modern comic",
                    "negative_prompt": "no watermarks",
                    "pages": [
                        {"page_no": 1, "title": "日常", "scene": "ordinary moment", "caption": "日常。"},
                        {"page_no": 2, "title": "修复", "scene": "repair moment", "caption": "修复。"},
                    ],
                },
            },
            "pages": [
                {
                    "page_no": 1,
                    "title": "日常",
                    "status": "completed",
                    "image_url": "/api/agent/images/page1.png",
                    "caption": "日常。",
                },
                {
                    "page_no": 2,
                    "title": "修复",
                    "status": "failed",
                    "caption": "修复。",
                    "error": "page 2 failed",
                },
            ],
        },
        run_id="comic_retry_run",
        artifact_id="comic_retry_artifact",
    )

    result = service.retry_comic_page(artifact["artifact_id"], 2)

    assert result["success"] is True
    assert result["page"]["status"] == "completed"
    assert result["page"]["image_url"] == "/api/agent/images/stub.png"
    assert result["artifact"]["content"]["completed_pages"] == 2
    assert result["artifact"]["content"]["failed_pages"] == 0
    assert result["artifact"]["pages"][0]["image_url"] == "/api/agent/images/page1.png"
    assert result["artifact"]["pages"][1]["metadata"]["retried"] is True
    assert "repair moment" in image_service.payloads[0]["prompt"]
    assert "young adult man from southern China" in image_service.payloads[0]["prompt"]
    assert any(item["type"] == "artifact" for item in result["activity"])
    stored = service._artifact_store.read("comic_retry_artifact")
    assert stored["pages"][1]["status"] == "completed"


def test_retry_comic_page_keeps_failed_page_when_generation_fails(tmp_path: Path) -> None:
    service = make_service_with_image_service(tmp_path, FailingImageGenerationService())
    assert service._artifact_store is not None
    service._artifact_store.create(
        {
            "artifact_type": "comic_book",
            "title": "失败漫画",
            "status": "failed",
            "content": {
                "page_count": 1,
                "failed_pages": 1,
                "comic_plan": {
                    "title": "失败漫画",
                    "page_count": 1,
                    "pages": [{"page_no": 1, "title": "失败", "scene": "failed scene"}],
                },
            },
            "pages": [{"page_no": 1, "title": "失败", "status": "failed", "error": "old error"}],
        },
        run_id="comic_retry_failure",
        artifact_id="comic_retry_failure_artifact",
    )

    result = service.retry_comic_page("comic_retry_failure_artifact", 1)

    assert result["success"] is False
    assert result["page"]["status"] == "failed"
    assert "does not support" in result["page"]["error"]
    assert result["artifact"]["content"]["failed_pages"] == 1
    assert any(item["type"] == "error" for item in result["activity"])


def test_run_image_request_generates_image_even_when_llm_requested(tmp_path: Path) -> None:
    image_service = StubImageGenerationService()
    result = make_service_with_image_service(tmp_path, image_service).run(
        {"task": "relationship visual request", "use_llm": True},
        summary_fixture(),
    )

    assert result["intent"] == "image_generation"
    assert result["charts"] == []
    assert result["images"][0]["model"] == "gpt-image-2"
    assert result["tools_used"] == ["search_chat_history", "build_image_prompt", "generate_image"]
    assert result["safety"]["cloud_api_used"] is True
    assert result["safety"]["relationship_evidence_used"] is True
    assert result["rag_meta"]["retrieval_mode"] == "hybrid_vector_keyword"
    assert result["image_plan"]["mode"] == "relationship_visual"
    assert "structured visual plan" in image_service.payloads[0]["prompt"]
    assert "Visual evidence cues:" in image_service.payloads[0]["prompt"]


def test_chat_persists_run_and_detail_list_delete(tmp_path: Path) -> None:
    service = make_service(tmp_path)

    chat = service.chat(
        {
            "messages": [{"role": "user", "content": "冷淡后怎么沟通"}],
            "run_id": "run_test",
            "use_llm": False,
            "limit": 2,
        },
        summary_fixture(),
    )

    assert chat["run_id"] == "run_test"
    assert chat["source"] == "local"
    assert chat["messages"][-1]["role"] == "assistant"
    assert chat["followups"]
    assert {artifact["artifact_type"] for artifact in chat["artifacts"]} >= {"chart", "evidence_list"}
    assert service.list_runs(limit=5)["runs"][0]["run_id"] == "run_test"

    detail = service.run_detail("run_test")
    assert detail is not None
    assert detail["run_id"] == "run_test"
    assert detail["source"] == "local"
    assert detail["answer"]
    assert {artifact["artifact_type"] for artifact in detail["artifacts"]} >= {"chart", "evidence_list"}
    assert detail["artifacts"][0]["schema_version"] == "agent_artifact.v1"
    assert detail["activity"][0]["type"] == "thinking"
    assert any(item["type"] == "tool_result" for item in detail["activity"])
    assert service.delete_run("run_test") is True
    assert service.run_detail("run_test") is None
    assert service._artifact_store is not None
    assert service._artifact_store.list(run_id="run_test") == []


def test_chat_can_delegate_to_v2_runtime_and_keep_legacy_response(tmp_path: Path) -> None:
    service = make_service_with_v2(tmp_path)

    chat = service.chat(
        {
            "messages": [{"role": "user", "content": "画冷淡趋势图"}],
            "run_id": "v2_chat_run",
            "use_v2": True,
        },
        summary_fixture(),
    )

    assert chat["schema_version"] == "agent_final_response.v1"
    assert chat["run_id"] == "v2_chat_run"
    assert chat["source"] == "v2"
    assert chat["answer"] == "好的，图放工作区了。"
    assert chat["workspace_answer"] == "v2 最终分析"
    assert chat["charts"][0]["title"] == "冷淡趋势"
    assert [artifact["artifact_type"] for artifact in chat["artifacts"]] == ["chart"]
    assert chat["messages"][-1]["role"] == "assistant"
    assert chat["tools_used"] == ["draw_line_chart"]
    assert chat["activity"][0]["type"] == "thinking"
    assert any(item["type"] == "tool_result" for item in chat["activity"])

    detail = service.run_detail("v2_chat_run")
    assert detail is not None
    assert detail["run_id"] == "v2_chat_run"
    assert detail["source"] == "v2"
    assert detail["workspace_answer"] == "v2 最终分析"
    assert any(message["type"] == "tool_result" for message in detail["runtime_messages"])
    assert detail["activity"][0]["type"] == "thinking"
    assert detail["final_response"]["schema_version"] == "agent_final_response.v1"
    assert detail["artifacts"][0]["schema_version"] == "agent_artifact.v1"
    assert service.list_runs(limit=5)["runs"][0]["source"] == "v2"
    assert service.delete_run("v2_chat_run") is True
    assert service._artifact_store is not None
    assert service._artifact_store.list(run_id="v2_chat_run") == []


def test_chat_events_streams_activity_and_persists_final_run(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(StubV2Executor, "include_intermediate_outputs", True)
    service = make_service_with_v2(tmp_path)

    events = service._run_async(
        _collect_async(
            service.chat_events(
                {
                    "messages": [{"role": "user", "content": "画冷淡趋势图"}],
                    "run_id": "event_chat_run",
                },
                summary_fixture(),
            )
        )
    )

    assert events[0]["event"] == "agent.message.update"
    assert any(event.get("event") == "artifact.created" for event in events)
    assert events[-1]["event"] == "agent.final"
    final = events[-1]["final"]
    assert final["run_id"] == "event_chat_run"
    assert final["activity"][0]["type"] == "thinking"
    assert final["intermediate_outputs"][0]["content"] == StubV2Executor.intermediate_prompt
    assert final["messages"][-1]["intermediate_outputs"][0]["content"] == StubV2Executor.intermediate_prompt
    detail = service.run_detail("event_chat_run")
    assert detail is not None
    assert detail["final_response"]["schema_version"] == "agent_final_response.v1"
    assert detail["intermediate_outputs"][0]["content"] == StubV2Executor.intermediate_prompt


def test_chat_events_history_restores_multiple_workspace_items_for_same_run(tmp_path: Path) -> None:
    service = make_service_with_v2(tmp_path)

    for message in ["画冷淡趋势图", "再画冷淡趋势图"]:
        service._run_async(
            _collect_async(
                service.chat_events(
                    {
                        "messages": [{"role": "user", "content": message}],
                        "run_id": "same_history_run",
                    },
                    summary_fixture(),
                )
            )
        )

    detail = service.run_detail("same_history_run")
    listed = service.list_runs(limit=5)["runs"][0]

    assert detail is not None
    assert len(detail["workspace_items"]) == 2
    assert all(item["payload"]["artifacts"] for item in detail["workspace_items"])
    assert listed["workspace_count"] == 2


def test_chat_events_accepts_image_attachment_in_v2_loop_without_persisting_data_url(tmp_path: Path) -> None:
    StubV2Executor.seen_contexts = []
    service = make_service_with_v2(tmp_path)
    data_url = "data:image/png;base64,aW1hZ2UtYnl0ZXM="

    events = service._run_async(
        _collect_async(
            service.chat_events(
                {
                    "messages": [
                        {
                            "role": "user",
                            "content": "帮我分析这张截图",
                            "attachments": [{"name": "shot.png", "type": "image/png", "size": 11, "data_url": data_url}],
                        }
                    ],
                    "attachments": [{"name": "shot.png", "type": "image/png", "size": 11, "data_url": data_url}],
                    "run_id": "event_image_run",
                },
                summary_fixture(),
            )
        )
    )

    assert events[-1]["event"] == "agent.final"
    final = events[-1]["final"]
    assert final["source"] == "v2"
    assert final["messages"][0]["attachments"][0]["name"] == "shot.png"
    assert StubV2Executor.seen_contexts[-1]["_user_attachments"][0]["data_url"] == data_url
    detail = service.run_detail("event_image_run")
    assert detail is not None
    assert data_url not in str(detail)


def test_chat_long_task_can_be_confirmed_for_v2_runtime(tmp_path: Path) -> None:
    chat = make_service_with_v2(tmp_path).chat(
        {
            "messages": [{"role": "user", "content": "做一本我们冷淡后修复的漫画书"}],
            "run_id": "confirmed_long_task",
            "confirm_long_task": True,
        },
        summary_fixture(),
    )

    assert chat["source"] == "v2"
    assert chat.get("requires_confirmation") is not True


def test_chat_defaults_to_v2_when_runtime_is_configured(tmp_path: Path) -> None:
    chat = make_service_with_v2(tmp_path).chat(
        {
            "messages": [{"role": "user", "content": "画冷淡趋势图"}],
            "run_id": "default_v2_chat_run",
        },
        summary_fixture(),
    )

    assert chat["source"] == "v2"
    assert chat["schema_version"] == "agent_final_response.v1"
    assert chat["charts"][0]["title"] == "冷淡趋势"


def test_chat_can_explicitly_fallback_to_legacy_when_v2_is_configured(tmp_path: Path) -> None:
    chat = make_service_with_v2(tmp_path).chat(
        {
            "messages": [{"role": "user", "content": "冷淡后怎么沟通"}],
            "run_id": "legacy_fallback_run",
            "use_v2": False,
            "use_llm": False,
        },
        summary_fixture(),
    )

    assert chat["run_id"] == "legacy_fallback_run"
    assert chat["source"] == "local"
    assert chat.get("schema_version") != "agent_final_response.v1"


def test_chat_image_attachment_uses_vision_without_persisting_data_url(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from wechat_relationship_ai.agent.local_agent import AgentChatBrief

    captured: dict[str, Any] = {}

    def fake_vision_answer(**kwargs: Any) -> AgentChatBrief:
        captured.update(kwargs)
        return AgentChatBrief(
            answer="图里是一张聊天截图，重点是对方在解释自己的感受。",
            followups=["继续分析语气", "提炼回复建议"],
            caveats=[],
        )

    monkeypatch.setattr(
        "wechat_relationship_ai.services.agent_service.build_agent_vision_answer",
        fake_vision_answer,
        raising=False,
    )
    monkeypatch.setattr(
        "wechat_relationship_ai.agent.local_agent.build_agent_vision_answer",
        fake_vision_answer,
    )

    service = make_service(tmp_path)
    data_url = "data:image/png;base64,aW1hZ2UtYnl0ZXM="
    chat = service.chat(
        {
            "messages": [{"role": "user", "content": "帮我分析这张截图", "attachments": [{"name": "shot.png", "data_url": data_url}]}],
            "attachments": [{"name": "shot.png", "type": "image/png", "size": 11, "data_url": data_url}],
            "run_id": "vision_run",
            "use_llm": True,
        },
        summary_fixture(),
    )

    assert chat["intent"] == "image_understanding"
    assert chat["source"] == "vision"
    assert chat["workspace_answer"].startswith("图里是一张聊天截图")
    assert captured["attachments"][0]["data_url"] == data_url
    detail = service.run_detail("vision_run")
    assert detail is not None
    serialized = str(detail)
    assert data_url not in serialized
    assert detail["messages"][0]["attachments"][0]["name"] == "shot.png"
    assert detail["activity"][0]["type"] == "thinking"
    assert any(item.get("tool") == "vision_image_understanding" for item in detail["activity"])


def test_validation_errors(tmp_path: Path) -> None:
    service = make_service(tmp_path)

    with pytest.raises(ValueError, match="task is required"):
        service.run({}, summary_fixture())
    with pytest.raises(ValueError, match="messages must be a list"):
        service.chat({"messages": "bad"}, summary_fixture())
    with pytest.raises(ValueError, match="task or user message is required"):
        service.chat({"messages": []}, summary_fixture())
