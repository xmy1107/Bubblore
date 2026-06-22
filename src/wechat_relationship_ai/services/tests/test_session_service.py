from __future__ import annotations

from pathlib import Path

import pytest

from wechat_relationship_ai.services.media_service import MediaService
from wechat_relationship_ai.services.session_service import SessionService


def make_service(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SessionService:
    image_dir = tmp_path / "images"
    image_dir.mkdir()
    (image_dir / "photo.jpg").write_bytes(b"image")
    monkeypatch.setenv("WECHAT_AI_IMAGE_DIR", str(image_dir))
    sessions = {
        1: {
            "session_id": 1,
            "start_time": "2025-01-01T10:00:00",
            "end_time": "2025-01-01T11:00:00",
            "messages": [
                {"message_id": "m1", "kind": "text", "sender": "USER_A", "text": "hello"},
                {"message_id": "m2", "kind": "image", "sender": "USER_B", "media_path": "photo.jpg", "media_name": "photo.jpg"},
            ],
        }
    }
    media_service = MediaService(project_root=tmp_path)
    return SessionService(session_loader=lambda: sessions, media_service=media_service)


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
                "flags": ["support"],
            },
            {
                "session_id": 2,
                "start_time": "2025-01-02T10:00:00",
                "end_time": "2025-01-02T11:00:00",
                "message_count": 1,
                "coldness_score": 70,
                "sweetness_score": 30,
                "flags": ["cold"],
            },
        ],
        "lowfreq_findings": [
            {"session_id": 1, "finding_type": "repair", "title": "一次修复"},
            {"session_id": 2, "finding_type": "cold", "title": "一次冷淡"},
        ],
        "merged_lowfreq_events": [
            {"event_id": "e1", "session_ids": [1], "title": "事件一"},
            {"event_id": "e2", "session_ids": [2], "title": "事件二"},
        ],
    }


def test_list_sessions_filters_sorts_and_paginates(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    service = make_service(tmp_path, monkeypatch)

    result = service.list_sessions(
        summary_fixture(),
        limit=1,
        offset=0,
        min_coldness=10,
        max_coldness=80,
        order_by="coldness_score",
        descending=True,
    )

    assert result["total"] == 2
    assert result["sessions"][0]["session_id"] == 2


def test_list_sessions_filters_by_flag(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    service = make_service(tmp_path, monkeypatch)

    result = service.list_sessions(summary_fixture(), limit=10, offset=0, flag="support")

    assert result["total"] == 1
    assert result["sessions"][0]["session_id"] == 1


def test_get_session_detail_includes_findings_events_and_display_messages(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    service = make_service(tmp_path, monkeypatch)

    detail = service.get_session_detail(summary_fixture(), 1)

    assert detail is not None
    assert detail["session"]["session_id"] == 1
    assert [finding["title"] for finding in detail["lowfreq_findings"]] == ["一次修复"]
    assert [event["event_id"] for event in detail["lowfreq_events"]] == ["e1"]
    assert [message["sender_side"] for message in detail["messages"]] == ["a", "b"]
    assert detail["messages"][1]["media_url"] == "/api/media/messages/m2.jpg"
    assert "media_path" not in detail["messages"][1]
    assert detail["message_session"]["match_strategy"] == "session_id"


def test_get_session_detail_returns_none_for_missing_session(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    service = make_service(tmp_path, monkeypatch)

    assert service.get_session_detail(summary_fixture(), 999) is None


def test_sender_side_maps_stable_and_display_aliases() -> None:
    assert SessionService._sender_side("USER_A") == "a"
    assert SessionService._sender_side("自己") == "a"
    assert SessionService._sender_side("USER_B") == "b"
    assert SessionService._sender_side("对方") == "b"
    assert SessionService._sender_side("系统消息") == "system"


def test_get_session_detail_uses_time_matched_messages_when_archive_id_shifted(tmp_path: Path) -> None:
    media_service = MediaService(project_root=tmp_path)
    sessions = {
        2: {
            "session_id": 2,
            "start_time": "2025-01-01T10:00:00",
            "end_time": "2025-01-01T11:00:00",
            "messages": [{"message_id": "wrong", "kind": "text", "text": "wrong"}],
        },
        20: {
            "session_id": 20,
            "start_time": "2025-01-02T10:00:00",
            "end_time": "2025-01-02T11:00:00",
            "messages": [{"message_id": "right", "kind": "text", "text": "right"}],
        },
    }
    service = SessionService(session_loader=lambda: sessions, media_service=media_service)

    detail = service.get_session_detail(summary_fixture(), 2)

    assert detail is not None
    assert detail["session"]["session_id"] == 2
    assert [message["message_id"] for message in detail["messages"]] == ["right"]
    assert detail["message_session"]["match_strategy"] == "time_match"
    assert detail["message_session"]["source_session_id"] == 20
    assert "warning" in detail["message_session"]


def test_get_session_detail_hides_mismatched_messages_without_time_fallback(tmp_path: Path) -> None:
    media_service = MediaService(project_root=tmp_path)
    sessions = {
        2: {
            "session_id": 2,
            "start_time": "2025-01-01T10:00:00",
            "end_time": "2025-01-01T11:00:00",
            "messages": [{"message_id": "wrong", "kind": "text", "text": "wrong"}],
        },
    }
    service = SessionService(session_loader=lambda: sessions, media_service=media_service)

    detail = service.get_session_detail(summary_fixture(), 2)

    assert detail is not None
    assert detail["messages"] == []
    assert detail["message_session"]["match_strategy"] == "mismatch"
    assert "warning" in detail["message_session"]
