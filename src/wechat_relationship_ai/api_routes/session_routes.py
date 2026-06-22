from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse


@dataclass(frozen=True)
class SessionRouteDeps:
    load_summary: Callable[[], dict[str, Any]]
    as_display: Callable[[Any], Any]
    session_service: Callable[[], Any]
    media_service: Callable[[], Any]


def register_session_routes(app: FastAPI, deps: SessionRouteDeps) -> None:
    @app.get("/api/sessions")
    def list_sessions(
        summary: dict[str, Any] = Depends(deps.load_summary),
        limit: int = Query(default=50, ge=1, le=1000),
        offset: int = Query(default=0, ge=0),
        flag: str | None = Query(default=None),
        min_coldness: float | None = Query(default=None, ge=0, le=100),
        max_coldness: float | None = Query(default=None, ge=0, le=100),
        order_by: Literal[
            "time",
            "session_id",
            "coldness_score",
            "sweetness_score",
            "care_score",
            "user_a_emotion_score",
            "user_b_emotion_score",
        ] = "session_id",
        descending: bool = False,
    ) -> dict[str, Any]:
        return deps.as_display(
            deps.session_service().list_sessions(
                summary,
                limit=limit,
                offset=offset,
                flag=flag,
                min_coldness=min_coldness,
                max_coldness=max_coldness,
                order_by=order_by,
                descending=descending,
            )
        )

    @app.get("/api/sessions/{session_id}")
    def get_session(session_id: int, summary: dict[str, Any] = Depends(deps.load_summary)) -> dict[str, Any]:
        detail = deps.session_service().get_session_detail(summary, session_id)
        if detail is not None:
            return deps.as_display(detail)
        raise HTTPException(status_code=404, detail=f"session not found: {session_id}")

    @app.get("/api/media/messages/{message_file}")
    def get_message_media(message_file: str) -> FileResponse:
        stem = Path(message_file).stem
        prefer_thumb = stem.endswith(".thumb")
        message_id = stem.removesuffix(".thumb")
        media_service = deps.media_service()
        message = media_service.find_message_by_id(message_id)
        if not message:
            raise HTTPException(status_code=404, detail=f"message media not found: {message_id}")
        path = media_service.media_file_candidate(message, prefer_thumb=prefer_thumb)
        if not path:
            raise HTTPException(status_code=404, detail=f"message media not found: {message_id}")
        resolved = path.resolve()
        if not media_service.is_allowed_media_path(resolved, str(message.get("kind") or "")):
            raise HTTPException(status_code=403, detail="message media path is outside configured media roots")
        return FileResponse(resolved)
