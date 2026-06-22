from __future__ import annotations

import json
from pathlib import Path

import pytest

from wechat_relationship_ai.services.object_workspace_service import (
    ACTIVE_OBJECT_ENV,
    ObjectWorkspaceService,
    current_object_paths,
    validate_chat_json_text,
    validate_transcripts_jsonl_text,
)


def chat_json() -> str:
    return json.dumps(
        {
            "messages": [
                {
                    "localId": 1001,
                    "formattedTime": "2025-01-01 10:00:00",
                    "isSend": 1,
                    "type": "文本消息",
                    "localType": 1,
                    "content": "hello",
                },
                {
                    "localId": 1002,
                    "formattedTime": "2025-01-01 10:01:00",
                    "isSend": 0,
                    "type": "文本消息",
                    "localType": 1,
                    "content": "hi",
                },
            ]
        },
        ensure_ascii=False,
    )


def transcript_jsonl() -> str:
    return '{"filename":"voice_wxid_1001_1735700000_0.amr","text":"语音文本"}\n'


def test_create_object_writes_uploads_and_custom_profile(tmp_path: Path) -> None:
    service = ObjectWorkspaceService(root=tmp_path / "objects", project_root=tmp_path)

    result = service.create_object(
        {
            "relationship_type": "friends",
            "self_name": "自己",
            "opponent_name": "对方",
            "chat_json_text": chat_json(),
            "transcripts_jsonl_text": transcript_jsonl(),
            "redaction_entries": [
                {"raw": "自己", "label": "姓名"},
                {"raw": "某小区", "label": "地址"},
            ],
        }
    )

    assert result["object_id"] == "对方"
    assert result["active"] is True
    paths = service.paths_for_object("对方")
    assert paths.data_json.exists()
    assert paths.transcripts_jsonl.exists()
    assert json.loads(paths.redaction_lexicon.read_text(encoding="utf-8")) == {
        "某小区": "ADDRESS",
        "自己": "PERSON",
    }

    status = service.run_step("对方", "relationship_profile")
    assert status["steps"]["relationship_profile"]["status"] == "completed"
    profile = json.loads(paths.relationship_profile.read_text(encoding="utf-8"))
    assert profile["participant_a_label"] == "自己"
    assert profile["participant_b_label"] == "对方"
    assert profile["relationship_type"] == "friends"


def test_create_object_uses_unique_opponent_folder(tmp_path: Path) -> None:
    service = ObjectWorkspaceService(root=tmp_path / "objects", project_root=tmp_path)
    payload = {
        "relationship_type": "romantic",
        "self_name": "A",
        "opponent_name": "B",
        "chat_json_text": chat_json(),
    }

    first = service.create_object(payload)
    second = service.create_object(payload)

    assert first["object_id"] == "B"
    assert second["object_id"] == "B-2"


def test_activate_object_can_persist_env_active_object(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    env_path = tmp_path / ".env"
    monkeypatch.setenv("WECHAT_AI_ENV_PATH", str(env_path))
    service = ObjectWorkspaceService(root=tmp_path / "objects", project_root=tmp_path, persist_env=True)
    service.create_object(
        {
            "relationship_type": "romantic",
            "self_name": "A",
            "opponent_name": "B",
            "chat_json_text": chat_json(),
        }
    )

    assert service.active_object_id() == "B"
    assert f"{ACTIVE_OBJECT_ENV}=B" in env_path.read_text(encoding="utf-8")
    assert service.active_object_source() == ".env"


def test_current_object_paths_prefers_env_active_object(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    service = ObjectWorkspaceService(root=tmp_path / "objects", project_root=tmp_path)
    first = service.create_object(
        {
            "relationship_type": "romantic",
            "self_name": "A",
            "opponent_name": "B",
            "chat_json_text": chat_json(),
        }
    )
    second = service.create_object(
        {
            "relationship_type": "friends",
            "self_name": "A",
            "opponent_name": "C",
            "chat_json_text": chat_json(),
        }
    )
    monkeypatch.setenv(ACTIVE_OBJECT_ENV, first["object_id"])

    paths = current_object_paths(tmp_path / "objects")

    assert second["object_id"] == "C"
    assert paths is not None
    assert paths.root.name == "B"
    assert paths.agent_runs == tmp_path / "objects" / "B" / "derived" / "agent_runs"
    assert paths.llm_raw_agent == tmp_path / "objects" / "B" / "derived" / "llm_raw_agent"


def test_validate_chat_json_rejects_missing_messages() -> None:
    with pytest.raises(ValueError, match="messages"):
        validate_chat_json_text("{}")


def test_validate_transcripts_requires_parseable_local_id() -> None:
    with pytest.raises(ValueError, match="localId"):
        validate_transcripts_jsonl_text('{"filename":"bad.amr","text":"x"}\n')
