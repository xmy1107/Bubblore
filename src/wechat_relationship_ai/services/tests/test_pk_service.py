from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from wechat_relationship_ai.domain.relationship_profile import profile_for_type
from wechat_relationship_ai.services.pk_service import PkService
from wechat_relationship_ai.rag.vector_rag import hashing_embedding


def summary_fixture() -> dict[str, Any]:
    return {
        "relationship_profile": profile_for_type("friends").model_dump(),
        "average_scores": {
            "coldness_score": 42,
            "sweetness_score": 55,
            "care_score": 60,
        },
    }


def vector_loader_fixture() -> tuple[dict[str, Any], list[dict[str, Any]], str, Any]:
    text = "冷淡之后通过解释和修复重新沟通"
    return (
        {"embedding_model": "hashing"},
        [
            {
                "chunk_id": "finding:1",
                "chunk_type": "finding",
                "session_id": 1,
                "start_time": "2025-01-01T10:00:00",
                "end_time": "2025-01-01T11:00:00",
                "message_ids": ["m1"],
                "text": text,
                "metadata": {"finding_type": "repair", "severity": 60},
                "embedding": hashing_embedding(text),
            }
        ],
        "hashing",
        None,
    )


def failing_evaluator(**_kwargs: Any) -> dict[str, Any]:
    raise RuntimeError("llm disabled")


def make_service(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> PkService:
    monkeypatch.setenv("WECHAT_AI_RELATIONSHIP_PROFILE_PATH", str(tmp_path / "missing_profile.json"))
    monkeypatch.setenv("WECHAT_AI_RELATIONSHIP_TYPE", "friends")
    return PkService(
        vector_index_loader=vector_loader_fixture,
        storage_query=lambda text: text,
        raw_output_dir=lambda: tmp_path / "raw_pk",
        pk_dir=tmp_path / "pk_sessions",
        evaluator=failing_evaluator,
    )


def test_preview_builds_local_round() -> None:
    service = PkService(
        vector_index_loader=vector_loader_fixture,
        storage_query=lambda text: text,
        raw_output_dir=lambda: Path("/tmp/unused"),
        evaluator=failing_evaluator,
    )

    result = service.preview({"message": "冷淡后怎么说", "limit": 1}, summary_fixture())

    assert result["session_id"] is None
    assert result["source"] == "local_preview"
    assert result["input_count"] == 1
    assert result["round"]["source"] == "local_preview"
    assert len(result["evidence"]) == 1
    assert result["evidence_summary"]["matched_sessions"] == 1


def test_start_creates_session_and_detail_list_delete(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    service = make_service(tmp_path, monkeypatch)

    result = service.start({"event": "冷淡后怎么说", "limit": 1}, summary_fixture())

    assert result["source"] == "heuristic_fallback"
    assert result["round_count"] == 1
    assert result["input_count"] == 1
    assert result["evaluation"]["fallback_error"] == "llm disabled"

    session_id = result["session_id"]
    detail = service.session_detail(session_id)
    assert detail is not None
    assert detail["session_id"] == session_id
    assert detail["round_count"] == 1
    assert service.list_sessions(limit=5)["sessions"][0]["session_id"] == session_id
    assert service.delete_session(session_id) is True
    assert service.session_detail(session_id) is None


def test_add_round_updates_existing_pk_thread(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    service = make_service(tmp_path, monkeypatch)
    started = service.start({"event": "冷淡后怎么说", "limit": 1}, summary_fixture())

    result = service.add_round(
        {
            "session_id": started["session_id"],
            "message": "我想补充一下我的视角",
            "speaker": "participant_a",
            "limit": 1,
        },
        summary_fixture(),
    )

    assert result["session_id"] == started["session_id"]
    assert result["round_count"] == 1
    assert result["input_count"] == 2
    assert result["round"]["speaker"] == "participant_a"
    assert result["source"] == "heuristic_fallback"


def test_validation_and_missing_session(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    service = make_service(tmp_path, monkeypatch)

    with pytest.raises(ValueError, match="message is required"):
        service.preview({}, summary_fixture())
    with pytest.raises(ValueError, match="event is required"):
        service.start({}, summary_fixture())
    with pytest.raises(ValueError, match="session_id is required"):
        service.add_round({"message": "补充"}, summary_fixture())
    with pytest.raises(FileNotFoundError, match="PK session not found"):
        service.add_round({"session_id": "missing", "message": "补充"}, summary_fixture())
