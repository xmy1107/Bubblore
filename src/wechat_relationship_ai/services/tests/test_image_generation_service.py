from __future__ import annotations

import base64
from pathlib import Path
from typing import Any

import pytest

from wechat_relationship_ai.infrastructure.llm_client import LLMClientError
from wechat_relationship_ai.infrastructure.llm_client import OpenAICompatibleClient
from wechat_relationship_ai.services.image_generation_service import DEFAULT_IMAGE_TIMEOUT_SECONDS
from wechat_relationship_ai.services.image_generation_service import DEFAULT_IMAGE_FALLBACK_TIMEOUT_SECONDS
from wechat_relationship_ai.services.image_generation_service import ImageGenerationService


class StubImageClient:
    provider = "autocode"
    model = "gpt-image-2"

    def generate_image(self, **kwargs: Any) -> dict[str, Any]:
        assert kwargs["response_format"] == "url"
        return {
            "id": "img_1",
            "data": [
                {
                    "url": "https://upload.example/test.png",
                }
            ],
        }


def test_image_generation_service_persists_b64_response(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WECHAT_AI_AGENT_CONFIG_DIR", str(tmp_path / "agent_config"))
    monkeypatch.setenv("IMAGE_LLM_PROVIDER", "autocode")
    monkeypatch.setenv("AUTOCODE_IMAGE_MODEL", "gpt-image-2")

    service = ImageGenerationService(output_dir=tmp_path / "images", raw_output_dir=tmp_path / "raw")

    monkeypatch.setattr(
        "wechat_relationship_ai.services.image_generation_service.OpenAICompatibleClient",
        lambda **kwargs: StubImageClient(),
    )
    monkeypatch.setattr(
        service,
        "_download_image",
        lambda image_url, output_path, *, timeout_seconds: output_path.write_bytes(b"png-bytes"),
    )

    result = service.generate({"prompt": "生成一张测试图", "request_id": "test_image"})

    image_path = Path(result["image_path"])
    assert image_path.read_bytes() == b"png-bytes"
    assert result["image_url"] == f"/api/agent/images/{image_path.name}"
    assert result["provider"] == "autocode"
    assert result["model"] == "gpt-image-2"


def test_image_generation_service_uses_bounded_default_timeouts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WECHAT_AI_AGENT_CONFIG_DIR", str(tmp_path / "agent_config"))
    monkeypatch.setenv("IMAGE_LLM_PROVIDER", "autocode")
    monkeypatch.setenv("AUTOCODE_IMAGE_MODEL", "gpt-image-2")

    client_kwargs: dict[str, Any] = {}
    download_timeouts: list[float] = []
    service = ImageGenerationService(output_dir=tmp_path / "images", raw_output_dir=tmp_path / "raw")

    def fake_client(**kwargs: Any) -> StubImageClient:
        client_kwargs.update(kwargs)
        return StubImageClient()

    def fake_download(image_url: str, output_path: Path, *, timeout_seconds: float) -> None:
        download_timeouts.append(timeout_seconds)
        output_path.write_bytes(b"png-bytes")

    monkeypatch.setattr(
        "wechat_relationship_ai.services.image_generation_service.OpenAICompatibleClient",
        fake_client,
    )
    monkeypatch.setattr(service, "_download_image", fake_download)

    service.generate({"prompt": "生成一张测试图", "request_id": "timeout_defaults"})

    assert client_kwargs["timeout_seconds"] == DEFAULT_IMAGE_TIMEOUT_SECONDS
    assert download_timeouts == [20.0]


def test_apimart_key_can_use_agent_provider_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WECHAT_AI_AGENT_CONFIG_DIR", str(tmp_path / "agent_config"))
    monkeypatch.setenv("WECHAT_AI_ENV_PATH", str(tmp_path / ".env"))
    config_dir = tmp_path / "agent_config"
    config_dir.mkdir()
    (config_dir / "models.json").write_text(
        '{"provider_configs":{"apimart":{"api_key":"configured-key"}}}',
        encoding="utf-8",
    )
    monkeypatch.delenv("APIMART_API_KEY", raising=False)

    service = ImageGenerationService(output_dir=tmp_path / "images", raw_output_dir=tmp_path / "raw")

    assert service._apimart_api_key() == "configured-key"


def test_openai_image_client_wraps_read_timeout_as_llm_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AUTOCODE_TEXT_API_KEY", "test-key")
    monkeypatch.setenv("AUTOCODE_BASE_URL", "https://provider.example/v1")
    client = OpenAICompatibleClient(provider="autocode", model="gpt-image-2", timeout_seconds=1)

    def fake_urlopen(*args: Any, **kwargs: Any) -> Any:
        raise TimeoutError("The read operation timed out")

    monkeypatch.setattr("wechat_relationship_ai.infrastructure.llm_client.request.urlopen", fake_urlopen)

    with pytest.raises(LLMClientError, match="connection failed"):
        client.generate_image(prompt="test", response_format="url")


def test_image_generation_service_uses_apimart_task_flow(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WECHAT_AI_AGENT_CONFIG_DIR", str(tmp_path / "agent_config"))
    monkeypatch.setenv("IMAGE_LLM_PROVIDER", "apimart")
    monkeypatch.setenv("APIMART_API_KEY", "test-key")

    service = ImageGenerationService(output_dir=tmp_path / "images", raw_output_dir=tmp_path / "raw")
    posts: list[dict[str, Any]] = []

    def fake_post(
        url: str,
        payload: dict[str, Any],
        *,
        api_key: str,
        timeout_seconds: float,
    ) -> dict[str, Any]:
        posts.append({"url": url, "payload": payload, "api_key": api_key})
        return {"code": 200, "data": [{"status": "submitted", "task_id": "task_1"}]}

    monkeypatch.setattr(service, "_apimart_post_json", fake_post)
    monkeypatch.setattr(
        service,
        "_apimart_get_json",
        lambda url, *, api_key, timeout_seconds: {
            "code": 200,
            "data": {
                "id": "task_1",
                "status": "completed",
                "progress": 100,
                "result": {"images": [{"url": ["https://upload.example/test.png"]}]},
            },
        },
    )
    monkeypatch.setattr(
        service,
        "_download_image",
        lambda image_url, output_path, *, timeout_seconds: output_path.write_bytes(b"apimart-png"),
    )

    result = service.generate(
        {
            "prompt": "生成一张测试图",
            "request_id": "apimart_image",
            "initial_poll_delay_seconds": 0,
            "poll_interval_seconds": 0,
        }
    )

    image_path = Path(result["image_path"])
    assert image_path.read_bytes() == b"apimart-png"
    assert result["provider"] == "apimart"
    assert result["model"] == "gpt-image-2-official"
    assert result["resolution"] == "2k"
    assert result["moderation"] == "low"
    assert result["task_id"] == "task_1"
    assert posts[0]["api_key"] == "test-key"
    assert posts[0]["payload"]["resolution"] == "2k"
    assert posts[0]["payload"]["moderation"] == "low"
    assert posts[0]["payload"]["size"] == "1:1"


def test_apimart_returns_remote_url_when_download_times_out(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WECHAT_AI_AGENT_CONFIG_DIR", str(tmp_path / "agent_config"))
    monkeypatch.setenv("IMAGE_LLM_PROVIDER", "apimart")
    monkeypatch.setenv("APIMART_API_KEY", "test-key")

    service = ImageGenerationService(output_dir=tmp_path / "images", raw_output_dir=tmp_path / "raw")
    remote_url = "https://upload.example/test.png"
    monkeypatch.setattr(
        service,
        "_apimart_post_json",
        lambda url, payload, *, api_key, timeout_seconds: {
            "code": 200,
            "data": [{"status": "submitted", "task_id": "task_1"}],
        },
    )
    monkeypatch.setattr(
        service,
        "_apimart_get_json",
        lambda url, *, api_key, timeout_seconds: {
            "code": 200,
            "data": {
                "id": "task_1",
                "status": "completed",
                "result": {"images": [{"url": [remote_url]}]},
            },
        },
    )
    monkeypatch.setattr(
        service,
        "_download_image",
        lambda image_url, output_path, *, timeout_seconds: (_ for _ in ()).throw(
            LLMClientError("failed to download generated image: The read operation timed out")
        ),
    )

    result = service.generate(
        {
            "prompt": "生成一张测试图",
            "request_id": "download_timeout",
            "initial_poll_delay_seconds": 0,
            "poll_interval_seconds": 0,
        }
    )

    assert result["image_url"] == remote_url
    assert result["remote_image_url"] == remote_url
    assert result["image_path"] is None
    assert result["download_error"]
    assert result["source"] == "apimart_task_apimart_result_url"


def test_image_generation_service_falls_back_to_apimart_when_primary_fails(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WECHAT_AI_AGENT_CONFIG_DIR", str(tmp_path / "agent_config"))
    monkeypatch.setenv("IMAGE_LLM_PROVIDER", "autocode")
    monkeypatch.setenv("AUTOCODE_IMAGE_MODEL", "gpt-image-2")
    monkeypatch.setenv("APIMART_API_KEY", "test-key")

    service = ImageGenerationService(output_dir=tmp_path / "images", raw_output_dir=tmp_path / "raw")

    monkeypatch.setattr(
        service,
        "_generate_openai_compatible",
        lambda *args, **kwargs: (_ for _ in ()).throw(LLMClientError("primary failed")),
    )
    monkeypatch.setattr(
        service,
        "_generate_with_apimart",
        lambda payload, *, prompt, request_id, configured_model: {
            "provider": "apimart",
            "model": "gpt-image-2-official",
            "prompt": prompt,
            "image_path": str(tmp_path / "images" / "fallback.png"),
            "image_url": "/api/agent/images/fallback.png",
            "source": "apimart_task_url",
        },
    )

    result = service.generate({"prompt": "生成一张测试图", "request_id": "fallback"})

    assert result["provider"] == "apimart"
    assert result["fallback_from_provider"] == "autocode"
    assert "primary failed" in result["fallback_reason"]


def test_image_generation_service_falls_back_to_apimart_after_timeout(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("WECHAT_AI_AGENT_CONFIG_DIR", str(tmp_path / "agent_config"))
    monkeypatch.setenv("IMAGE_LLM_PROVIDER", "autocode")
    monkeypatch.setenv("AUTOCODE_IMAGE_MODEL", "gpt-image-2")
    monkeypatch.setenv("APIMART_API_KEY", "test-key")

    service = ImageGenerationService(output_dir=tmp_path / "images", raw_output_dir=tmp_path / "raw")

    monkeypatch.setattr(
        service,
        "_generate_openai_compatible",
        lambda *args, **kwargs: (_ for _ in ()).throw(LLMClientError("Autocode connection failed: timed out")),
    )
    fallback_payloads: list[dict[str, Any]] = []

    def fake_apimart(payload: dict[str, Any], *, prompt: str, request_id: str, configured_model: str | None) -> dict[str, Any]:
        fallback_payloads.append(payload)
        return {
            "provider": "apimart",
            "model": "gpt-image-2-official",
            "prompt": prompt,
            "image_path": str(tmp_path / "images" / "timeout_fallback.png"),
            "image_url": "/api/agent/images/timeout_fallback.png",
            "source": "apimart_task_url",
        }

    monkeypatch.setattr(service, "_generate_with_apimart", fake_apimart)

    result = service.generate({"prompt": "生成一张测试图", "request_id": "timeout_fallback"})

    assert result["provider"] == "apimart"
    assert result["fallback_from_provider"] == "autocode"
    assert "timed out" in result["fallback_reason"]
    assert fallback_payloads[0]["timeout_seconds"] == DEFAULT_IMAGE_FALLBACK_TIMEOUT_SECONDS


def test_image_generation_service_validates_prompt_and_file_scope(tmp_path: Path) -> None:
    service = ImageGenerationService(output_dir=tmp_path / "images", raw_output_dir=tmp_path / "raw")

    with pytest.raises(ValueError, match="prompt is required"):
        service.generate({})

    assert service.file_path("../secret.png") is None


def test_image_generation_service_reads_legacy_output_dirs(tmp_path: Path) -> None:
    current_dir = tmp_path / "current_images"
    legacy_dir = tmp_path / "legacy_images"
    legacy_dir.mkdir()
    legacy_image = legacy_dir / "old_comic.png"
    legacy_image.write_bytes(b"old-comic")
    service = ImageGenerationService(
        output_dir=current_dir,
        raw_output_dir=tmp_path / "raw",
        legacy_output_dirs=[legacy_dir],
    )

    assert service.file_path("old_comic.png") == legacy_image.resolve()
    assert service.file_path("../old_comic.png") is None


def test_image_generation_service_reads_default_legacy_generated_images(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    legacy_dir = tmp_path / "tmp" / "generated_images"
    legacy_dir.mkdir(parents=True)
    legacy_image = legacy_dir / "old_default_comic.png"
    legacy_image.write_bytes(b"old-default-comic")
    service = ImageGenerationService(
        output_dir=tmp_path / "objects" / "derived" / "generated_images",
        raw_output_dir=tmp_path / "objects" / "derived" / "generated_images" / "_raw",
    )

    assert service.file_path("old_default_comic.png") == legacy_image.resolve()
