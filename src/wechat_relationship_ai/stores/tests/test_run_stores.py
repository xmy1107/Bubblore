from __future__ import annotations

from typing import Any

import pytest

from wechat_relationship_ai.stores.run_stores import AgentRunStore, PkSessionStore


def test_agent_run_store_create_list_read_delete(tmp_path) -> None:
    store = AgentRunStore(tmp_path / "agent_runs")

    created = store.create(
        messages=[{"role": "user", "content": "冷淡趋势"}],
        local_result={"answer": ["已生成趋势"], "safety": {"cloud_api_used": False}},
        llm_brief=None,
        run_id="run_test",
    )

    assert created["run_id"] == "run_test"
    listed = store.list(limit=5)[0]
    assert listed["run_id"] == "run_test"
    assert listed["first_user_input"] == "冷淡趋势"
    assert store.read("run_test")["messages"][0]["content"] == "冷淡趋势"
    assert store.delete("run_test") is True
    with pytest.raises(FileNotFoundError):
        store.read("run_test")


def test_agent_run_store_persists_v2_transcript_metadata(tmp_path) -> None:
    store = AgentRunStore(tmp_path / "agent_runs")

    created = store.create(
        messages=[{"role": "user", "content": "冷淡趋势"}],
        local_result={"answer": ["已生成趋势"], "safety": {"cloud_api_used": False}},
        llm_brief={"answer": "v2 最终分析"},
        run_id="v2_run_test",
        source="v2",
        runtime_messages=[{"type": "tool_result", "content": {"tool": "draw_line_chart"}}],
        activity=[{"type": "tool_result", "tool": "draw_line_chart", "status": "completed"}],
        final_response={"schema_version": "agent_final_response.v1", "run_id": "v2_run_test"},
    )

    assert created["source"] == "v2"
    listed = store.list(limit=5)[0]
    assert listed["source"] == "v2"
    assert listed["artifact_count"] == 0
    assert listed["activity_count"] == 1
    assert listed["workspace_restorable"] is True
    read = store.read("v2_run_test")
    assert read["runtime_messages"][0]["type"] == "tool_result"
    assert read["activity"][0]["tool"] == "draw_line_chart"
    assert read["final_response"]["schema_version"] == "agent_final_response.v1"


def test_agent_run_store_accumulates_workspace_items_for_same_run_id(tmp_path) -> None:
    store = AgentRunStore(tmp_path / "agent_runs")

    store.create(
        messages=[{"role": "user", "content": "画折线图"}],
        local_result={"answer": ["第一次"], "safety": {"cloud_api_used": False}},
        llm_brief=None,
        run_id="same_session",
        source="v2",
        activity=[{"type": "tool_result", "tool": "draw_line_chart"}],
        final_response={
            "run_id": "same_session",
            "status": "completed",
            "artifacts": [{"artifact_id": "chart1", "artifact_type": "chart", "title": "折线图"}],
            "activity": [{"type": "tool_result", "tool": "draw_line_chart"}],
        },
    )
    store.create(
        messages=[{"role": "user", "content": "再画漫画"}],
        local_result={"answer": ["第二次"], "safety": {"cloud_api_used": False}},
        llm_brief=None,
        run_id="same_session",
        source="v2",
        activity=[{"type": "tool_result", "tool": "create_relationship_comic_book"}],
        final_response={
            "run_id": "same_session",
            "status": "completed",
            "artifacts": [{"artifact_id": "comic1", "artifact_type": "comic_book", "title": "漫画"}],
            "activity": [{"type": "tool_result", "tool": "create_relationship_comic_book"}],
        },
    )

    read = store.read("same_session")
    listed = store.list(limit=5)[0]

    assert [item["title"] for item in read["workspace_items"]] == ["折线图", "漫画"]
    assert listed["workspace_count"] == 2
    assert listed["artifact_count"] == 2
    assert listed["activity_count"] == 2


def test_agent_run_store_lists_workspace_recovery_metadata(tmp_path) -> None:
    store = AgentRunStore(tmp_path / "agent_runs")

    store.create(
        messages=[{"role": "user", "content": "做一本漫画书"}],
        local_result={
            "answer": ["已生成漫画书"],
            "artifacts": [{"artifact_id": "comic1", "artifact_type": "comic_book", "title": "漫画"}],
            "activity": [{"type": "tool_result", "tool": "create_relationship_comic_book"}],
        },
        llm_brief=None,
        run_id="comic_run",
        source="v2",
    )

    listed = store.list(limit=5)[0]

    assert listed["run_id"] == "comic_run"
    assert listed["artifact_count"] == 1
    assert listed["artifact_types"] == ["comic_book"]
    assert listed["activity_count"] == 1
    assert listed["workspace_restorable"] is True


def test_pk_session_store_create_append_list_read_delete(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WECHAT_AI_RELATIONSHIP_PROFILE_PATH", str(tmp_path / "missing_profile.json"))
    monkeypatch.setenv("WECHAT_AI_RELATIONSHIP_TYPE", "friends")
    store = PkSessionStore(tmp_path / "pk_sessions")
    heuristic: dict[str, Any] = {
        "evaluation": {
            "support_score": 0,
            "stance": "neutral",
            "summary": "本地判断",
            "common_ground": "都想解释清楚",
            "suggested_next_step": "先确认事实",
        },
        "evidence_summary": {"matched_sessions": 1},
    }

    created = store.create(
        local_input="冷淡后怎么说",
        storage_input="冷淡后怎么说",
        perspective="joint",
        pk_mode="mediator",
        evidence=[{"session_id": 1, "text": "证据"}],
        heuristic=heuristic,
        provider="auto",
        model=None,
    )
    updated = store.append_round(
        created,
        speaker="joint",
        local_message="冷淡后怎么说",
        storage_message="冷淡后怎么说",
        perspective="joint",
        evaluation=heuristic["evaluation"],
        pk_mode="mediator",
        source="heuristic_fallback",
        evidence=[{"session_id": 1, "text": "证据"}],
        heuristic=heuristic,
        evidence_summary=heuristic["evidence_summary"],
        rag_meta={"retrieval_mode": "test"},
    )

    session_id = updated["session_id"]
    assert len(updated["rounds"]) == 1
    listed = store.list(limit=5)[0]
    assert listed["session_id"] == session_id
    assert listed["first_input"] == "冷淡后怎么说"
    assert store.read(session_id)["rounds"][0]["source"] == "heuristic_fallback"
    assert store.delete(session_id) is True
    with pytest.raises(FileNotFoundError):
        store.read(session_id)
