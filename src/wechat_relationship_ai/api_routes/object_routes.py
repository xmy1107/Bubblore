from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from fastapi import BackgroundTasks, Body, FastAPI, HTTPException


@dataclass(frozen=True)
class ObjectRouteDeps:
    object_service: Callable[[], Any]
    clear_artifact_caches: Callable[[], None] | None = None


def register_object_routes(app: FastAPI, deps: ObjectRouteDeps) -> None:
    def service() -> Any:
        return deps.object_service()

    def clear_caches() -> None:
        if deps.clear_artifact_caches:
            deps.clear_artifact_caches()

    @app.get("/api/objects")
    def list_objects() -> dict[str, Any]:
        return service().list_objects()

    @app.get("/api/objects/active")
    def active_object() -> dict[str, Any]:
        active = service().active_object()
        if active:
            return active
        listing = service().list_objects()
        return {
            "active_object_id": None,
            "active_source": listing.get("active_source"),
            "object_root": listing.get("object_root"),
        }

    @app.post("/api/objects")
    def create_object(payload: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
        try:
            result = service().create_object(payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        clear_caches()
        return result

    @app.post("/api/objects/{object_id}/activate")
    def activate_object(object_id: str) -> dict[str, Any]:
        try:
            result = service().activate_object(object_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        clear_caches()
        return result

    @app.get("/api/objects/{object_id}/pipeline/status")
    def pipeline_status(object_id: str) -> dict[str, Any]:
        try:
            return service().pipeline_status(object_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/api/objects/{object_id}/pipeline/{step_id}/run")
    def run_pipeline_step(object_id: str, step_id: str, background_tasks: BackgroundTasks) -> dict[str, Any]:
        try:
            status = service().pipeline_status(object_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        if step_id not in status.get("steps", {}):
            raise HTTPException(status_code=404, detail=f"未知步骤: {step_id}")

        def run() -> None:
            try:
                service().run_step(object_id, step_id)
            finally:
                clear_caches()

        background_tasks.add_task(run)
        status["steps"][step_id]["status"] = "queued"
        return {"object_id": object_id, "queued_step": step_id, "status": status}

    @app.post("/api/objects/{object_id}/pipeline/run-all")
    def run_pipeline_all(object_id: str, background_tasks: BackgroundTasks) -> dict[str, Any]:
        try:
            status = service().pipeline_status(object_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

        def run() -> None:
            try:
                service().run_all(object_id)
            finally:
                clear_caches()

        background_tasks.add_task(run)
        return {"object_id": object_id, "queued": "all", "status": status}
