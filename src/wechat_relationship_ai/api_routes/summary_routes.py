from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from fastapi import Depends, FastAPI


@dataclass(frozen=True)
class SummaryRouteDeps:
    load_summary: Callable[[], dict[str, Any]]
    as_display: Callable[[Any], Any]
    summary_service: Callable[[], Any]


def register_summary_routes(app: FastAPI, deps: SummaryRouteDeps) -> None:
    @app.get("/health")
    def health() -> dict[str, Any]:
        return deps.summary_service().health()

    @app.get("/api/system/status")
    def system_status(summary: dict[str, Any] = Depends(deps.load_summary)) -> dict[str, Any]:
        return deps.as_display(deps.summary_service().system_status(summary))

    @app.get("/api/summary")
    def summary_overview(summary: dict[str, Any] = Depends(deps.load_summary)) -> dict[str, Any]:
        return deps.as_display(deps.summary_service().summary_overview(summary))
