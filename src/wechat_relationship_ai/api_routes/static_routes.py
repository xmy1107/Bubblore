from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles


@dataclass(frozen=True)
class StaticRouteDeps:
    web_dir: Path


def register_static_routes(app: FastAPI, deps: StaticRouteDeps) -> None:
    if deps.web_dir.exists():
        app.mount("/static", StaticFiles(directory=deps.web_dir), name="static")

    def legacy_entry() -> FileResponse:
        index_path = deps.web_dir / "legacy" / "index.html"
        if not index_path.exists():
            raise HTTPException(status_code=404, detail="web/legacy/index.html not found")
        return FileResponse(index_path)

    def refactor_entry() -> FileResponse:
        dist_index = deps.web_dir / "dist" / "index.html"
        if dist_index.exists():
            return FileResponse(dist_index)
        legacy_dist_index = deps.web_dir / "dist" / "refactor.html"
        if legacy_dist_index.exists():
            return FileResponse(legacy_dist_index)
        raise HTTPException(status_code=404, detail="web/dist/index.html not found; run npm run frontend:build")

    @app.get("/")
    def index() -> FileResponse:
        # The dark legacy dashboard is the daily user-facing UI. Keep the
        # Vite refactor opt-in at /refactor unless the user explicitly asks.
        return legacy_entry()

    @app.get("/legacy")
    def legacy_index() -> FileResponse:
        return legacy_entry()

    @app.get("/refactor")
    def refactor_index() -> FileResponse:
        return refactor_entry()
