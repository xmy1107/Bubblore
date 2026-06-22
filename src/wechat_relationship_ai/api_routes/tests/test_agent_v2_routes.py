from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from wechat_relationship_ai.agent.tools.base import ToolResult
from wechat_relationship_ai.api_routes.agent_v2_routes import AgentV2RouteDeps, register_agent_v2_routes
from wechat_relationship_ai.core.events import EventBus


def summary_fixture() -> dict[str, Any]:
    return {"summary_id": "fixture"}


class StubRegistry:
    def __len__(self) -> int:
        return 1

    def to_openai_function_schemas(self) -> list[dict[str, Any]]:
        return [{"type": "function", "function": {"name": "mock_tool"}}]

    def list_tool_names(self) -> list[str]:
        return ["mock_tool"]

    def has(self, name: str) -> bool:
        return name == "mock_tool"

    async def execute(self, name: str, **kwargs: Any) -> ToolResult:
        return ToolResult(success=True, data={"name": name, "kwargs": kwargs}, metadata={"summary": "fixture"})


def make_client(event_bus: EventBus | None = None) -> TestClient:
    app = FastAPI()
    register_agent_v2_routes(
        app,
        AgentV2RouteDeps(
            load_summary=summary_fixture,
            agent_raw_output_dir=lambda: Path("/tmp/unused"),
            tool_registry_builder=lambda summary: StubRegistry(),
            event_bus=(lambda: event_bus) if event_bus else None,
        ),
    )
    return TestClient(app)


def test_agent_tools_route_lists_registered_tools() -> None:
    client = make_client()

    assert client.get("/api/agent/tools").json() == {
        "tools": [{"type": "function", "function": {"name": "mock_tool"}}],
        "tool_names": ["mock_tool"],
        "count": 1,
    }


def test_agent_tool_call_validates_and_executes_tool() -> None:
    event_bus = EventBus()
    events = []
    event_bus.subscribe(events.append)
    client = make_client(event_bus)

    assert client.post(
        "/api/agent/tool-call",
        json={"tool": "mock_tool", "arguments": {"value": 3}},
    ).json() == {
        "tool": "mock_tool",
        "arguments": {"value": 3},
        "result": {
            "success": True,
            "data": {"name": "mock_tool", "kwargs": {"value": 3}},
            "error": None,
            "metadata": {"summary": "fixture"},
        },
    }
    assert [event.type for event in events] == ["tool.call.start", "tool.call.end"]
    assert events[0].payload == {"tool": "mock_tool", "argument_keys": ["value"]}

    missing_tool = client.post("/api/agent/tool-call", json={})
    assert missing_tool.status_code == 400
    assert missing_tool.json()["detail"] == "tool is required"

    bad_arguments = client.post("/api/agent/tool-call", json={"tool": "mock_tool", "arguments": "bad"})
    assert bad_arguments.status_code == 400
    assert bad_arguments.json()["detail"] == "arguments must be a JSON object"

    unknown_tool = client.post("/api/agent/tool-call", json={"tool": "missing"})
    assert unknown_tool.status_code == 404
    assert unknown_tool.json()["detail"] == "Tool 'missing' not found. Available: ['mock_tool']"


def test_agent_run_v2_requires_input_before_building_executor() -> None:
    client = make_client()

    response = client.post("/api/agent/run-v2", json={})

    assert response.status_code == 400
    assert response.json()["detail"] == "input is required"

    ndjson_response = client.post("/api/agent/run-v2-events", json={})
    assert ndjson_response.status_code == 400
    assert ndjson_response.json()["detail"] == "input is required"
