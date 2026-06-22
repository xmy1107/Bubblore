from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from wechat_relationship_ai.api_routes.session_routes import SessionRouteDeps, register_session_routes


def summary_fixture() -> dict[str, Any]:
    return {"sessions": [{"session_id": 7, "coldness_score": 40}]}


def as_display(payload: Any) -> Any:
    return {"display": payload}


class StubSessionService:
    def list_sessions(
        self,
        summary: dict[str, Any],
        *,
        limit: int,
        offset: int,
        flag: str | None,
        min_coldness: float | None,
        max_coldness: float | None,
        order_by: str,
        descending: bool,
    ) -> dict[str, Any]:
        return {
            "summary_sessions": len(summary["sessions"]),
            "limit": limit,
            "offset": offset,
            "flag": flag,
            "min_coldness": min_coldness,
            "max_coldness": max_coldness,
            "order_by": order_by,
            "descending": descending,
        }

    def get_session_detail(self, summary: dict[str, Any], session_id: int) -> dict[str, Any] | None:
        if session_id == 7:
            return {"session_id": session_id, "summary_sessions": len(summary["sessions"])}
        return None


class StubMediaService:
    def __init__(self, media_path: Path, *, allowed: bool = True) -> None:
        self.media_path = media_path
        self.allowed = allowed
        self.prefer_thumb: bool | None = None

    def find_message_by_id(self, message_id: str) -> dict[str, Any] | None:
        if message_id == "m1":
            return {"message_id": "m1", "kind": "image"}
        return None

    def media_file_candidate(self, message: dict[str, Any], *, prefer_thumb: bool = False) -> Path | None:
        self.prefer_thumb = prefer_thumb
        return self.media_path

    def is_allowed_media_path(self, path: Path, kind: str) -> bool:
        return self.allowed


def make_client(media_service: StubMediaService) -> TestClient:
    app = FastAPI()
    register_session_routes(
        app,
        SessionRouteDeps(
            load_summary=summary_fixture,
            as_display=as_display,
            session_service=StubSessionService,
            media_service=lambda: media_service,
        ),
    )
    return TestClient(app)


def test_session_routes_register_and_map_query_params(tmp_path: Path) -> None:
    client = make_client(StubMediaService(tmp_path / "image.jpg"))

    sessions = client.get(
        "/api/sessions",
        params={
            "limit": 5,
            "offset": 2,
            "flag": "cold",
            "min_coldness": 30,
            "max_coldness": 80,
            "order_by": "coldness_score",
            "descending": "true",
        },
    ).json()
    assert sessions == {
        "display": {
            "summary_sessions": 1,
            "limit": 5,
            "offset": 2,
            "flag": "cold",
            "min_coldness": 30.0,
            "max_coldness": 80.0,
            "order_by": "coldness_score",
            "descending": True,
        }
    }
    assert client.get("/api/sessions/7").json() == {
        "display": {"session_id": 7, "summary_sessions": 1}
    }
    assert client.get("/api/sessions/999").status_code == 404


def test_media_route_serves_allowed_message_file(tmp_path: Path) -> None:
    media_path = tmp_path / "image.jpg"
    media_path.write_bytes(b"image-bytes")
    media_service = StubMediaService(media_path)
    client = make_client(media_service)

    response = client.get("/api/media/messages/m1.jpg")

    assert response.status_code == 200
    assert response.content == b"image-bytes"
    assert media_service.prefer_thumb is False


def test_media_route_handles_thumbnail_marker_and_rejections(tmp_path: Path) -> None:
    media_path = tmp_path / "image.jpg"
    media_path.write_bytes(b"image-bytes")
    media_service = StubMediaService(media_path, allowed=False)
    client = make_client(media_service)

    assert client.get("/api/media/messages/missing.jpg").status_code == 404
    assert client.get("/api/media/messages/m1.thumb.jpg").status_code == 403
    assert media_service.prefer_thumb is True
