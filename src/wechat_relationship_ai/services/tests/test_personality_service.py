from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from wechat_relationship_ai.domain.relationship_profile import profile_for_type
from wechat_relationship_ai.services.personality_service import PersonalityService
from wechat_relationship_ai.rag.vector_rag import hashing_embedding


def summary_fixture() -> dict[str, Any]:
    return {
        "relationship_profile": profile_for_type("friends").model_dump(),
        "session_count": 2,
        "average_scores": {"coldness_score": 42, "sweetness_score": 58, "care_score": 55},
        "finding_counts": {"cold": 1, "repair": 1},
    }


def vector_loader_fixture() -> tuple[dict[str, Any], list[dict[str, Any]], str, Any]:
    text = "冷淡之后通过解释和支持重新修复"
    return (
        {"embedding_model": "hashing"},
        [
            {
                "chunk_id": "finding:1",
                "chunk_type": "finding",
                "session_id": 2,
                "start_time": "2025-01-02T10:00:00",
                "end_time": "2025-01-02T11:00:00",
                "message_ids": ["m3"],
                "text": text,
                "metadata": {"finding_type": "cold", "severity": 70},
                "embedding": hashing_embedding(text),
            }
        ],
        "hashing",
        None,
    )


def make_service(tmp_path: Path) -> PersonalityService:
    return PersonalityService(
        vector_index_loader=vector_loader_fixture,
        storage_query=lambda text: text,
        raw_output_dir=lambda: tmp_path / "raw_personality",
    )


def test_chat_uses_local_fallback_and_appends_direct_message(tmp_path: Path) -> None:
    result = make_service(tmp_path).chat(
        {
            "message": "冷淡后我该怎么说",
            "use_llm": False,
            "mode": "psychologist",
            "limit": 1,
        },
        summary_fixture(),
    )

    assert result["mode"] == "psychologist"
    assert result["mode_label"] == "心理分析师"
    assert result["source"] == "local_fallback"
    assert result["safety"] == {"raw_data_access": False, "cloud_api_used": False}
    assert result["evidence_summary"]["matched_sessions"] == 1
    assert len(result["evidence"]) == 1
    assert result["messages"][0]["content"] == "冷淡后我该怎么说"
    assert result["messages"][-1]["role"] == "assistant"
    assert result["suggested_reply"]


def test_chat_uses_latest_user_message_when_task_absent(tmp_path: Path) -> None:
    result = make_service(tmp_path).chat(
        {
            "messages": [
                {"role": "user", "content": "先忽略"},
                {"role": "assistant", "content": "好的"},
                {"role": "user", "content": "我想更硬一点表达边界"},
            ],
            "use_llm": False,
            "mode": "fire",
        },
        summary_fixture(),
    )

    assert result["mode"] == "incendiary"
    assert result["mode_label"] == "拱火陪聊"
    assert result["messages"][0]["content"] == "先忽略"
    assert result["messages"][-1]["role"] == "assistant"
    assert "不舒服" in result["suggested_reply"]


def test_validation_errors(tmp_path: Path) -> None:
    service = make_service(tmp_path)

    with pytest.raises(ValueError, match="messages must be a list"):
        service.chat({"messages": "bad"}, summary_fixture())
    with pytest.raises(ValueError, match="message or user message is required"):
        service.chat({"messages": []}, summary_fixture())
