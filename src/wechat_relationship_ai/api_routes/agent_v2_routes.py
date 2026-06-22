from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi import Body, Depends, FastAPI, HTTPException
from fastapi.responses import StreamingResponse

from wechat_relationship_ai.agent.runtime import AgentRuntime
from wechat_relationship_ai.core.errors import NotFoundError
from wechat_relationship_ai.core.events import EventBus, new_request_id


@dataclass(frozen=True)
class AgentV2RouteDeps:
    load_summary: Callable[[], dict[str, Any]]
    agent_raw_output_dir: Callable[[], Path]
    tool_registry_builder: Callable[[dict[str, Any]], Any]
    agent_artifact_store: Callable[[], Any] | None = None
    event_bus: Callable[[], EventBus] | None = None


def register_agent_v2_routes(app: FastAPI, deps: AgentV2RouteDeps) -> None:
    def events() -> EventBus:
        if deps.event_bus is not None:
            return deps.event_bus()
        runtime = getattr(app.state, "runtime", None)
        return getattr(runtime, "events", EventBus())

    def agent_runtime() -> AgentRuntime:
        return AgentRuntime(
            tool_registry_builder=deps.tool_registry_builder,
            agent_raw_output_dir=deps.agent_raw_output_dir,
            event_bus=events(),
            artifact_store=deps.agent_artifact_store() if deps.agent_artifact_store else None,
        )

    async def run_agent_event_stream(payload: dict[str, Any], summary: dict[str, Any], *, sse: bool):
        runtime = agent_runtime()
        try:
            runtime.require_input(payload)
        except ValueError as exc:
            if str(exc) == "input is required":
                raise HTTPException(status_code=400, detail="input is required") from exc
            raise

        def encode(item: dict[str, Any]) -> str:
            text = json.dumps(item, ensure_ascii=False)
            return f"data: {text}\n\n" if sse else f"{text}\n"

        async def stream():
            async for item in runtime.run_events(payload, summary):
                yield encode(item)

        return stream()

    @app.post("/api/agent/run-v2")
    async def agent_run_v2(
        payload: dict[str, Any] = Body(default_factory=dict),
        summary: dict[str, Any] = Depends(deps.load_summary),
    ):
        """Agent V2: 带工具调用的流式 Agent。"""
        return StreamingResponse(
            await run_agent_event_stream(payload, summary, sse=True),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.post("/api/agent/run-v2-events")
    async def agent_run_v2_events(
        payload: dict[str, Any] = Body(default_factory=dict),
        summary: dict[str, Any] = Depends(deps.load_summary),
    ):
        """Agent V2 NDJSON event stream for frontend runtime integration."""
        return StreamingResponse(
            await run_agent_event_stream(payload, summary, sse=False),
            media_type="application/x-ndjson",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.get("/api/agent/tools")
    def agent_tools(summary: dict[str, Any] = Depends(deps.load_summary)) -> dict[str, Any]:
        """List all available tools with their OpenAI function schemas."""
        return agent_runtime().list_tools(summary)

    @app.post("/api/agent/tool-call")
    async def agent_tool_call(
        payload: dict[str, Any] = Body(default_factory=dict),
        summary: dict[str, Any] = Depends(deps.load_summary),
    ) -> dict[str, Any]:
        """Directly invoke a single tool and return its result."""
        tool_name = str(payload.get("tool", "")).strip()
        if not tool_name:
            raise HTTPException(status_code=400, detail="tool is required")

        arguments = payload.get("arguments") or {}
        if not isinstance(arguments, dict):
            raise HTTPException(status_code=400, detail="arguments must be a JSON object")

        try:
            return await agent_runtime().call_tool(
                summary,
                tool_name=tool_name,
                arguments=arguments,
                request_id=new_request_id(),
            )
        except NotFoundError as exc:
            raise HTTPException(
                status_code=404,
                detail=str(exc),
            ) from exc
