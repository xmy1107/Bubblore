from __future__ import annotations

from fastapi import FastAPI

from wechat_relationship_ai.api_routes.bootstrap import register_api_routes
from wechat_relationship_ai.core.runtime import AppRuntime


def create_app() -> FastAPI:
    runtime = AppRuntime.from_env()
    app = FastAPI(
        title="WeChat Relationship AI",
        version="0.1.0",
        description="Local LAN API for redacted relationship analysis artifacts.",
    )
    app.state.runtime = runtime
    runtime.events.publish("runtime.start", {"app": "wechat_relationship_ai"})

    register_api_routes(app)
    return app
