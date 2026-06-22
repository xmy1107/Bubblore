from __future__ import annotations

import json
from pathlib import Path

from wechat_relationship_ai.services.object_workspace_service import ACTIVE_OBJECT_ENV
from wechat_relationship_ai.webapi import api_deps


def write_object(root: Path, object_id: str) -> None:
    object_dir = root / object_id
    object_dir.mkdir(parents=True)
    (object_dir / "object.json").write_text(
        json.dumps(
            {
                "object_id": object_id,
                "display_name": object_id,
                "self_name": "A",
                "opponent_name": object_id,
                "relationship_type": "friends",
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )


def test_api_deps_resolve_current_object_paths(tmp_path: Path, monkeypatch) -> None:
    object_root = tmp_path / "objects"
    write_object(object_root, "B")
    monkeypatch.setenv("WECHAT_AI_OBJECT_ROOT", str(object_root))
    monkeypatch.setenv(ACTIVE_OBJECT_ENV, "B")
    for key in (
        "WECHAT_AI_SUMMARY_PATH",
        "WECHAT_AI_SEARCH_INDEX_PATH",
        "WECHAT_AI_VECTOR_INDEX_PATH",
        "WECHAT_AI_SESSIONS_PATH",
        "WECHAT_AI_RAW_DATA_PATH",
        "WECHAT_AI_TRANSCRIPTS_PATH",
        "WECHAT_AI_REDACTION_MAP_PATH",
        "WECHAT_AI_PK_RAW_OUTPUT_DIR",
        "WECHAT_AI_AGENT_RAW_OUTPUT_DIR",
        "WECHAT_AI_PERSONALITY_AGENT_RAW_OUTPUT_DIR",
        "WECHAT_AI_AGENT_RUN_DIR",
        "WECHAT_AI_AGENT_ARTIFACT_DIR",
        "WECHAT_AI_PK_DIR",
        "WECHAT_AI_GENERATED_IMAGE_DIR",
        "WECHAT_AI_RELATIONSHIP_PROFILE_PATH",
    ):
        monkeypatch.delenv(key, raising=False)
    api_deps.clear_artifact_caches()

    base = object_root / "B"

    assert api_deps.get_summary_path() == base / "derived" / "analysis" / "analysis_summary.json"
    assert api_deps.get_search_index_path() == base / "derived" / "rag" / "search_index.json"
    assert api_deps.get_vector_index_path() == base / "derived" / "rag" / "vector_index.jsonl"
    assert api_deps.get_sessions_path() == base / "derived" / "sessions_redacted.json"
    assert api_deps.get_raw_data_path() == base / "source" / "data.json"
    assert api_deps.get_transcripts_path() == base / "source" / "voice_transcriptions.jsonl"
    assert api_deps.get_redaction_map_path() == base / "private" / "redaction_map.json"
    assert api_deps.get_pk_raw_output_dir() == base / "derived" / "llm_raw_pk"
    assert api_deps.get_agent_raw_output_dir() == base / "derived" / "llm_raw_agent"
    assert api_deps.get_personality_agent_raw_output_dir() == base / "derived" / "llm_raw_personality_agent"
    assert api_deps.get_agent_run_dir() == base / "derived" / "agent_runs"
    assert api_deps.get_agent_artifact_dir() == base / "derived" / "agent_artifacts"
    assert api_deps.get_pk_session_dir() == base / "derived" / "pk_sessions"
    assert api_deps.get_generated_image_dir() == base / "derived" / "generated_images"


def test_api_deps_explicit_path_env_overrides_object_paths(tmp_path: Path, monkeypatch) -> None:
    object_root = tmp_path / "objects"
    write_object(object_root, "B")
    override_summary = tmp_path / "summary.json"
    monkeypatch.setenv("WECHAT_AI_OBJECT_ROOT", str(object_root))
    monkeypatch.setenv(ACTIVE_OBJECT_ENV, "B")
    monkeypatch.setenv("WECHAT_AI_SUMMARY_PATH", str(override_summary))

    assert api_deps.get_summary_path() == override_summary
