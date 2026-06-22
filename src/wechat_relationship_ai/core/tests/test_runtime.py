from __future__ import annotations

from pathlib import Path

from wechat_relationship_ai.core.config import RuntimeConfig
from wechat_relationship_ai.core.runtime import AppRuntime


def test_runtime_snapshot_emits_event() -> None:
    config = RuntimeConfig(
        summary_path=Path("summary.json"),
        search_index_path=Path("search.json"),
        vector_index_path=Path("vector.jsonl"),
        sessions_path=Path("sessions.json"),
        raw_data_path=Path("data.json"),
        transcripts_path=Path("voice.jsonl"),
        redaction_map_path=Path("redaction.json"),
        agent_run_dir=Path("agent_runs"),
        pk_dir=Path("pk"),
        web_dir=Path("web"),
    )
    runtime = AppRuntime(config=config)
    events = []
    runtime.events.subscribe(events.append)

    snapshot = runtime.snapshot(route="/health")

    assert snapshot.request_id
    assert snapshot.metadata == {"route": "/health"}
    assert events[0].type == "runtime.snapshot"


def test_runtime_config_private_paths() -> None:
    config = RuntimeConfig(
        summary_path=Path("summary.json"),
        search_index_path=Path("search.json"),
        vector_index_path=Path("vector.jsonl"),
        sessions_path=Path("sessions.json"),
        raw_data_path=Path("data.json"),
        transcripts_path=Path("voice.jsonl"),
        redaction_map_path=Path("redaction.json"),
        agent_run_dir=Path("agent_runs"),
        pk_dir=Path("pk"),
        web_dir=Path("web"),
    )

    assert set(config.private_paths()) == {"raw_data", "transcripts", "redaction_map"}
