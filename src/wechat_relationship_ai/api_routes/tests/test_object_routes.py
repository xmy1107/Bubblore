from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from wechat_relationship_ai.api_routes.object_routes import ObjectRouteDeps, register_object_routes


class StubObjectService:
    def __init__(self, *, empty_active: bool = False) -> None:
        self.activated: str | None = None
        self.created: dict[str, Any] | None = None
        self.ran_steps: list[tuple[str, str]] = []
        self.ran_all: list[str] = []
        self.empty_active = empty_active

    def list_objects(self) -> dict[str, Any]:
        return {
            "active_object_id": None if self.empty_active else "demo-object",
            "active_source": ".env" if not self.empty_active else None,
            "object_root": "data/objects",
            "objects": [{"object_id": "demo-object"}],
            "steps": [],
        }

    def active_object(self) -> dict[str, Any] | None:
        if self.empty_active:
            return None
        return {"object_id": "demo-object", "active": True}

    def create_object(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not payload.get("chat_json_text"):
            raise ValueError("聊天 JSON 文件不能为空")
        self.created = payload
        return {"object_id": "demo-object", "active": True}

    def activate_object(self, object_id: str) -> dict[str, Any]:
        if object_id == "missing":
            raise ValueError("对象不存在")
        self.activated = object_id
        return {"object_id": object_id, "active": True}

    def pipeline_status(self, object_id: str) -> dict[str, Any]:
        if object_id == "missing":
            raise ValueError("对象不存在")
        return {
            "object_id": object_id,
            "steps": {
                "relationship_profile": {
                    "step_id": "relationship_profile",
                    "label": "生成关系配置",
                    "status": "pending",
                }
            },
        }

    def run_step(self, object_id: str, step_id: str) -> dict[str, Any]:
        self.ran_steps.append((object_id, step_id))
        return self.pipeline_status(object_id)

    def run_all(self, object_id: str) -> dict[str, Any]:
        self.ran_all.append(object_id)
        return self.pipeline_status(object_id)


def make_client(service: StubObjectService) -> TestClient:
    app = FastAPI()
    register_object_routes(
        app,
        ObjectRouteDeps(
            object_service=lambda: service,
            clear_artifact_caches=lambda: None,
        ),
    )
    return TestClient(app)


def test_object_routes_create_list_activate_and_queue_runs() -> None:
    service = StubObjectService()
    client = make_client(service)

    assert client.get("/api/objects").json()["active_object_id"] == "demo-object"
    assert client.get("/api/objects/active").json()["object_id"] == "demo-object"

    created = client.post("/api/objects", json={"chat_json_text": "{}"}).json()
    assert created["object_id"] == "demo-object"
    assert service.created == {"chat_json_text": "{}"}

    activated = client.post("/api/objects/demo-object/activate").json()
    assert activated["active"] is True
    assert service.activated == "demo-object"

    queued = client.post("/api/objects/demo-object/pipeline/relationship_profile/run").json()
    assert queued["queued_step"] == "relationship_profile"
    assert service.ran_steps == [("demo-object", "relationship_profile")]

    all_queued = client.post("/api/objects/demo-object/pipeline/run-all").json()
    assert all_queued["queued"] == "all"
    assert service.ran_all == ["demo-object"]


def test_object_routes_map_validation_errors() -> None:
    service = StubObjectService()
    client = make_client(service)

    assert client.post("/api/objects", json={}).status_code == 400
    assert client.post("/api/objects/missing/activate").status_code == 404
    assert client.get("/api/objects/missing/pipeline/status").status_code == 404


def test_object_routes_active_empty_includes_root_metadata() -> None:
    client = make_client(StubObjectService(empty_active=True))

    payload = client.get("/api/objects/active").json()

    assert payload == {
        "active_object_id": None,
        "active_source": None,
        "object_root": "data/objects",
    }
