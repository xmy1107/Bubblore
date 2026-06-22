from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from fastapi import Body, Depends, FastAPI, HTTPException, Query
from fastapi.responses import StreamingResponse

from wechat_relationship_ai.core.events import EventBus, new_request_id


@dataclass(frozen=True)
class PkRouteDeps:
    load_summary: Callable[[], dict[str, Any]]
    as_display: Callable[[Any], Any]
    pk_service: Callable[[], Any]
    event_bus: Callable[[], EventBus] | None = None


def register_pk_routes(app: FastAPI, deps: PkRouteDeps) -> None:
    def events() -> EventBus:
        if deps.event_bus is not None:
            return deps.event_bus()
        runtime = getattr(app.state, "runtime", None)
        return getattr(runtime, "events", EventBus())

    def encode_event(item: dict[str, Any]) -> str:
        return json.dumps(item, ensure_ascii=False) + "\n"

    def pk_event_stream(
        *,
        action: str,
        payload: dict[str, Any],
        summary: dict[str, Any],
    ):
        request_id = new_request_id()
        event_bus = events()
        event_bus.publish("pk.round.start", {"action": action}, request_id=request_id)
        yield encode_event({"event": "pk.round.start", "request_id": request_id, "action": action})
        try:
            service_result = deps.pk_service().start(payload, summary) if action == "start" else deps.pk_service().add_round(payload, summary)
            result = deps.as_display(service_result)
            event_bus.publish(
                "pk.round.end",
                {
                    "action": action,
                    "session_id": service_result.get("session_id"),
                    "round_count": service_result.get("round_count"),
                    "source": service_result.get("source"),
                },
                request_id=request_id,
            )
            yield encode_event({"event": "pk.result", "request_id": request_id, "result": result})
            yield encode_event({"event": "pk.round.end", "request_id": request_id, "status": "ok"})
        except ValueError as exc:
            event_bus.publish("error", {"type": type(exc).__name__, "action": action}, request_id=request_id)
            yield encode_event({"event": "error", "request_id": request_id, "status": "bad_request", "content": str(exc)})
        except FileNotFoundError as exc:
            event_bus.publish("error", {"type": type(exc).__name__, "action": action}, request_id=request_id)
            yield encode_event({"event": "error", "request_id": request_id, "status": "not_found", "content": str(exc)})
        except Exception as exc:
            event_bus.publish("error", {"type": type(exc).__name__, "action": action}, request_id=request_id)
            yield encode_event({"event": "error", "request_id": request_id, "status": "error", "content": str(exc)})

    def pk_preview_response(payload: dict[str, Any], summary: dict[str, Any]) -> dict[str, Any]:
        try:
            return deps.as_display(deps.pk_service().preview(payload, summary))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/pk/simulate")
    def pk_simulate(
        payload: dict[str, Any] = Body(default_factory=dict),
        summary: dict[str, Any] = Depends(deps.load_summary),
    ) -> dict[str, Any]:
        return pk_preview_response(payload, summary)

    @app.post("/api/pk/preview")
    def pk_preview(
        payload: dict[str, Any] = Body(default_factory=dict),
        summary: dict[str, Any] = Depends(deps.load_summary),
    ) -> dict[str, Any]:
        return pk_preview_response(payload, summary)

    @app.get("/api/pk/sessions")
    def pk_sessions(limit: int = Query(default=30, ge=1, le=200)) -> dict[str, Any]:
        return deps.as_display(deps.pk_service().list_sessions(limit=limit))

    @app.get("/api/pk/sessions/{session_id}")
    def pk_session_detail(session_id: str) -> dict[str, Any]:
        result = deps.pk_service().session_detail(session_id)
        if result is None:
            raise HTTPException(status_code=404, detail=f"PK session not found: {session_id}")
        return deps.as_display(result)

    @app.delete("/api/pk/sessions/{session_id}")
    def pk_session_delete(session_id: str) -> dict[str, Any]:
        if not deps.pk_service().delete_session(session_id):
            raise HTTPException(status_code=404, detail=f"PK session not found: {session_id}")
        return {"deleted": True, "session_id": session_id}

    @app.post("/api/pk/start")
    def pk_start(
        payload: dict[str, Any] = Body(default_factory=dict),
        summary: dict[str, Any] = Depends(deps.load_summary),
    ) -> dict[str, Any]:
        try:
            return deps.as_display(deps.pk_service().start(payload, summary))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/pk/start-events")
    def pk_start_events(
        payload: dict[str, Any] = Body(default_factory=dict),
        summary: dict[str, Any] = Depends(deps.load_summary),
    ) -> StreamingResponse:
        return StreamingResponse(
            pk_event_stream(action="start", payload=payload, summary=summary),
            media_type="application/x-ndjson",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @app.post("/api/pk/round")
    def pk_round(
        payload: dict[str, Any] = Body(default_factory=dict),
        summary: dict[str, Any] = Depends(deps.load_summary),
    ) -> dict[str, Any]:
        try:
            return deps.as_display(deps.pk_service().add_round(payload, summary))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/pk/round-events")
    def pk_round_events(
        payload: dict[str, Any] = Body(default_factory=dict),
        summary: dict[str, Any] = Depends(deps.load_summary),
    ) -> StreamingResponse:
        return StreamingResponse(
            pk_event_stream(action="round", payload=payload, summary=summary),
            media_type="application/x-ndjson",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
