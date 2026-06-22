from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pytest

from wechat_relationship_ai.services.media_service import MediaService, extract_raw_media_metadata


def make_service(tmp_path, monkeypatch: pytest.MonkeyPatch) -> MediaService:
    voice_dir = tmp_path / "voices"
    image_dir = tmp_path / "images"
    emoji_dir = tmp_path / "emojis"
    voice_dir.mkdir()
    image_dir.mkdir()
    emoji_dir.mkdir()
    monkeypatch.setenv("WECHAT_AI_VOICE_DIR", str(voice_dir))
    monkeypatch.setenv("WECHAT_AI_IMAGE_DIR", str(image_dir))
    monkeypatch.setenv("WECHAT_AI_EMOJI_DIR", str(emoji_dir))
    return MediaService(project_root=tmp_path)


def test_voice_media_prefers_message_time_over_wrong_local_id(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    service = make_service(tmp_path, monkeypatch)
    voice_dir = tmp_path / "voices"
    wrong = voice_dir / "voice_wxid_nu30glk31dhf22_1897_1738826207_1839356643402099944.wav"
    correct = voice_dir / "voice_wxid_nu30glk31dhf22_2011_1738918911_3881490856214786729.wav"
    wrong.write_bytes(b"wrong")
    correct.write_bytes(b"correct")

    path = service.media_file_candidate(
        {
            "message_id": "1897",
            "kind": "voice",
            "time": "2025-02-07T17:01:51",
            "media_path": wrong.name,
            "media_name": wrong.name,
        }
    )

    assert path == correct


def test_voice_media_uses_time_match_for_neighboring_message(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    service = make_service(tmp_path, monkeypatch)
    voice_dir = tmp_path / "voices"
    expected = voice_dir / "voice_wxid_nu30glk31dhf22_2012_1738918950_1111111111111111111.wav"
    wrong = voice_dir / "voice_wxid_nu30glk31dhf22_1899_1738826207_2222222222222222222.wav"
    expected.write_bytes(b"expected")
    wrong.write_bytes(b"wrong")

    path = service.media_file_candidate(
        {
            "message_id": "1899",
            "kind": "voice",
            "time": datetime.fromtimestamp(1738918950),
            "media_path": wrong.name,
            "media_name": wrong.name,
        }
    )

    assert path == expected


def test_voice_media_accepts_numeric_create_time(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    service = make_service(tmp_path, monkeypatch)
    voice_dir = tmp_path / "voices"
    expected = voice_dir / "voice_wxid_nu30glk31dhf22_2012_1738918950_1111111111111111111.wav"
    expected.write_bytes(b"expected")

    path = service.media_file_candidate(
        {
            "message_id": "1899",
            "kind": "voice",
            "createTime": 1738918950,
        }
    )

    assert path == expected


def test_emoji_cdn_url_is_preserved(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    service = make_service(tmp_path, monkeypatch)
    message = {
        "message_id": "e1",
        "kind": "emoji",
        "media_url": "https://example.test/emoji.gif",
        "media_path": "abc123",
    }

    assert service.media_url_for_message(message) == "https://example.test/emoji.gif"
    display = service.prepare_message_for_display(message)
    assert display["media_url"] == "https://example.test/emoji.gif"
    assert "media_path" not in display


def test_image_local_file_gets_generated_media_url(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    service = make_service(tmp_path, monkeypatch)
    image = tmp_path / "images" / "photo.jpg"
    image.write_bytes(b"image")
    message = {
        "message_id": "img1",
        "kind": "image",
        "media_path": "photo.jpg",
        "media_name": "photo.jpg",
    }

    assert service.media_file_candidate(message) == image
    assert service.media_url_for_message(message) == "/api/media/messages/img1.jpg"
    display = service.prepare_message_for_display(message)
    assert display["media_url"] == "/api/media/messages/img1.jpg"
    assert display["media_name"] == "photo.jpg"
    assert "media_path" not in display


def test_media_roots_include_current_object_source(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    objects_root = tmp_path / "objects"
    object_root = objects_root / "demo-object"
    object_image_dir = object_root / "source" / "images"
    object_image_dir.mkdir(parents=True)
    (object_root / "object.json").write_text(json.dumps({"object_id": "demo-object"}), encoding="utf-8")
    env_image_dir = tmp_path / "env-images"
    env_image_dir.mkdir()
    monkeypatch.setenv("WECHAT_AI_ENV_PATH", str(tmp_path / ".env"))
    monkeypatch.setenv("WECHAT_AI_OBJECT_ROOT", str(objects_root))
    monkeypatch.setenv("WECHAT_AI_ACTIVE_OBJECT_ID", "demo-object")
    monkeypatch.delenv("WECHAT_AI_IMAGE_DIR", raising=False)

    service = MediaService(project_root=tmp_path)

    roots = service.media_roots_for_kind("image")
    assert roots[0] == object_image_dir
    assert Path("data/images") in roots

    monkeypatch.setenv("WECHAT_AI_IMAGE_DIR", str(env_image_dir))

    roots = service.media_roots_for_kind("image")
    assert roots[:2] == [env_image_dir, object_image_dir]


def test_raw_voice_metadata_does_not_validate_by_local_id() -> None:
    metadata = extract_raw_media_metadata(
        {
            "localType": 34,
            "voiceFilename": "voice_wxid_nu30glk31dhf22_1897_1738826207_1839356643402099944.wav",
        }
    )

    assert metadata["kind"] == "voice"
    assert metadata["media_name"] == "voice_wxid_nu30glk31dhf22_1897_1738826207_1839356643402099944.wav"


def test_api_media_wrapper_imports_remain_available() -> None:
    from wechat_relationship_ai.api import media_extensions_for_kind

    assert ".wav" in media_extensions_for_kind("voice")
