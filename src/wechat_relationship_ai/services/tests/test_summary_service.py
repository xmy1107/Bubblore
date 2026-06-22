from __future__ import annotations

import json
from pathlib import Path

from wechat_relationship_ai.services.summary_service import SummaryService, path_info


def make_service(tmp_path: Path) -> SummaryService:
    paths = {
        "summary": tmp_path / "summary.json",
        "search": tmp_path / "search.json",
        "vector": tmp_path / "vector.jsonl",
        "sessions": tmp_path / "sessions.json",
        "transcripts": tmp_path / "voice.jsonl",
        "redaction": tmp_path / "redaction.json",
        "agent_runs": tmp_path / "agent_runs",
        "pk_runs": tmp_path / "pk_runs",
    }
    for key, path in paths.items():
        if key.endswith("_runs"):
            path.mkdir()
            continue
        path.write_text("{}\n", encoding="utf-8")
    (paths["agent_runs"] / "run1.json").write_text("{}\n", encoding="utf-8")
    (paths["pk_runs"] / "pk1.json").write_text("{}\n", encoding="utf-8")
    profile = {"relationship_type": "friends", "participant_a_label": "朋友A"}
    return SummaryService(
        summary_path=lambda: paths["summary"],
        search_index_path=lambda: paths["search"],
        vector_index_path=lambda: paths["vector"],
        sessions_path=lambda: paths["sessions"],
        transcripts_path=lambda: paths["transcripts"],
        redaction_map_path=lambda: paths["redaction"],
        agent_run_dir=lambda: paths["agent_runs"],
        pk_dir=lambda: paths["pk_runs"],
        relationship_profile=lambda summary=None: profile,
    )


def test_path_info_reports_existing_file(tmp_path) -> None:
    path = tmp_path / "file.json"
    path.write_text(json.dumps({"ok": True}), encoding="utf-8")

    info = path_info(path)

    assert info["path"] == str(path)
    assert info["exists"] is True
    assert info["size_bytes"] > 0
    assert isinstance(info["modified_at"], str)


def test_health_reports_artifact_existence(tmp_path) -> None:
    result = make_service(tmp_path).health()

    assert result["status"] == "ok"
    assert result["summary_exists"] is True
    assert result["search_index_exists"] is True
    assert result["agent_run_dir_exists"] is True
    assert result["relationship_profile"]["relationship_type"] == "friends"


def test_system_status_summarizes_files_models_and_runs(tmp_path, monkeypatch) -> None:
    config_dir = tmp_path / "agent_config"
    config_dir.mkdir()
    (config_dir / "models.json").write_text(
        json.dumps(
            {
                "text_provider": "autocode",
                "text_model": "text-model",
                "image_provider": "apimart",
                "image_model": "image-model",
                "embedding_model": "hashing",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("WECHAT_AI_AGENT_CONFIG_DIR", str(config_dir))
    summary = {"session_count": 3, "fast_batches": 2, "lowfreq_findings_count": 4}

    result = make_service(tmp_path).system_status(summary)

    assert result["summary"]["session_count"] == 3
    assert result["summary"]["merged_events"] == 4
    assert result["models"]["text_provider"] == "autocode"
    assert result["models"]["text_model"] == "text-model"
    assert result["models"]["image_provider"] == "apimart"
    assert result["models"]["image_model"] == "image-model"
    assert result["models"]["embedding_model"] == "hashing"
    assert result["runs"]["agent_runs"] == 1
    assert result["runs"]["pk_sessions"] == 1


def test_summary_overview_keeps_existing_response_shape(tmp_path) -> None:
    summary = {
        "session_count": 3,
        "fast_batches": 2,
        "lowfreq_findings_count": 4,
        "average_scores": {"coldness_score": 10},
        "flag_counts": {"cold": 1},
        "finding_counts": {"repair": 1},
        "resolution_counts": {"resolved": 1},
    }

    result = make_service(tmp_path).summary_overview(summary)

    assert result["relationship_profile"]["participant_a_label"] == "朋友A"
    assert result["merged_lowfreq_events_count"] == 4
    assert result["average_scores"] == {"coldness_score": 10}
    assert result["finding_counts"] == {"repair": 1}
