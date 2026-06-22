from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from wechat_relationship_ai.api_routes.agent_routes import AgentRouteDeps, register_agent_routes


def summary_fixture() -> dict[str, Any]:
    return {"summary_id": "fixture"}


def as_display(payload: Any) -> Any:
    return {"display": payload}


class StubPersonalityService:
    def chat(self, payload: dict[str, Any], summary: dict[str, Any]) -> dict[str, Any]:
        message = str(payload.get("message") or "").strip()
        if not message:
            raise ValueError("message or user message is required")
        return {"method": "personality_chat", "message": message, "summary_id": summary["summary_id"]}


class StubAgentService:
    def run(self, payload: dict[str, Any], summary: dict[str, Any]) -> dict[str, Any]:
        task = str(payload.get("task") or "").strip()
        if not task:
            raise ValueError("task is required")
        return {"method": "run", "task": task, "summary_id": summary["summary_id"]}

    def list_runs(self, *, limit: int) -> dict[str, Any]:
        return {"method": "list_runs", "limit": limit}

    def run_detail(self, run_id: str) -> dict[str, Any] | None:
        if run_id == "run1":
            return {"method": "run_detail", "run_id": run_id}
        return None

    def delete_run(self, run_id: str) -> bool:
        return run_id == "run1"

    def retry_comic_page(self, artifact_id: str, page_no: int, payload: dict[str, Any]) -> dict[str, Any]:
        if artifact_id == "missing":
            raise FileNotFoundError(artifact_id)
        if artifact_id == "not_comic":
            raise ValueError("artifact is not a comic_book")
        return {
            "method": "retry_comic_page",
            "artifact_id": artifact_id,
            "page_no": page_no,
            "size": payload.get("size"),
        }

    def chat(self, payload: dict[str, Any], summary: dict[str, Any]) -> dict[str, Any]:
        messages = payload.get("messages") or []
        if not isinstance(messages, list):
            raise ValueError("messages must be a list")
        if not messages:
            raise ValueError("task or user message is required")
        return {"method": "chat", "message_count": len(messages), "summary_id": summary["summary_id"]}

    async def chat_events(self, payload: dict[str, Any], summary: dict[str, Any]):
        messages = payload.get("messages") or []
        if not isinstance(messages, list):
            raise ValueError("messages must be a list")
        if not messages:
            raise ValueError("task or user message is required")
        yield {"event": "agent.message.update", "message": {"type": "thinking", "content": "开始运行 Agent"}}
        yield {
            "event": "agent.final",
            "final": {
                "method": "chat_events",
                "message_count": len(messages),
                "summary_id": summary["summary_id"],
            },
        }


class StubImageGenerationService:
    def __init__(self, image_path: Path | None = None) -> None:
        self.image_path = image_path

    def generate(self, payload: dict[str, Any]) -> dict[str, Any]:
        prompt = str(payload.get("prompt") or "").strip()
        if not prompt:
            raise ValueError("prompt is required")
        return {
            "prompt": prompt,
            "image_url": "/api/agent/images/stub.png",
            "provider": "autocode",
            "model": "gpt-image-2",
        }

    def file_path(self, filename: str) -> Path | None:
        if filename == "stub.png" and self.image_path and self.image_path.exists():
            return self.image_path
        return None


def make_client(image_service: StubImageGenerationService | None = None) -> TestClient:
    app = FastAPI()
    register_agent_routes(
        app,
        AgentRouteDeps(
            load_summary=summary_fixture,
            as_display=as_display,
            agent_service=StubAgentService,
            personality_service=StubPersonalityService,
            image_generation_service=(lambda: image_service) if image_service else None,
        ),
    )
    return TestClient(app)


def test_personality_agent_chat_maps_service_and_validation_error() -> None:
    client = make_client()

    assert client.post("/api/personality-agent/chat", json={"message": "怎么表达边界"}).json() == {
        "display": {
            "method": "personality_chat",
            "message": "怎么表达边界",
            "summary_id": "fixture",
        }
    }
    response = client.post("/api/personality-agent/chat", json={})
    assert response.status_code == 400
    assert response.json()["detail"] == "message or user message is required"


