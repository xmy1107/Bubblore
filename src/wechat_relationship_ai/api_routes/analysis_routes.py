from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from fastapi import Depends, FastAPI, Query


@dataclass(frozen=True)
class AnalysisRouteDeps:
    load_summary: Callable[[], dict[str, Any]]
    as_display: Callable[[Any], Any]
    analysis_service: Callable[[], Any]
    trait_event_graph_service: Callable[[], Any]


def register_analysis_routes(app: FastAPI, deps: AnalysisRouteDeps) -> None:
    @app.get("/api/findings")
    def list_findings(
        summary: dict[str, Any] = Depends(deps.load_summary),
        finding_type: str | None = Query(default=None),
        resolution_state: str | None = Query(default=None),
        min_severity: float | None = Query(default=None, ge=0, le=100),
        limit: int = Query(default=50, ge=1, le=500),
        offset: int = Query(default=0, ge=0),
    ) -> dict[str, Any]:
        return deps.as_display(
            deps.analysis_service().list_findings(
                summary,
                finding_type=finding_type,
                resolution_state=resolution_state,
                min_severity=min_severity,
                limit=limit,
                offset=offset,
            )
        )

    @app.get("/api/trait-event-graph")
    def trait_event_graph(
        summary: dict[str, Any] = Depends(deps.load_summary),
        min_severity: float = Query(default=0, ge=0, le=100),
    ) -> dict[str, Any]:
        return deps.as_display(deps.trait_event_graph_service().build_graph(summary, min_severity=min_severity))

    @app.get("/api/metrics/timeseries")
    def metric_timeseries(
        summary: dict[str, Any] = Depends(deps.load_summary),
        metric: Literal[
            "user_a_emotion_score",
            "user_b_emotion_score",
            "sweetness_score",
            "care_score",
            "coldness_score",
        ] = "sweetness_score",
        bucket: Literal["raw", "day"] = "day",
    ) -> dict[str, Any]:
        return deps.analysis_service().metric_timeseries(summary, metric=metric, bucket=bucket)

    @app.get("/api/flags")
    def list_flags(summary: dict[str, Any] = Depends(deps.load_summary)) -> dict[str, Any]:
        return deps.analysis_service().flag_counts(summary)
