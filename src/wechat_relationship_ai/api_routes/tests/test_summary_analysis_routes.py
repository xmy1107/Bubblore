from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from wechat_relationship_ai.api_routes.analysis_routes import AnalysisRouteDeps, register_analysis_routes
from wechat_relationship_ai.api_routes.summary_routes import SummaryRouteDeps, register_summary_routes


def summary_fixture() -> dict[str, Any]:
    return {
        "session_count": 2,
        "sessions": [{"session_id": 1}],
        "flag_counts": {"cold": 1},
    }


class StubSummaryService:
    def health(self) -> dict[str, Any]:
        return {"status": "ok"}

    def system_status(self, summary: dict[str, Any]) -> dict[str, Any]:
        return {"summary": {"session_count": summary["session_count"]}}

    def summary_overview(self, summary: dict[str, Any]) -> dict[str, Any]:
        return {"session_count": summary["session_count"]}


class StubAnalysisService:
    def list_findings(
        self,
        summary: dict[str, Any],
        *,
        finding_type: str | None,
        resolution_state: str | None,
        min_severity: float | None,
        limit: int,
        offset: int,
    ) -> dict[str, Any]:
        return {
            "summary_sessions": len(summary["sessions"]),
            "finding_type": finding_type,
            "resolution_state": resolution_state,
            "min_severity": min_severity,
            "limit": limit,
            "offset": offset,
        }

    def metric_timeseries(self, summary: dict[str, Any], *, metric: str, bucket: str) -> dict[str, Any]:
        return {"metric": metric, "bucket": bucket, "summary_sessions": len(summary["sessions"])}

    def flag_counts(self, summary: dict[str, Any]) -> dict[str, Any]:
        return {"flag_counts": summary["flag_counts"]}


class StubTraitEventGraphService:
    def build_graph(self, summary: dict[str, Any], *, min_severity: float) -> dict[str, Any]:
        return {"min_severity": min_severity, "summary_sessions": len(summary["sessions"])}


def as_display(payload: Any) -> Any:
    return {"display": payload}


def test_summary_routes_register_and_call_services() -> None:
    app = FastAPI()
    register_summary_routes(
        app,
        SummaryRouteDeps(
            load_summary=summary_fixture,
            as_display=as_display,
            summary_service=StubSummaryService,
        ),
    )
    client = TestClient(app)

    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/api/system/status").json() == {"display": {"summary": {"session_count": 2}}}
    assert client.get("/api/summary").json() == {"display": {"session_count": 2}}


def test_analysis_routes_register_and_map_query_params() -> None:
    app = FastAPI()
    register_analysis_routes(
        app,
        AnalysisRouteDeps(
            load_summary=summary_fixture,
            as_display=as_display,
            analysis_service=StubAnalysisService,
            trait_event_graph_service=StubTraitEventGraphService,
        ),
    )
    client = TestClient(app)

    findings = client.get(
        "/api/findings",
        params={
            "finding_type": "cold",
            "resolution_state": "none",
            "min_severity": 50,
            "limit": 2,
            "offset": 1,
        },
    ).json()
    assert findings == {
        "display": {
            "summary_sessions": 1,
            "finding_type": "cold",
            "resolution_state": "none",
            "min_severity": 50.0,
            "limit": 2,
            "offset": 1,
        }
    }
    assert client.get("/api/trait-event-graph", params={"min_severity": 60}).json() == {
        "display": {"min_severity": 60.0, "summary_sessions": 1}
    }
    assert client.get("/api/metrics/timeseries", params={"metric": "coldness_score", "bucket": "raw"}).json() == {
        "metric": "coldness_score",
        "bucket": "raw",
        "summary_sessions": 1,
    }
    assert client.get("/api/flags").json() == {"flag_counts": {"cold": 1}}
