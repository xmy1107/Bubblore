from __future__ import annotations

import json
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from wechat_relationship_ai.api_routes.pk_routes import PkRouteDeps, register_pk_routes


def summary_fixture() -> dict[str, Any]:
    return {"summary_id": "fixture"}


def as_display(payload: Any) -> Any:
    return {"display": payload}


class StubPkService:
    def preview(self, payload: dict[str, Any], summary: dict[str, Any]) -> dict[str, Any]:
        message = str(payload.get("message") or "").strip()
        if not message:
            raise ValueError("message is required")
        return {"method": "preview", "message": message, "summary_id": summary["summary_id"]}

    def list_sessions(self, *, limit: int) -> dict[str, Any]:
        return {"method": "list_sessions", "limit": limit}

    def session_detail(self, session_id: str) -> dict[str, Any] | None:
        if session_id == "pk1":
            return {"method": "session_detail", "session_id": session_id}
        return None

    def delete_session(self, session_id: str) -> bool:
        return session_id == "pk1"

    def start(self, payload: dict[str, Any], summary: dict[str, Any]) -> dict[str, Any]:
        event = str(payload.get("event") or "").strip()
        if not event:
            raise ValueError("event is required")
        return {"method": "start", "event": event, "summary_id": summary["summary_id"]}

    def add_round(self, payload: dict[str, Any], summary: dict[str, Any]) -> dict[str, Any]:
        session_id = str(payload.get("session_id") or "").strip()
        message = str(payload.get("message") or "").strip()
        if not session_id:
            raise ValueError("session_id is required")
        if not message:
            raise ValueError("message is required")
        if session_id == "missing":
            raise FileNotFoundError("PK session not found: missing")
        return {
            "method": "add_round",
            "session_id": session_id,
            "message": message,
            "summary_id": summary["summary_id"],
        }


def make_client() -> TestClient:
    app = FastAPI()
    register_pk_routes(
        app,
        PkRouteDeps(
            load_summary=summary_fixture,
            as_display=as_display,
            pk_service=StubPkService,
        ),
    )
    return TestClient(app)


def test_pk_preview_routes_call_service_and_map_validation_errors() -> None:
    client = make_client()

    assert client.post("/api/pk/simulate", json={"message": "冷淡后怎么说"}).json() == {
        "display": {"method": "preview", "message": "冷淡后怎么说", "summary_id": "fixture"}
    }
    assert client.post("/api/pk/preview", json={"message": "补充视角"}).json() == {
        "display": {"method": "preview", "message": "补充视角", "summary_id": "fixture"}
    }
    response = client.post("/api/pk/preview", json={})
    assert response.status_code == 400
    assert response.json()["detail"] == "message is required"


def test_pk_session_routes_list_detail_and_delete() -> None:
    client = make_client()

    assert client.get("/api/pk/sessions", params={"limit": 7}).json() == {
        "display": {"method": "list_sessions", "limit": 7}
    }
    assert client.get("/api/pk/sessions/pk1").json() == {
        "display": {"method": "session_detail", "session_id": "pk1"}
    }
    assert client.get("/api/pk/sessions/missing").status_code == 404
    assert client.delete("/api/pk/sessions/pk1").json() == {"deleted": True, "session_id": "pk1"}
    assert client.delete("/api/pk/sessions/missing").status_code == 404


def test_pk_start_and_round_routes_map_service_errors() -> None:
    client = make_client()

    assert client.post("/api/pk/start", json={"event": "一次争议"}).json() == {
        "display": {"method": "start", "event": "一次争议", "summary_id": "fixture"}
    }
    start_error = client.post("/api/pk/start", json={})
    assert start_error.status_code == 400
    assert start_error.json()["detail"] == "event is required"

    assert client.post("/api/pk/round", json={"session_id": "pk1", "message": "补充"}).json() == {
        "display": {
            "method": "add_round",
            "session_id": "pk1",
            "message": "补充",
            "summary_id": "fixture",
        }
    }
    validation_error = client.post("/api/pk/round", json={"message": "补充"})
    assert validation_error.status_code == 400
    assert validation_error.json()["detail"] == "session_id is required"
    missing_error = client.post("/api/pk/round", json={"session_id": "missing", "message": "补充"})
    assert missing_error.status_code == 404
    assert missing_error.json()["detail"] == "PK session not found: missing"


def test_pk_event_streams_emit_result_and_end() -> None:
    client = make_client()

    response = client.post("/api/pk/start-events", json={"event": "一次争议"})

    assert response.status_code == 200
    events = [json.loads(line) for line in response.text.splitlines()]
    assert [event["event"] for event in events] == ["pk.round.start", "pk.result", "pk.round.end"]
    assert events[0]["action"] == "start"
    assert events[1]["result"] == {
        "display": {"method": "start", "event": "一次争议", "summary_id": "fixture"}
    }
    assert events[2]["status"] == "ok"


def test_pk_event_streams_emit_validation_error() -> None:
    client = make_client()

    response = client.post("/api/pk/round-events", json={"message": "补充"})

    assert response.status_code == 200
    events = [json.loads(line) for line in response.text.splitlines()]
    assert [event["event"] for event in events] == ["pk.round.start", "error"]
    assert events[1]["status"] == "bad_request"
    assert events[1]["content"] == "session_id is required"
