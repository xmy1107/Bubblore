"""Runtime boundary for Agent tool execution and event streaming."""

from __future__ import annotations

import time
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from wechat_relationship_ai.core.errors import NotFoundError
from wechat_relationship_ai.core.events import EventBus, new_request_id
from wechat_relationship_ai.domain.schemas import FinalAgentResponse


ToolRegistryBuilder = Callable[[dict[str, Any]], Any]
RawOutputDirProvider = Callable[[], Path]
LlmClientFactory = Callable[[dict[str, Any]], Any]
ExecutorFactory = Callable[[Any, Any, int, int, int], Any]
SENSITIVE_TOOL_RESULT_FIELDS = {"query", "event", "input", "task"}
ARTIFACT_COMPAT_TYPES = {
    "chart",
    "evidence_list",
    "image",
    "report",
    "comic_book",
    "slide_deck",
    "pptx_export",
}


@dataclass(slots=True)
class AgentRuntime:
    """Coordinate Agent executor, tool registry and safe runtime events."""

    tool_registry_builder: ToolRegistryBuilder
    agent_raw_output_dir: RawOutputDirProvider
    event_bus: EventBus
    artifact_store: Any | None = None
    max_iterations: int = 10
    max_tool_calls: int = 8
    max_images_per_run: int = 1
    llm_client_factory: LlmClientFactory | None = None
    executor_factory: ExecutorFactory | None = None

    def list_tools(self, summary: dict[str, Any]) -> dict[str, Any]:
        registry = self.tool_registry_builder(summary)
        return {
            "tools": registry.to_openai_function_schemas(),
            "tool_names": registry.list_tool_names(),
            "count": len(registry),
        }

    async def call_tool(
        self,
        summary: dict[str, Any],
        *,
        tool_name: str,
        arguments: dict[str, Any],
        request_id: str | None = None,
    ) -> dict[str, Any]:
        registry = self.tool_registry_builder(summary)
        if not registry.has(tool_name):
            raise NotFoundError(
                f"Tool '{tool_name}' not found. Available: {registry.list_tool_names()}"
            )

        safe_request_id = request_id or new_request_id()
        self.event_bus.publish(
            "tool.call.start",
            {"tool": tool_name, "argument_keys": sorted(arguments)},
            request_id=safe_request_id,
        )
        result = await registry.execute(tool_name, **arguments)
        self.event_bus.publish(
            "tool.call.end",
            {"tool": tool_name, "success": result.success},
            request_id=safe_request_id,
        )
        return {"tool": tool_name, "arguments": arguments, "result": result.model_dump()}

    def require_input(self, payload: dict[str, Any]) -> str:
        user_input = str(payload.get("input", "")).strip()
        if not user_input:
            raise ValueError("input is required")
        return user_input

    async def run_final(
        self,
        payload: dict[str, Any],
        summary: dict[str, Any],
        *,
        messages: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        user_input = self.require_input(payload)
        emitted = [item async for item in self.run_events(payload, summary)]
        final = self._final_response_from_events(
            emitted,
            user_input=user_input,
            messages=messages,
        )
        return final.model_dump(mode="json", exclude_none=True)

    async def run_events(
        self,
        payload: dict[str, Any],
        summary: dict[str, Any],
    ) -> AsyncIterator[dict[str, Any]]:
        user_input = self.require_input(payload)
        request_id = self._request_id_for_payload(payload)
        self.event_bus.publish(
            "agent.run.start",
            {"input_length": len(user_input)},
            request_id=request_id,
        )

        client = self._build_llm_client(payload)
        registry = self.tool_registry_builder(summary)
        executor = self._build_executor(client, registry, payload)
        executor_context = self._executor_context(summary, payload)

        try:
            start_message = {"type": "thinking", "content": "开始运行 Agent", "timestamp": time.time()}
            self.event_bus.publish(
                "agent.message.update",
                start_message,
                request_id=request_id,
            )
            yield {
                "event": "agent.message.update",
                "request_id": request_id,
                "message": start_message,
            }
            async for message in executor.run(user_input, executor_context):
                public_message = self._public_message(message)
                artifact_events = self._persist_message_artifacts(
                    public_message,
                    request_id=request_id,
                )
                self._publish_tool_event(public_message, request_id=request_id)
                self.event_bus.publish(
                    "agent.message.update",
                    public_message,
                    request_id=request_id,
                )
                for artifact in artifact_events:
                    artifact_event = {
                        "event": "artifact.created",
                        "request_id": request_id,
                        "artifact": artifact,
                        "timestamp": time.time(),
                    }
                    self.event_bus.publish(
                        "artifact.created",
                        self._public_artifact_event_payload(artifact),
                        request_id=request_id,
                    )
                    yield artifact_event
                yield {
                    "event": "agent.message.update",
                    "request_id": request_id,
                    "message": public_message,
                }
            self.event_bus.publish(
                "agent.run.end",
                {"status": "ok"},
                request_id=request_id,
            )
            yield {"event": "agent.run.end", "request_id": request_id, "status": "ok", "timestamp": time.time()}
        except Exception as exc:
            self.event_bus.publish(
                "error",
                {"type": type(exc).__name__},
                request_id=request_id,
            )
            yield {
                "event": "error",
                "request_id": request_id,
                "content": str(exc),
                "timestamp": time.time(),
            }

    def _executor_context(self, summary: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
        context = dict(summary)
        attachments = payload.get("attachments")
        if isinstance(attachments, list) and attachments:
            context["_user_attachments"] = attachments
        return context

    def _build_llm_client(self, payload: dict[str, Any]) -> Any:
        if self.llm_client_factory is not None:
            return self.llm_client_factory(payload)

        from wechat_relationship_ai.infrastructure.llm_client import OpenAICompatibleClient
        from wechat_relationship_ai.agent.config_files import model_selection

        config_provider, config_model = model_selection("agent")

        return OpenAICompatibleClient(
            provider=payload.get("provider") or config_provider or None,
            model=payload.get("model") or config_model or None,
            raw_output_dir=self.agent_raw_output_dir(),
            temperature=0.2,
        )

    def _build_executor(self, client: Any, registry: Any, payload: dict[str, Any] | None = None) -> Any:
        payload = payload or {}
        max_iterations = self._bounded_int(payload.get("max_iterations"), default=self.max_iterations, upper=self.max_iterations)
        max_tool_calls = self._bounded_int(payload.get("max_tool_calls"), default=self.max_tool_calls, upper=self.max_tool_calls)
        max_images_per_run = self._bounded_int(
            payload.get("max_images_per_run"),
            default=self.max_images_per_run,
            upper=self.max_images_per_run,
        )
        if self.executor_factory is not None:
            return self.executor_factory(
                client,
                registry,
                max_iterations,
                max_tool_calls,
                max_images_per_run,
            )

        from wechat_relationship_ai.agent.executor import AgentExecutor

        return AgentExecutor(
            llm_client=client,
            tool_registry=registry,
            max_iterations=max_iterations,
            max_tool_calls=max_tool_calls,
            max_images_per_run=max_images_per_run,
        )

    def _bounded_int(self, value: Any, *, default: int, upper: int) -> int:
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            return default
        return max(0, min(parsed, upper))

    def _request_id_for_payload(self, payload: dict[str, Any]) -> str:
        requested = str(payload.get("run_id") or "").strip()
        safe_requested = "".join(char for char in requested if char.isalnum() or char in {"_", "-"})
        return safe_requested if safe_requested and safe_requested == requested else new_request_id()

    def _public_message(self, message: Any) -> dict[str, Any]:
        payload = message.model_dump()
        if payload.get("type") == "tool_result":
            return self._public_tool_result_message(payload)
        if payload.get("type") != "tool_call":
            return payload

        content = payload.get("content")
        if not isinstance(content, dict):
            return payload

        arguments = content.get("arguments")
        payload["content"] = {
            "tool": content.get("tool"),
            "argument_keys": sorted(arguments) if isinstance(arguments, dict) else [],
        }
        return payload

    def _public_tool_result_message(self, payload: dict[str, Any]) -> dict[str, Any]:
        content = payload.get("content")
        if not isinstance(content, dict):
            return payload
        data = content.get("data")
        if not isinstance(data, dict):
            return payload

        public_payload = dict(payload)
        public_content = dict(content)
        public_data = dict(data)
        for key in SENSITIVE_TOOL_RESULT_FIELDS:
            if key in public_data:
                public_data[key] = "[omitted]"
        public_content["data"] = public_data
        public_payload["content"] = public_content
        return public_payload

    def _persist_message_artifacts(
        self,
        message: dict[str, Any],
        *,
        request_id: str,
    ) -> list[dict[str, Any]]:
        if self.artifact_store is None or message.get("type") != "tool_result":
            return []
        content = message.get("content")
        if not isinstance(content, dict) or content.get("success") is not True:
            return []
        data = content.get("data")
        artifacts = self._artifacts_from_tool_data(
            data,
            tool_name=str(content.get("tool") or ""),
        )
        if not artifacts:
            return []

        persisted: list[dict[str, Any]] = []
        refs: list[dict[str, Any]] = []
        for artifact in artifacts:
            try:
                record = self.artifact_store.create(
                    artifact,
                    run_id=request_id,
                    tool_name=str(content.get("tool") or "") or None,
                )
            except Exception as exc:
                self.event_bus.publish(
                    "artifact.failed",
                    {
                        "tool": content.get("tool"),
                        "artifact_type": artifact.get("artifact_type"),
                        "error_type": type(exc).__name__,
                    },
                    request_id=request_id,
                )
                continue
            persisted.append(record)
            refs.append(self._artifact_ref(record))
        if refs:
            content["artifacts"] = refs
        return persisted

    def _artifacts_from_tool_data(self, data: Any, *, tool_name: str) -> list[dict[str, Any]]:
        if not isinstance(data, dict):
            return []
        artifacts: list[dict[str, Any]] = []

        explicit_artifacts = data.get("artifacts")
        if isinstance(explicit_artifacts, list):
            artifacts.extend(
                item
                for item in explicit_artifacts
                if isinstance(item, dict) and item.get("artifact_type") in ARTIFACT_COMPAT_TYPES
            )
        explicit_artifact = data.get("artifact")
        if isinstance(explicit_artifact, dict) and explicit_artifact.get("artifact_type") in ARTIFACT_COMPAT_TYPES:
            artifacts.append(explicit_artifact)

        if self._looks_like_chart(data):
            artifacts.append(self._chart_artifact(data, tool_name=tool_name))
        if self._looks_like_image(data):
            artifacts.append(self._image_artifact(data, tool_name=tool_name))
        if self._looks_like_evidence_list(data):
            artifacts.append(self._evidence_artifact(data, tool_name=tool_name))

        return self._dedupe_artifacts(artifacts)

    def _chart_artifact(self, chart: dict[str, Any], *, tool_name: str) -> dict[str, Any]:
        title = str(chart.get("title") or "Agent 图表")
        return {
            "artifact_type": "chart",
            "title": title,
            "status": "completed",
            "tool_name": tool_name or None,
            "content": {
                "chart": chart,
            },
            "metadata": {
                "kind": chart.get("kind"),
                "points_count": len(chart.get("points") or []),
                "series_count": len(chart.get("series") or []),
            },
        }

    def _image_artifact(self, image: dict[str, Any], *, tool_name: str) -> dict[str, Any]:
        return {
            "artifact_type": "image",
            "title": str(image.get("title") or "生成图片"),
            "status": "completed",
            "tool_name": tool_name or None,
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

    def _evidence_artifact(self, data: dict[str, Any], *, tool_name: str) -> dict[str, Any]:
        results = data.get("results") if isinstance(data.get("results"), list) else []
        return {
            "artifact_type": "evidence_list",
            "title": "检索证据",
            "status": "completed",
            "tool_name": tool_name or None,
            "content": {
                "query": data.get("query"),
                "results": results,
                "count": data.get("count", len(results)),
                "index_meta": data.get("index_meta") or {},
            },
            "metadata": {
                "count": data.get("count", len(results)),
            },
        }

    def _dedupe_artifacts(self, artifacts: list[dict[str, Any]]) -> list[dict[str, Any]]:
        deduped: list[dict[str, Any]] = []
        seen: set[str] = set()
        for artifact in artifacts:
            key = str(artifact.get("artifact_id") or "") or repr(
                (
                    artifact.get("artifact_type"),
                    artifact.get("title"),
                    artifact.get("content"),
                )
            )
            if key in seen:
                continue
            seen.add(key)
            deduped.append(artifact)
        return deduped

    def _looks_like_chart(self, data: dict[str, Any]) -> bool:
        return (
            isinstance(data.get("kind"), str)
            and (
                isinstance(data.get("points"), list)
                or isinstance(data.get("series"), list)
            )
        )

    def _looks_like_image(self, data: dict[str, Any]) -> bool:
        return isinstance(data.get("image_url"), str) or isinstance(data.get("image_path"), str)

    def _looks_like_evidence_list(self, data: dict[str, Any]) -> bool:
        return isinstance(data.get("results"), list) and (
            "query" in data
            or "index_meta" in data
            or all(isinstance(item, dict) and "chunk_id" in item for item in data.get("results", [])[:3])
        )

    def _artifact_ref(self, artifact: dict[str, Any]) -> dict[str, Any]:
        return {
            "artifact_id": artifact.get("artifact_id"),
            "artifact_type": artifact.get("artifact_type"),
            "title": artifact.get("title"),
            "status": artifact.get("status"),
        }

    def _public_artifact_event_payload(self, artifact: dict[str, Any]) -> dict[str, Any]:
        return {
            "artifact_id": artifact.get("artifact_id"),
            "artifact_type": artifact.get("artifact_type"),
            "title": artifact.get("title"),
            "status": artifact.get("status"),
        }

    def _publish_tool_event(self, message: dict[str, Any], *, request_id: str) -> None:
        content = message.get("content")
        if message.get("type") == "tool_call" and isinstance(content, dict):
            self.event_bus.publish(
                "tool.call.start",
                {
                    "tool": content.get("tool"),
                    "argument_keys": content.get("argument_keys") or [],
                },
                request_id=request_id,
            )
        if message.get("type") == "tool_result" and isinstance(content, dict):
            self.event_bus.publish(
                "tool.call.end",
                {
                    "tool": content.get("tool"),
                    "success": content.get("success"),
                },
                request_id=request_id,
            )

    def _final_response_from_events(
        self,
        events: list[dict[str, Any]],
        *,
        user_input: str,
        messages: list[dict[str, Any]] | None = None,
    ) -> FinalAgentResponse:
        request_id = self._request_id_from_events(events)
        runtime_messages = [
            event["message"]
            for event in events
            if event.get("event") == "agent.message.update" and isinstance(event.get("message"), dict)
        ]
        artifact_records = [
            event["artifact"]
            for event in events
            if event.get("event") == "artifact.created" and isinstance(event.get("artifact"), dict)
        ]
        error_event = next((event for event in events if event.get("event") == "error"), None)
        error_message = next(
            (
                message
                for message in runtime_messages
                if message.get("type") == "error" and str(message.get("content") or "").strip()
            ),
            None,
        )
        text_messages = [
            str(message.get("content") or "")
            for message in runtime_messages
            if message.get("type") == "text" and str(message.get("content") or "").strip()
        ]
        workspace_answer = "\n\n".join(text_messages).strip()
        status = "failed" if error_event or error_message else "completed"
        if isinstance(error_event, dict):
            error = str(error_event.get("content") or "")
        elif isinstance(error_message, dict):
            error = str(error_message.get("content") or "")
        else:
            error = None
        answer = self._final_ack(
            workspace_answer=workspace_answer,
            artifacts=artifact_records,
            status=status,
        )
        followups = self._final_followups(artifact_records)
        local_result = self._local_result_from_runtime_messages(runtime_messages)
        activity = self._activity_from_events(events)
        assistant_message = {"role": "assistant", "content": answer, "followups": followups}
        if local_result["intermediate_outputs"]:
            assistant_message["intermediate_outputs"] = local_result["intermediate_outputs"]
        stored_messages = self._final_chat_messages(
            messages,
            user_input=user_input,
            assistant_message=assistant_message,
        )

        return FinalAgentResponse(
            run_id=request_id,
            source="v2_fallback" if status == "failed" else "v2",
            answer=answer,
            workspace_answer=workspace_answer or error or answer,
            messages=stored_messages,
            runtime_messages=runtime_messages,
            activity=activity,
            followups=followups,
            artifacts=artifact_records,
            charts=local_result["charts"],
            images=local_result["images"],
            evidence=local_result["evidence"],
            evidence_summary=local_result["evidence_summary"],
            tools_used=local_result["tools_used"],
            safety=local_result["safety"],
            rag_meta=local_result["rag_meta"],
            intermediate_outputs=local_result["intermediate_outputs"],
            status=status,
            error=error,
        )

    def _activity_from_events(self, events: list[dict[str, Any]]) -> list[dict[str, Any]]:
        activity: list[dict[str, Any]] = []
        run_started_at = self._event_timestamp(events[0]) if events else None
        tool_started_at_by_name: dict[str, float] = {}
        step_started_at: dict[str, float] = {}
        for event in events:
            event_name = str(event.get("event") or "")
            event_timestamp = self._event_timestamp(event)
            elapsed_seconds = self._elapsed_seconds(run_started_at, event_timestamp)
            if event_name == "agent.message.update":
                message = event.get("message")
                if not isinstance(message, dict):
                    continue
                message_type = str(message.get("type") or "")
                content = message.get("content")
                if message_type == "thinking":
                    if isinstance(content, dict) and content.get("type") == "routing":
                        self._upsert_activity_step(
                            activity,
                            {
                                "type": "routing",
                                "label": content.get("label") or f"选择工具：{content.get('selected_tool') or '工具路由'}",
                                "status": content.get("status") or "completed",
                                "step_id": content.get("step_id") or "route",
                                "route": content.get("route"),
                                "selected_tool": content.get("selected_tool"),
                                "reason": content.get("reason"),
                                "elapsed_seconds": elapsed_seconds,
                            },
                            step_started_at=step_started_at,
                            timestamp=event_timestamp,
                        )
                        continue
                    if isinstance(content, dict) and content.get("type") == "progress":
                        self._upsert_activity_step(
                            activity,
                            {
                                "type": "progress",
                                "label": content.get("label") or "执行工具步骤",
                                "status": content.get("status") or "running",
                                "step_id": content.get("step_id"),
                                "tool": content.get("tool"),
                                "elapsed_seconds": elapsed_seconds,
                                **{
                                    key: value
                                    for key, value in content.items()
                                    if key
                                    not in {
                                        "type",
                                        "label",
                                        "status",
                                        "step_id",
                                        "tool",
                                    }
                                },
                            },
                            step_started_at=step_started_at,
                            timestamp=event_timestamp,
                        )
                        continue
                    self._upsert_activity_step(
                        activity,
                        {
                            "type": "thinking",
                            "label": "开始运行 Agent",
                            "status": "running",
                            "step_id": "agent_start",
                            "elapsed_seconds": elapsed_seconds,
                        },
                        step_started_at=step_started_at,
                        timestamp=event_timestamp,
                    )
                elif message_type == "tool_call" and isinstance(content, dict):
                    tool_name = str(content.get("tool") or "")
                    if tool_name and event_timestamp is not None:
                        tool_started_at_by_name[tool_name] = event_timestamp
                    self._upsert_activity_step(
                        activity,
                        {
                            "type": "tool_call",
                            "label": f"调用工具：{content.get('tool') or 'unknown'}",
                            "tool": content.get("tool"),
                            "status": "running",
                            "step_id": f"tool_{content.get('tool') or 'unknown'}",
                            "elapsed_seconds": elapsed_seconds,
                        },
                        step_started_at=step_started_at,
                        timestamp=event_timestamp,
                    )
                elif message_type == "tool_result" and isinstance(content, dict):
                    success = content.get("success") is True
                    tool_name = str(content.get("tool") or "")
                    duration_seconds = self._elapsed_seconds(
                        tool_started_at_by_name.get(tool_name),
                        event_timestamp,
                    )
                    self._upsert_activity_step(
                        activity,
                        {
                            "type": "tool_result",
                            "label": f"工具返回：{content.get('tool') or 'unknown'}",
                            "tool": content.get("tool"),
                            "status": "completed" if success else "failed",
                            "success": success,
                            "step_id": f"tool_{content.get('tool') or 'unknown'}",
                            "elapsed_seconds": elapsed_seconds,
                            "duration_seconds": duration_seconds,
                            "artifact_count": len(content.get("artifacts") or []),
                            "error": content.get("error") if not success else None,
                        },
                        step_started_at=step_started_at,
                        timestamp=event_timestamp,
                    )
                elif message_type == "error":
                    activity.append(
                        {
                            "type": "error",
                            "label": "Agent 运行异常",
                            "status": "failed",
                            "error": str(content or ""),
                            "elapsed_seconds": elapsed_seconds,
                        }
                    )
            elif event_name == "artifact.created":
                artifact = event.get("artifact")
                if not isinstance(artifact, dict):
                    continue
                activity.append(
                    {
                        "type": "artifact",
                        "label": f"生成产物：{artifact.get('title') or artifact.get('artifact_type') or 'artifact'}",
                        "status": artifact.get("status") or "completed",
                        "artifact_id": artifact.get("artifact_id"),
                        "artifact_type": artifact.get("artifact_type"),
                        "elapsed_seconds": elapsed_seconds,
                    }
                )
            elif event_name == "error":
                activity.append(
                    {
                        "type": "error",
                        "label": "Agent 运行异常",
                        "status": "failed",
                        "error": str(event.get("content") or ""),
                        "elapsed_seconds": elapsed_seconds,
                    }
                )
        self._finish_activity_steps(activity, step_started_at=step_started_at, final_timestamp=self._event_timestamp(events[-1]) if events else None)
        return activity

    def _upsert_activity_step(
        self,
        activity: list[dict[str, Any]],
        item: dict[str, Any],
        *,
        step_started_at: dict[str, float],
        timestamp: float | None,
    ) -> None:
        step_id = str(item.get("step_id") or "")
        status = str(item.get("status") or "")
        existing_index = next(
            (index for index, existing in enumerate(activity) if step_id and existing.get("step_id") == step_id),
            None,
        )
        if step_id and existing_index is None:
            self._finish_activity_steps(
                activity,
                step_started_at=step_started_at,
                final_timestamp=timestamp,
                except_step_id=step_id,
            )
        if status == "running":
            self._finish_activity_steps(
                activity,
                step_started_at=step_started_at,
                final_timestamp=timestamp,
                except_step_id=step_id,
            )
            if step_id and timestamp is not None:
                step_started_at.setdefault(step_id, timestamp)

        if existing_index is None:
            if status and status != "running":
                duration = self._elapsed_seconds(step_started_at.get(step_id), timestamp)
                if duration is not None:
                    item["elapsed_seconds"] = duration
                    item["duration_seconds"] = duration
                if step_id:
                    step_started_at.pop(step_id, None)
            activity.append({key: value for key, value in item.items() if value is not None})
            return

        existing = activity[existing_index]
        merged = {**existing, **{key: value for key, value in item.items() if value is not None}}
        if status and status != "running":
            duration = self._elapsed_seconds(step_started_at.get(step_id), timestamp)
            if duration is not None:
                merged["elapsed_seconds"] = duration
                merged["duration_seconds"] = duration
            elif existing.get("status") != "running":
                merged["elapsed_seconds"] = existing.get("elapsed_seconds", merged.get("elapsed_seconds"))
                merged["duration_seconds"] = existing.get("duration_seconds", merged.get("duration_seconds"))
            if step_id:
                step_started_at.pop(step_id, None)
        activity[existing_index] = {key: value for key, value in merged.items() if value is not None}

    def _finish_activity_steps(
        self,
        activity: list[dict[str, Any]],
        *,
        step_started_at: dict[str, float],
        final_timestamp: float | None,
        except_step_id: str | None = None,
    ) -> None:
        for item in activity:
            step_id = str(item.get("step_id") or "")
            if not step_id or step_id == except_step_id or item.get("status") != "running":
                continue
            duration = self._elapsed_seconds(step_started_at.get(step_id), final_timestamp)
            if duration is not None:
                item["elapsed_seconds"] = duration
                item["duration_seconds"] = duration
            item["status"] = "completed"
            step_started_at.pop(step_id, None)

    def _event_timestamp(self, event: dict[str, Any]) -> float | None:
        value = event.get("timestamp")
        if isinstance(value, (int, float)):
            return float(value)
        message = event.get("message")
        if isinstance(message, dict) and isinstance(message.get("timestamp"), (int, float)):
            return float(message["timestamp"])
        return None

    def _elapsed_seconds(self, start: float | None, end: float | None) -> float | None:
        if start is None or end is None:
            return None
        return round(max(0.0, end - start), 1)

    def _request_id_from_events(self, events: list[dict[str, Any]]) -> str:
        for event in events:
            request_id = event.get("request_id")
            if isinstance(request_id, str) and request_id:
                return request_id
        return new_request_id()

    def _final_ack(self, *, workspace_answer: str, artifacts: list[dict[str, Any]], status: str) -> str:
        if status == "failed":
            return "Agent 运行失败，原因放工作区了。"
        artifact_types = {str(item.get("artifact_type") or "") for item in artifacts if isinstance(item, dict)}
        if {"chart", "evidence_list"} <= artifact_types:
            return "好的，图和上下文放工作区了。"
        if "comic_book" in artifact_types:
            return "漫画书已生成，放工作区了。"
        if "chart" in artifact_types:
            return "好的，图放工作区了。"
        if "image" in artifact_types:
            return "图片生成好了，放工作区了。"
        if "evidence_list" in artifact_types:
            return "好的，用到的上下文放工作区了。"
        if workspace_answer:
            return "好的，结果放工作区了。"
        return "好的，Agent 已完成。"

    def _final_followups(self, artifacts: list[dict[str, Any]]) -> list[str]:
        artifact_types = [str(item.get("artifact_type") or "") for item in artifacts if isinstance(item, dict)]
        followups: list[str] = []
        if "chart" in artifact_types:
            followups.append("把关键变化点标出来")
        if "evidence_list" in artifact_types:
            followups.append("把用到的上下文按 session 归类一下")
        if "comic_book" in artifact_types:
            followups.append("重试失败的漫画页")
            followups.append("把漫画书改成另一种画风")
        if "image" in artifact_types:
            followups.append("换一个风格再生成")
        followups.append("继续追问这个结果")
        return followups[:3]

    def _final_chat_messages(
        self,
        messages: list[dict[str, Any]] | None,
        *,
        user_input: str,
        assistant_message: dict[str, Any],
    ) -> list[dict[str, Any]]:
        if messages:
            return [*messages, assistant_message]
        return [{"role": "user", "content": user_input}, assistant_message]

    def _local_result_from_runtime_messages(self, messages: list[dict[str, Any]]) -> dict[str, Any]:
        charts: list[dict[str, Any]] = []
        images: list[dict[str, Any]] = []
        evidence: list[dict[str, Any]] = []
        evidence_summary: dict[str, Any] = {}
        rag_meta: dict[str, Any] = {}
        intermediate_outputs: list[dict[str, Any]] = []
        tools_used: list[str] = []
        safety: dict[str, Any] = {
            "raw_data_access": False,
            "private_file_write": False,
            "cloud_api_used": False,
        }

        for message in messages:
            content = message.get("content")
            if message.get("type") != "tool_result" or not isinstance(content, dict):
                continue
            tool_name = str(content.get("tool") or "")
            if tool_name and tool_name not in tools_used:
                tools_used.append(tool_name)
            if content.get("success") is not True:
                continue
            data = content.get("data")
            if not isinstance(data, dict):
                continue
            if self._looks_like_chart(data):
                charts.append(data)
            image = data.get("image") if isinstance(data.get("image"), dict) else data if self._looks_like_image(data) else None
            if isinstance(image, dict):
                images.append(image)
            results = data.get("results") if isinstance(data.get("results"), list) else None
            data_evidence = data.get("evidence") if isinstance(data.get("evidence"), list) else None
            if data_evidence:
                evidence.extend(item for item in data_evidence if isinstance(item, dict))
            elif results and self._looks_like_evidence_list(data):
                evidence.extend(item for item in results if isinstance(item, dict))
            if isinstance(data.get("evidence_summary"), dict):
                evidence_summary = data["evidence_summary"]
            if isinstance(data.get("rag_meta"), dict):
                rag_meta = data["rag_meta"]
            for output in data.get("intermediate_outputs") or []:
                if isinstance(output, dict):
                    intermediate_outputs.append(output)
            if isinstance(data.get("safety"), dict):
                safety.update(data["safety"])
            for tool in data.get("tools_used") or []:
                tool_value = str(tool)
                if tool_value and tool_value not in tools_used:
                    tools_used.append(tool_value)

        if not evidence_summary and evidence:
            session_ids = sorted(
                {
                    item.get("session_id")
                    for item in evidence
                    if isinstance(item, dict) and item.get("session_id") is not None
                }
            )
            evidence_summary = {
                "matched_chunks": len(evidence),
                "matched_sessions": len(session_ids),
                "session_ids": session_ids[:10],
            }

        return {
            "charts": self._dedupe_payloads(charts),
            "images": self._dedupe_payloads(images),
            "evidence": evidence[:12],
            "evidence_summary": evidence_summary,
            "tools_used": tools_used,
            "safety": safety,
            "rag_meta": rag_meta,
            "intermediate_outputs": self._dedupe_payloads(intermediate_outputs)[:12],
        }

    def _dedupe_payloads(self, items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        deduped: list[dict[str, Any]] = []
        seen: set[str] = set()
        for item in items:
            key = repr(item)
            if key in seen:
                continue
            seen.add(key)
            deduped.append(item)
        return deduped
