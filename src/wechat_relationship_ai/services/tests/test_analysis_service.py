from __future__ import annotations

from wechat_relationship_ai.services.analysis_service import AnalysisService, lowfreq_events


def summary_fixture() -> dict:
    return {
        "sessions": [
            {
                "session_id": 1,
                "start_time": "2025-01-01T10:00:00",
                "end_time": "2025-01-01T11:00:00",
                "message_count": 2,
                "coldness_score": 20,
                "sweetness_score": 80,
            },
            {
                "session_id": 2,
                "start_time": "2025-01-02T10:00:00",
                "end_time": "2025-01-02T11:00:00",
                "message_count": 1,
                "coldness_score": 70,
                "sweetness_score": 30,
            },
        ],
        "merged_lowfreq_events": [
            {
                "event_id": "e2",
                "session_ids": [2],
                "finding_type": "cold",
                "resolution_state": "none",
                "severity": 80,
            },
            {
                "event_id": "e1",
                "session_ids": [1],
                "finding_type": "repair",
                "resolution_state": "resolved",
                "severity": 40,
            },
        ],
        "flag_counts": {"cold": 2},
    }


def test_list_findings_filters_enriches_sorts_and_paginates() -> None:
    service = AnalysisService()

    result = service.list_findings(
        summary_fixture(),
        min_severity=30,
        limit=1,
        offset=0,
    )

    assert result["total"] == 2
    assert result["findings"][0]["event_id"] == "e1"
    assert result["findings"][0]["start_time"] == "2025-01-01T10:00:00"
    assert result["findings"][0]["message_count"] == 2


def test_list_findings_filters_by_type_and_resolution() -> None:
    service = AnalysisService()

    result = service.list_findings(
        summary_fixture(),
        finding_type="cold",
        resolution_state="none",
        limit=10,
        offset=0,
    )

    assert result["total"] == 1
    assert result["findings"][0]["event_id"] == "e2"


def test_lowfreq_events_falls_back_to_raw_findings() -> None:
    events = lowfreq_events({"lowfreq_findings": [{"session_id": 7, "severity": 50}]})

    assert events[0]["event_id"] == "event_fallback_001_s0007"
    assert events[0]["session_ids"] == [7]


def test_metric_timeseries_builds_daily_average() -> None:
    result = AnalysisService().metric_timeseries(summary_fixture(), metric="coldness_score", bucket="day")

    assert result["metric"] == "coldness_score"
    assert result["bucket"] == "day"
    assert [point["value"] for point in result["points"]] == [20.0, 70.0]
    assert result["points"][0]["session_ids"] == [1]


def test_metric_timeseries_raw_points_are_chronological() -> None:
    result = AnalysisService().metric_timeseries(summary_fixture(), metric="sweetness_score", bucket="raw")

    assert [point["session_id"] for point in result["points"]] == [1, 2]
    assert [point["value"] for point in result["points"]] == [80, 30]


def test_flag_counts_returns_summary_counts() -> None:
    assert AnalysisService().flag_counts(summary_fixture()) == {"flag_counts": {"cold": 2}}
