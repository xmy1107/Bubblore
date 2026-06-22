from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from fastapi import Body, Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, StreamingResponse


@dataclass(frozen=True)
class AgentRouteDeps:
    load_summary: Callable[[], dict[str, Any]]
    as_display: Callable[[Any], Any]
    agent_service: Callable[[], Any]
    personality_service: Callable[[], Any]
    image_generation_service: Callable[[], Any] | None = None


def register_agent_routes(app: FastAPI, deps: AgentRouteDeps) -> None:
    def image_service() -> Any:
        if deps.image_generation_service is not None:
            return deps.image_generation_service()
        from wechat_relationship_ai.services.image_generation_service import ImageGenerationService

        return ImageGenerationService()

    @app.get("/api/agent/config")
    def agent_config() -> dict[str, Any]:
        from wechat_relationship_ai.agent.config_files import read_agent_config

        return read_agent_config()

    @app.post("/api/agent/config")
    def agent_config_update(payload: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
        from wechat_relationship_ai.agent.config_files import write_agent_config

        return write_agent_config(payload)

    @app.post("/api/personality-agent/chat")
    def personality_agent_chat(
        payload: dict[str, Any] = Body(default_factory=dict),
        summary: dict[str, Any] = Depends(deps.load_summary),
    ) -> dict[str, Any]:
        try:
            return deps.as_display(deps.personality_service().chat(payload, summary))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/agent/images/{filename}")
    def agent_generated_image(filename: str) -> FileResponse:
        path = image_service().file_path(filename)
        if path is None:
            raise HTTPException(status_code=404, detail=f"Generated image not found: {filename}")
        return FileResponse(path)

    @app.post("/api/agent/run")
    def agent_run(
        payload: dict[str, Any] = Body(default_factory=dict),
        summary: dict[str, Any] = Depends(deps.load_summary),
    ) -> dict[str, Any]:
        try:
            return deps.as_display(deps.agent_service().run(payload, summary))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/agent/runs")
    def agent_runs(limit: int = Query(default=30, ge=1, le=200)) -> dict[str, Any]:
        return deps.as_display(deps.agent_service().list_runs(limit=limit))

    @app.get("/api/agent/runs/{run_id}")
    def agent_run_detail(run_id: str) -> dict[str, Any]:
        result = deps.agent_service().run_detail(run_id)
        if result is None:
            raise HTTPException(status_code=404, detail=f"Agent run not found: {run_id}")
        return deps.as_display(result)

    @app.delete("/api/agent/runs/{run_id}")
    def agent_run_delete(run_id: str) -> dict[str, Any]:
        if not deps.agent_service().delete_run(run_id):
            raise HTTPException(status_code=404, detail=f"Agent run not found: {run_id}")
        return {"deleted": True, "run_id": run_id}

    @app.post("/api/agent/artifacts/{artifact_id}/comic-pages/{page_no}/retry")
    def agent_comic_page_retry(
        artifact_id: str,
        page_no: int,
        payload: dict[str, Any] = Body(default_factory=dict),
    ) -> dict[str, Any]:
        try:
            return deps.as_display(deps.agent_service().retry_comic_page(artifact_id, page_no, payload))
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=f"Agent artifact not found: {artifact_id}") from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/agent/chat")
    def agent_chat(
        payload: dict[str, Any] = Body(default_factory=dict),
        summary: dict[str, Any] = Depends(deps.load_summary),
    ) -> dict[str, Any]:
        try:
            return deps.as_display(deps.agent_service().chat(payload, summary))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/agent/chat-events")
    async def agent_chat_events(
        request: Request,
        payload: dict[str, Any] = Body(default_factory=dict),
        summary: dict[str, Any] = Depends(deps.load_summary),
    ) -> StreamingResponse:
        async def stream():
            try:
                async for item in deps.agent_service().chat_events(payload, summary):
                    if await request.is_disconnected():
                        break
                    yield json.dumps(deps.as_display(item), ensure_ascii=False) + "\n"
            except ValueError as exc:
                error = {"event": "error", "content": str(exc)}
                yield json.dumps(error, ensure_ascii=False) + "\n"

        return StreamingResponse(
            stream(),
            media_type="application/x-ndjson",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
