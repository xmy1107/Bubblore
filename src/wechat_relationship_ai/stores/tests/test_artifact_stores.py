from __future__ import annotations

import json

import pytest
from fastapi import HTTPException

from wechat_relationship_ai.stores import artifact_stores
from wechat_relationship_ai.stores.artifact_stores import AgentArtifactStore
from wechat_relationship_ai.stores.index_stores import SearchIndexStore
from wechat_relationship_ai.stores.media_stores import RawMediaStore, VoiceTranscriptStore
from wechat_relationship_ai.stores.session_store import SessionMessageStore
from wechat_relationship_ai.stores.summary_store import SummaryStore


def write_json(path, payload) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False) + "\n", encoding="utf-8")


def test_summary_store_loads_and_refreshes_on_mtime_change(tmp_path) -> None:
    path = tmp_path / "summary.json"
    write_json(path, {"session_count": 1})
    store = SummaryStore(path)

    assert store.load()["session_count"] == 1

    write_json(path, {"session_count": 2})
    assert store.load()["session_count"] == 2


def test_summary_store_missing_file_raises_503(tmp_path) -> None:
    store = SummaryStore(tmp_path / "missing.json")

    with pytest.raises(HTTPException) as error:
        store.load()

    assert error.value.status_code == 503


def test_search_index_store_rejects_non_object_json(tmp_path) -> None:
    path = tmp_path / "search.json"
    write_json(path, [])
    store = SearchIndexStore(path)

    with pytest.raises(HTTPException) as error:
        store.load()

    assert error.value.status_code == 500


def test_session_message_store_indexes_valid_session_ids(tmp_path) -> None:
    path = tmp_path / "sessions.json"
    write_json(
        path,
        [
            {"session_id": 1, "messages": [{"message_id": "a"}]},
            {"session_id": "2", "messages": []},
            {"session_id": None, "messages": []},
            "invalid",
        ],
    )

    sessions = SessionMessageStore(path).load()

    assert sorted(sessions) == [1, 2]
    assert sessions[1]["messages"][0]["message_id"] == "a"


def test_raw_media_store_extracts_safe_metadata_from_fixture(tmp_path) -> None:
    path = tmp_path / "data.json"
    write_json(
        path,
        {
            "messages": [
                {
                    "localId": 1897,
                    "localType": 34,
                    "voiceFilename": "voice_wxid_x_1897_1738826207_111.wav",
                },
                {
                    "localId": 2000,
                    "localType": 47,
                    "emojiCdnUrl": "https://example.test/emoji.gif",
                    "emojiMd5": "abc123",
                },
            ]
        },
    )

    metadata = RawMediaStore(path).load()

    assert metadata["1897"]["kind"] == "voice"
    assert metadata["1897"]["media_name"] == "voice_wxid_x_1897_1738826207_111.wav"
    assert metadata["2000"]["media_url"] == "https://example.test/emoji.gif"


def test_voice_transcript_store_indexes_by_filename_local_id(tmp_path) -> None:
    path = tmp_path / "voice_transcriptions.jsonl"
    path.write_text(
        '{"filename":"voice_wxid_x_1897_1738826207_111.wav","text":"转写文本"}\n',
        encoding="utf-8",
    )

    metadata = VoiceTranscriptStore(path).load()

    assert metadata["1897"] == {
        "transcript_text": "转写文本",
        "media_path": "voice_wxid_x_1897_1738826207_111.wav",
        "media_name": "voice_wxid_x_1897_1738826207_111.wav",
    }


def test_artifact_stores_reexports_store_classes() -> None:
    assert artifact_stores.AgentArtifactStore is AgentArtifactStore
    assert artifact_stores.SummaryStore is SummaryStore
    assert artifact_stores.SearchIndexStore is SearchIndexStore
    assert artifact_stores.SessionMessageStore is SessionMessageStore
    assert artifact_stores.RawMediaStore is RawMediaStore
    assert artifact_stores.VoiceTranscriptStore is VoiceTranscriptStore


def test_agent_artifact_store_create_list_read_update_delete(tmp_path) -> None:
    store = AgentArtifactStore(tmp_path / "agent_artifacts")

    created = store.create(
        {
            "artifact_id": "image/unsafe id",
            "artifact_type": "image",
            "title": "生成图片",
            "content": {"image_url": "/api/agent/images/stub.png"},
        },
        run_id="run_test",
        tool_name="generate_image",
    )

    assert created["artifact_id"] == "imageunsafeid"
    assert created["schema_version"] == "agent_artifact.v1"
    assert created["run_id"] == "run_test"
    assert created["tool_name"] == "generate_image"
    assert created["status"] == "completed"
    assert store.read("imageunsafeid")["content"]["image_url"] == "/api/agent/images/stub.png"
    assert store.list(run_id="run_test")[0]["artifact_id"] == "imageunsafeid"
    assert store.list(run_id="other") == []

    failed = store.update_status("imageunsafeid", status="failed", error="provider unavailable")
    assert failed["status"] == "failed"
    assert failed["error"] == "provider unavailable"

    updated = store.update(
        "imageunsafeid",
        {
            "artifact_type": "image",
            "title": "重试图片",
            "content": {"image_url": "/api/agent/images/retry.png"},
        },
    )
    assert updated["artifact_id"] == "imageunsafeid"
    assert updated["run_id"] == "run_test"
    assert updated["created_at"] == created["created_at"]
    assert updated["title"] == "重试图片"
    assert updated["content"]["image_url"] == "/api/agent/images/retry.png"

    assert store.delete("imageunsafeid") is True
    with pytest.raises(FileNotFoundError):
        store.read("imageunsafeid")
