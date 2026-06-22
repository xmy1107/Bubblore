from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import Any


def parse_time(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def session_midpoint_timestamp(session: dict[str, Any]) -> float | None:
    start = parse_time(session.get("start_time"))
    end = parse_time(session.get("end_time"))
    if start and end:
        return (start.timestamp() + end.timestamp()) / 2
    if start:
        return start.timestamp()
    if end:
        return end.timestamp()
    return None


def build_session_lookup(summary: dict[str, Any]) -> dict[int, dict[str, Any]]:
    lookup: dict[int, dict[str, Any]] = {}
    for session in summary.get("sessions", []):
        try:
            lookup[int(session.get("session_id"))] = session
        except (TypeError, ValueError):
            continue
    return lookup


def enrich_event_with_time(event: dict[str, Any], session_lookup: dict[int, dict[str, Any]]) -> dict[str, Any]:
    enriched = dict(event)
    session_ids = [int(session_id) for session_id in enriched.get("session_ids", []) if str(session_id).isdigit()]
    sessions = [session_lookup[session_id] for session_id in session_ids if session_id in session_lookup]
    if sessions:
        enriched.setdefault("start_time", sessions[0].get("start_time"))
        enriched.setdefault("end_time", sessions[-1].get("end_time"))
        enriched.setdefault("message_count", sum(int(session.get("message_count") or 0) for session in sessions))
    if session_ids:
        enriched["session_id"] = session_ids[0]
        enriched["start_session_id"] = min(session_ids)
        enriched["end_session_id"] = max(session_ids)
    return enriched


def lowfreq_events(summary: dict[str, Any]) -> list[dict[str, Any]]:
    events = summary.get("merged_lowfreq_events")
    if isinstance(events, list) and events:
        return [dict(event) for event in events if isinstance(event, dict)]
    fallback = []
    for index, finding in enumerate(summary.get("lowfreq_findings", []), start=1):
        session_id = int(finding.get("session_id"))
        fallback.append(
            {
                **finding,
                "event_id": f"event_fallback_{index:03d}_s{session_id:04d}",
                "session_id": session_id,
                "session_ids": [session_id],
                "source_finding_ids": [f"f{index:03d}_s{session_id:04d}"],
                "start_session_id": session_id,
                "end_session_id": session_id,
                "merge_reason": "fallback from raw lowfreq finding",
            }
        )
    return fallback


def severity_value(event: dict[str, Any]) -> float:
    try:
        return float(event.get("severity") or 0)
    except (TypeError, ValueError):
        return 0.0


def filtered_lowfreq_events(
    summary: dict[str, Any],
    *,
    min_severity: float | None = None,
    finding_type: str | None = None,
    resolution_state: str | None = None,
) -> list[dict[str, Any]]:
    events = lowfreq_events(summary)
    if finding_type:
        events = [event for event in events if event.get("finding_type") == finding_type]
    if resolution_state:
        events = [event for event in events if event.get("resolution_state") == resolution_state]
    if min_severity is not None:
        events = [event for event in events if severity_value(event) >= min_severity]
    return events


def build_timeseries_points(sessions: list[dict[str, Any]], metric: str, bucket: str) -> list[dict[str, Any]]:
    raw_points = []
    for session in sessions:
        if metric not in session:
            continue
        start = parse_time(session.get("start_time"))
        timestamp = session_midpoint_timestamp(session)
        if timestamp is None:
            continue
        raw_points.append(
            {
                "session_id": session.get("session_id"),
                "start_time": session.get("start_time"),
                "end_time": session.get("end_time"),
                "date": start.date().isoformat() if start else None,
                "x": timestamp,
                "value": session.get(metric),
            }
        )

    raw_points.sort(key=lambda item: item["x"])
    if bucket == "raw":
        return raw_points

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for point in raw_points:
        if point["date"]:
            grouped[point["date"]].append(point)

    daily_points: list[dict[str, Any]] = []
    for date, points in grouped.items():
        values = [float(point["value"]) for point in points if point.get("value") is not None]
        if not values:
            continue
        first_timestamp = min(float(point["x"]) for point in points)
        daily_points.append(
            {
                "date": date,
                "x": first_timestamp,
                "value": round(sum(values) / len(values), 1),
                "session_count": len(points),
                "session_ids": [point["session_id"] for point in points],
            }
        )
    daily_points.sort(key=lambda item: item["x"])
    return daily_points


class AnalysisService:
    def list_findings(
        self,
        summary: dict[str, Any],
        *,
        finding_type: str | None = None,
        resolution_state: str | None = None,
        min_severity: float | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        session_lookup = build_session_lookup(summary)
        findings = filtered_lowfreq_events(
            summary,
            min_severity=min_severity,
            finding_type=finding_type,
            resolution_state=resolution_state,
        )
        findings = [enrich_event_with_time(finding, session_lookup) for finding in findings]
        findings.sort(
            key=lambda item: (
                session_midpoint_timestamp(item) is None,
                session_midpoint_timestamp(item) or 0,
                item.get("session_id", 0),
            )
        )
        return {
            "total": len(findings),
            "limit": limit,
            "offset": offset,
            "findings": findings[offset : offset + limit],
        }

    def metric_timeseries(self, summary: dict[str, Any], *, metric: str, bucket: str) -> dict[str, Any]:
        points = build_timeseries_points(list(summary.get("sessions", [])), metric, bucket)
        return {"metric": metric, "bucket": bucket, "points": points}

    def flag_counts(self, summary: dict[str, Any]) -> dict[str, Any]:
        return {"flag_counts": summary.get("flag_counts", {})}