def test_agent_config_routes_read_and_write_runtime_files(tmp_path: Path, monkeypatch: Any) -> None:
    monkeypatch.setenv("WECHAT_AI_AGENT_CONFIG_DIR", str(tmp_path / "agent_config"))
    for key in (
        "AGENT_LLM_PROVIDER",
        "AGENT_LLM_MODEL",
        "PERSONALITY_AGENT_LLM_PROVIDER",
        "PERSONALITY_AGENT_LLM_MODEL",
        "PK_LLM_PROVIDER",
        "PK_LLM_MODEL",
        "LLM_PROVIDER",
        "LLM_MODEL",
        "WECHAT_AI_EMBEDDING_MODEL",
        "TEXT_LLM_PROVIDER",
        "TEXT_LLM_MODEL",
        "IMAGE_LLM_PROVIDER",
        "IMAGE_MODEL",
        "DEEPSEEK_API_KEY",
        "APIMART_API_KEY",
        "AUTOCODE_TEXT_API_KEY",
        "AUTOCODE_IMAGE_API_KEY",
        "AUTOCODE_BASE_URL",
        "WECHAT_AI_APP_ICON",
        "WECHAT_AI_ENV_PATH",
    ):
        monkeypatch.delenv(key, raising=False)
    env_path = tmp_path / ".env"
    env_path.write_text(
        "\n".join(
            [
                "TEXT_LLM_PROVIDER=deepseek",
                "DEEPSEEK_API_KEY=sk-existing-deepseek",
                "DEEPSEEK_MODEL=deepseek-v4-pro",
                "IMAGE_LLM_PROVIDER=apimart",
                "APIMART_API_KEY=sk-existing-apimart",
                "APIMART_IMAGE_MODEL=gpt-image-2-official",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("WECHAT_AI_ENV_PATH", str(env_path))
    client = make_client()

    initial = client.get("/api/agent/config").json()
    assert "SOUL" in initial["soul_md"]
    assert "USER" in initial["user_md"]
    assert "default" in initial["soul_templates"]
    assert initial["models"]["text_provider"] == "deepseek"
    assert initial["models"]["image_provider"] == "apimart"
    assert initial["models"]["image_model"] == "gpt-image-2-official"
    assert initial["ui"]["app_icon"] == "/static/legacy/assets/icons/bubbles/bubble-01.png"
    assert initial["privacy"]["allow_raw_text_context"] is False
    assert len(initial["ui"]["app_icon_options"]) == 16
    assert any(option["value"] == "deepseek" for option in initial["provider_options"])
    assert any(option["value"] == "apimart" for option in initial["provider_options"])
    assert {option["value"] for option in initial["provider_options"]} == {"deepseek", "autocode", "apimart"}
    assert any(option["value"] == "deepseek" for option in initial["text_provider_options"])
    assert all(option["value"] != "deepseek" for option in initial["image_provider_options"])
    assert "gpt-image-2-official" in initial["image_model_options"]
    assert "gpt-image-2" in initial["image_model_options"]
    assert initial["provider_meta"]["deepseek"]["base_url_editable"] is False
    assert initial["provider_meta"]["autocode"]["base_url_editable"] is True
    assert initial["provider_configs"]["deepseek"]["api_key_configured"] is True
    assert initial["provider_configs"]["deepseek"]["api_key_display"].startswith("sk-e")
    assert "****" in initial["provider_configs"]["deepseek"]["api_key_display"]
    assert initial["provider_configs"]["apimart"]["api_key_configured"] is True

    response = client.post(
        "/api/agent/config",
        json={
            "soul_template": "custom",
            "soul_md": "# SOUL\n\n自定义人格",
            "user_md": "# USER\n\n自己，参与者A",
            "models": {
                "text_provider": "autocode",
                "text_model": "gpt-5.5",
                "image_provider": "autocode",
                "image_model": "gpt-image-2",
                "embedding_model": "hashing",
            },
            "ui": {"app_icon": "/static/legacy/assets/icons/bubbles/bubble-08.png"},
            "privacy": {"allow_raw_text_context": True},
            "provider_configs": {
                "autocode": {
                    "provider": "autocode",
                    "scope": "text",
                    "api_key": "sk-autocode-text",
                    "base_url": "https://relay.example/v1",
                    "model": "gpt-5.5",
                },
                "autocode_image": {
                    "provider": "autocode",
                    "scope": "image",
                    "api_key": "sk-autocode-image",
                    "base_url": "https://relay.example/v1",
                    "image_model": "gpt-image-2",
                }
            },
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["soul_md"] == "# SOUL\n\n自定义人格"
    assert payload["user_md"] == "# USER\n\n自己，参与者A"
    assert payload["models"]["text_provider"] == "autocode"
    assert payload["models"]["text_model"] == "gpt-5.5"
    assert payload["models"]["image_model"] == "gpt-image-2"
    assert payload["models"]["embedding_model"] == "hashing"
    assert payload["ui"]["app_icon"] == "/static/legacy/assets/icons/bubbles/bubble-08.png"
    assert payload["privacy"]["allow_raw_text_context"] is True
    assert payload["provider_configs"]["autocode"]["api_key_configured"] is True
    assert "api_key" not in payload["provider_configs"]["autocode"]
    assert payload["image_provider_configs"]["autocode"]["api_key_configured"] is True
    assert payload["provider_configs"]["autocode"]["base_url"] == "https://relay.example/v1"
    assert (tmp_path / "agent_config" / "SOUL.md").exists()
    assert (tmp_path / "agent_config" / "models.json").exists()
    stored_models = json.loads((tmp_path / "agent_config" / "models.json").read_text(encoding="utf-8"))
    assert stored_models["provider_configs"]["autocode"]["text_api_key"] == "sk-autocode-text"
    assert stored_models["provider_configs"]["autocode"]["image_api_key"] == "sk-autocode-image"
    assert stored_models["ui"]["app_icon"] == "/static/legacy/assets/icons/bubbles/bubble-08.png"
    assert stored_models["privacy"]["allow_raw_text_context"] is True
    env_values = dict(
        line.split("=", 1)
        for line in env_path.read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#") and "=" in line
    )
    assert env_values["TEXT_LLM_PROVIDER"] == "autocode"
    assert env_values["IMAGE_LLM_PROVIDER"] == "autocode"
    assert env_values["AUTOCODE_TEXT_API_KEY"] == "sk-autocode-text"
    assert env_values["AUTOCODE_IMAGE_API_KEY"] == "sk-autocode-image"
    assert env_values["AUTOCODE_BASE_URL"] == "https://relay.example/v1"
    assert env_values["AUTOCODE_TEXT_MODEL"] == "gpt-5.5"
    assert env_values["AUTOCODE_IMAGE_MODEL"] == "gpt-image-2"
    assert env_values["WECHAT_AI_APP_ICON"] == "/static/legacy/assets/icons/bubbles/bubble-08.png"

    masked_key = payload["provider_configs"]["autocode"]["api_key_display"]
    response = client.post(
        "/api/agent/config",
        json={
            "models": {
                "text_provider": "autocode",
                "text_model": "gpt-5.5",
                "image_provider": "autocode",
                "image_model": "gpt-image-2",
                "embedding_model": "hashing",
            },
            "provider_configs": {
                "autocode": {
                    "provider": "autocode",
                    "scope": "text",
                    "api_key": masked_key,
                    "base_url": "https://relay.example/v1",
                    "model": "gpt-5.5",
                },
                "autocode_image": {
                    "provider": "autocode",
                    "scope": "image",
                    "api_key": payload["image_provider_configs"]["autocode"]["api_key_display"],
                    "base_url": "https://relay.example/v1",
                    "image_model": "gpt-image-2",
                }
            },
        },
    )
    assert response.status_code == 200
    env_values = dict(
        line.split("=", 1)
        for line in env_path.read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#") and "=" in line
    )
    assert env_values["AUTOCODE_TEXT_API_KEY"] == "sk-autocode-text"
    assert env_values["AUTOCODE_IMAGE_API_KEY"] == "sk-autocode-image"


def test_agent_config_migrates_dark_app_icon_back_to_light(tmp_path: Path, monkeypatch: Any) -> None:
    monkeypatch.setenv("WECHAT_AI_AGENT_CONFIG_DIR", str(tmp_path / "agent_config"))
    client = make_client()

    response = client.post(
        "/api/agent/config",
        json={
            "soul_md": "# SOUL\n\n自定义人格",
            "user_md": "# USER\n\n自己，参与者A",
            "ui": {"app_icon": "/static/legacy/assets/icons/bubbles-dark/bubble-dark-03.png"},
        },
    )

    assert response.status_code == 200
    assert response.json()["ui"]["app_icon"] == "/static/legacy/assets/icons/bubbles/bubble-03.png"


def test_agent_config_normalizes_legacy_split_model_keys(tmp_path: Path, monkeypatch: Any) -> None:
    monkeypatch.setenv("WECHAT_AI_AGENT_CONFIG_DIR", str(tmp_path / "agent_config"))
    monkeypatch.setenv("WECHAT_AI_ENV_PATH", str(tmp_path / ".env"))
    client = make_client()

    response = client.post(
        "/api/agent/config",
        json={
            "models": {
                "agent_provider": "deepseek",
                "agent_model": "deepseek-v4-pro",
                "pk_provider": "autocode",
                "pk_model": "pk-model",
            }
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["models"]["text_provider"] == "deepseek"
    assert payload["models"]["text_model"] == "deepseek-v4-pro"


def test_agent_run_and_chat_routes_map_validation_errors() -> None:
    client = make_client()

    assert client.post("/api/agent/run", json={"task": "冷淡趋势"}).json() == {
        "display": {"method": "run", "task": "冷淡趋势", "summary_id": "fixture"}
    }
    assert client.post("/api/agent/run", json={}).status_code == 400

    assert client.post("/api/agent/chat", json={"messages": [{"role": "user", "content": "总结"}]}).json() == {
        "display": {"method": "chat", "message_count": 1, "summary_id": "fixture"}
    }
    response = client.post("/api/agent/chat", json={"messages": "bad"})
    assert response.status_code == 400
    assert response.json()["detail"] == "messages must be a list"

    stream = client.post("/api/agent/chat-events", json={"messages": [{"role": "user", "content": "总结"}]})
    assert stream.status_code == 200
    lines = [line for line in stream.text.splitlines() if line.strip()]
    assert '"event": "agent.message.update"' in lines[0]
    assert '"method": "chat_events"' in lines[-1]

    error_stream = client.post("/api/agent/chat-events", json={"messages": "bad"})
    assert '"event": "error"' in error_stream.text
    assert "messages must be a list" in error_stream.text


def test_agent_run_history_routes_list_detail_and_delete() -> None:
    client = make_client()

    assert client.get("/api/agent/runs", params={"limit": 9}).json() == {
        "display": {"method": "list_runs", "limit": 9}
    }
    assert client.get("/api/agent/runs/run1").json() == {
        "display": {"method": "run_detail", "run_id": "run1"}
    }
    assert client.get("/api/agent/runs/missing").status_code == 404
    assert client.delete("/api/agent/runs/run1").json() == {"deleted": True, "run_id": "run1"}
    assert client.delete("/api/agent/runs/missing").status_code == 404


def test_agent_comic_page_retry_route_maps_service_errors() -> None:
    client = make_client()

    assert client.post(
        "/api/agent/artifacts/comic1/comic-pages/2/retry",
        json={"size": "1024x1024"},
    ).json() == {
        "display": {
            "method": "retry_comic_page",
            "artifact_id": "comic1",
            "page_no": 2,
            "size": "1024x1024",
        }
    }
    assert client.post("/api/agent/artifacts/missing/comic-pages/1/retry", json={}).status_code == 404
    response = client.post("/api/agent/artifacts/not_comic/comic-pages/1/retry", json={})
    assert response.status_code == 400
    assert response.json()["detail"] == "artifact is not a comic_book"


def test_agent_generated_image_file_route_maps_service_file(tmp_path: Path) -> None:
    image_path = tmp_path / "stub.png"
    image_path.write_bytes(b"png")
    client = make_client(StubImageGenerationService(image_path))

    response = client.get("/api/agent/images/stub.png")
    assert response.status_code == 200
    assert response.content == b"png"
    assert client.get("/api/agent/images/missing.png").status_code == 404
