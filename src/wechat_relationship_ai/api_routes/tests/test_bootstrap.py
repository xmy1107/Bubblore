from __future__ import annotations

from fastapi import FastAPI

from wechat_relationship_ai.api import app as legacy_app
from wechat_relationship_ai.webapi import api_deps
from wechat_relationship_ai.webapi.api_app import create_app
from wechat_relationship_ai.api_routes.bootstrap import register_api_routes


def test_register_api_routes_registers_full_public_surface() -> None:
    app = FastAPI()

    register_api_routes(app)

    paths = {route.path for route in app.routes}
    assert {
        "/",
        "/health",
        "/api/system/status",
        "/api/objects",
        "/api/objects/active",
        "/api/objects/{object_id}/activate",
        "/api/objects/{object_id}/pipeline/status",
        "/api/objects/{object_id}/pipeline/{step_id}/run",
        "/api/objects/{object_id}/pipeline/run-all",
        "/api/summary",
        "/api/sessions",
        "/api/sessions/{session_id}",
        "/api/media/messages/{message_file}",
        "/api/findings",
        "/api/trait-event-graph",
        "/api/metrics/timeseries",
        "/api/flags",
        "/api/search",
        "/api/rag/query",
        "/api/vector-rag/query",
        "/api/pk/start",
        "/api/pk/start-events",
        "/api/pk/round",
        "/api/pk/round-events",
        "/api/personality-agent/chat",
        "/api/agent/run",
        "/api/agent/chat",
        "/api/agent/images/{filename}",
        "/api/agent/runs",
        "/api/agent/runs/{run_id}",
        "/api/agent/run-v2",
        "/api/agent/run-v2-events",
        "/api/agent/tools",
        "/api/agent/tool-call",
    } <= paths


def test_create_app_attaches_runtime() -> None:
    app = create_app()

    assert hasattr(app.state, "runtime")
    assert app.state.runtime.config.summary_path


def test_legacy_api_entrypoint_keeps_app_compatibility() -> None:
    assert hasattr(legacy_app.state, "runtime")
    assert legacy_app.state.runtime.config.summary_path


def test_web_dir_points_to_repository_web_directory() -> None:
    assert api_deps.WEB_DIR.name == "web"
    assert (api_deps.WEB_DIR / "legacy" / "index.html").exists()
