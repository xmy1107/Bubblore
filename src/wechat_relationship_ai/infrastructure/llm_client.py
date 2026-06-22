from __future__ import annotations

import json
import os
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib import error, request

from pydantic import BaseModel, ValidationError

from wechat_relationship_ai.infrastructure.env import load_env_file


class LLMClientError(RuntimeError):
    """Raised when the cloud model call fails or returns invalid output."""


@dataclass(frozen=True)
class ProviderConfig:
    env_prefix: str
    display_name: str
    default_model: str
    default_base_url: str | None
    supports_thinking: bool = False


PROVIDER_CONFIGS: dict[str, ProviderConfig] = {
    "deepseek": ProviderConfig(
        env_prefix="DEEPSEEK",
        display_name="DeepSeek",
        default_model="deepseek-v4-pro",
        default_base_url="https://api.deepseek.com",
        supports_thinking=True,
    ),
    "autocode": ProviderConfig(
        env_prefix="AUTOCODE",
        display_name="Autocode",
        default_model="gpt-5.5",
        default_base_url=None,
    ),
    "apimart": ProviderConfig(
        env_prefix="APIMART",
        display_name="APIMART",
        default_model="gpt-5.5",
        default_base_url="https://api.apimart.ai/v1",
    ),
}


def _first_env(*keys: str) -> str | None:
    for key in keys:
        value = os.environ.get(key)
        if value:
            return value
    return None


def _looks_like_real_base_url(value: str | None) -> bool:
    if not value:
        return False
    lowered = value.lower()
    if not lowered.startswith(("http://", "https://")):
        return False
    placeholder_markers = ["your-", "example", "你的", "中转站域名"]
    if any(marker in lowered for marker in placeholder_markers):
        return False
    try:
        value.encode("ascii")
    except UnicodeEncodeError:
        return False
    return True


def _configured_provider_value(provider: str, key: str, *, scope: str = "text") -> str | None:
    try:
        from wechat_relationship_ai.agent.config_files import provider_runtime_config
    except Exception:
        return None
    value = provider_runtime_config(provider, scope=scope).get(key)
    return value or None


def _provider_api_key(provider: str, *, scope: str = "text") -> str | None:
    config = PROVIDER_CONFIGS[provider]
    configured = _configured_provider_value(provider, "api_key", scope=scope)
    if configured:
        return configured
    if provider == "autocode" and scope == "image":
        return _first_env("AUTOCODE_IMAGE_API_KEY")
    if provider == "autocode":
        return _first_env("AUTOCODE_TEXT_API_KEY")
    return _first_env(f"{config.env_prefix}_API_KEY")


def _autocode_base_url() -> str | None:
    configured = _configured_provider_value("autocode", "base_url")
    return configured or _first_env("AUTOCODE_BASE_URL", "LLM_BASE_URL")


def _autocode_ready() -> bool:
    key = _provider_api_key("autocode")
    base_url = _autocode_base_url()
    return bool(key and _looks_like_real_base_url(base_url))


def resolve_provider(provider: str | None = None) -> str:
    load_env_file()
    env_provider = os.environ.get("TEXT_LLM_PROVIDER")
    selected = (provider or env_provider or "deepseek").strip().lower()
    if selected == "auto":
        return "autocode" if _autocode_ready() else "deepseek"
    if selected not in PROVIDER_CONFIGS:
        choices = ", ".join([*PROVIDER_CONFIGS, "auto"])
        raise LLMClientError(f"Unsupported LLM provider {selected!r}; expected one of: {choices}")
    if provider is None and selected == "deepseek" and not _provider_api_key("deepseek"):
        if _autocode_ready():
            return "autocode"
    return selected


class OpenAICompatibleClient:
    """Small OpenAI-compatible JSON client for chat completions."""

    def __init__(
        self,
        *,
        provider: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        timeout_seconds: float = 120.0,
        max_retries: int = 3,
        retry_delay_seconds: float = 2.0,
        temperature: float = 0.2,
        thinking: str | None = None,
        raw_output_dir: str | Path | None = None,
        scope: str = "text",
    ) -> None:
        load_env_file()
        self.scope = scope
        self.provider = resolve_provider(provider)
        self.provider_config = PROVIDER_CONFIGS[self.provider]
        env_prefix = self.provider_config.env_prefix

        self.api_key = api_key or _provider_api_key(self.provider, scope=self.scope)
        if not self.api_key:
            if self.provider == "autocode" and self.scope == "image":
                raise LLMClientError("AUTOCODE_IMAGE_API_KEY is not set")
            if self.provider == "autocode":
                raise LLMClientError("AUTOCODE_TEXT_API_KEY is not set")
            raise LLMClientError(f"{env_prefix}_API_KEY is not set")

        model_candidates = [f"{env_prefix}_TEXT_MODEL", f"{env_prefix}_MODEL"]
        configured_model_key = "image_model" if self.scope == "image" else "model"
        configured_model = _configured_provider_value(self.provider, configured_model_key, scope=self.scope)
        self.model = model or configured_model or _first_env(*model_candidates) or self.provider_config.default_model
        base_candidates = [f"{env_prefix}_BASE_URL", "LLM_BASE_URL"]
        configured_base_url = _configured_provider_value(self.provider, "base_url", scope=self.scope)
        selected_base_url = (
            base_url
            or configured_base_url
            or _first_env(*base_candidates)
            or self.provider_config.default_base_url
        )
        if not selected_base_url:
            raise LLMClientError(f"{env_prefix}_BASE_URL is not set")
        self.base_url = self._normalize_base_url(selected_base_url).rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.max_retries = max_retries
        self.retry_delay_seconds = retry_delay_seconds
        self.temperature = temperature
        self.thinking = thinking or _configured_provider_value(self.provider, "thinking", scope=self.scope) or os.environ.get(f"{env_prefix}_THINKING")
        if self.provider_config.supports_thinking and self.thinking is None:
            self.thinking = "disabled"
        self.raw_output_dir = Path(raw_output_dir) if raw_output_dir else None
        if self.raw_output_dir:
            self.raw_output_dir.mkdir(parents=True, exist_ok=True)

    def _normalize_base_url(self, value: str) -> str:
        normalized = value.rstrip("/")
        if (
            self.provider == "autocode"
            and not normalized.endswith("/v1")
            and not normalized.endswith("/chat/completions")
            and not normalized.endswith("/images/generations")
        ):
            return f"{normalized}/v1"
        return normalized

    def complete_json(
        self,
        *,
        system_prompt: str,
        user_content: str | list[dict[str, Any]],
        response_model: type[BaseModel],
        request_id: str,
        response_adapter: Callable[[Any], Any] | None = None,
        max_tokens: int | None = None,
    ) -> BaseModel:
        if isinstance(user_content, str):
            user_message_content: str | list[dict[str, Any]] = f"{user_content}\n\nReturn a valid json object only."
        else:
            user_message_content = [*user_content, {"type": "text", "text": "Return a valid json object only."}]
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message_content},
            ],
            "temperature": self.temperature,
            "response_format": {"type": "json_object"},
        }
        if self.provider_config.supports_thinking and self.thinking:
            payload["thinking"] = {"type": self.thinking}
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens

        last_error: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                response_json = self._post_chat_completions(payload)
                content = self._extract_content(response_json)
                self._write_raw_response(request_id, attempt, content, response_json)
                parsed_json = json.loads(content)
                if response_adapter is not None:
                    parsed_json = response_adapter(parsed_json)
                return response_model.model_validate(parsed_json)
            except (LLMClientError, ValidationError, json.JSONDecodeError, error.URLError) as exc:
                last_error = exc
                if attempt == self.max_retries:
                    break
                time.sleep(self.retry_delay_seconds * attempt)

        raise LLMClientError(
            f"{self.provider_config.display_name} JSON completion failed after {self.max_retries} attempts: {last_error}"
        )

    def _post_chat_completions(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self._post_json(self._chat_completions_url(), payload)

    def _post_json(self, url: str, payload: dict[str, Any]) -> dict[str, Any]:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        http_request = request.Request(
            url,
            data=body,
            method="POST",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )

        try:
            with request.urlopen(http_request, timeout=self.timeout_seconds) as response:
                response_body = response.read().decode("utf-8")
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise LLMClientError(f"{self.provider_config.display_name} HTTP {exc.code}: {detail}") from exc
        except (error.URLError, TimeoutError, OSError) as exc:
            raise LLMClientError(f"{self.provider_config.display_name} connection failed: {exc}") from exc

        try:
            return json.loads(response_body)
        except json.JSONDecodeError as exc:
            raise LLMClientError(
                f"{self.provider_config.display_name} returned non-JSON response: {response_body[:500]}"
            ) from exc

    def _chat_completions_url(self) -> str:
        if self.base_url.endswith("/chat/completions"):
            return self.base_url
        if self.base_url.endswith("/images/generations"):
            return f"{self.base_url.rsplit('/images/generations', 1)[0]}/chat/completions"
        return f"{self.base_url}/chat/completions"

    def _image_generations_url(self) -> str:
        if self.base_url.endswith("/images/generations"):
            return self.base_url
        if self.base_url.endswith("/chat/completions"):
            return f"{self.base_url.rsplit('/chat/completions', 1)[0]}/images/generations"
        return f"{self.base_url}/images/generations"

    def _extract_content(self, response_json: dict[str, Any]) -> str:
        try:
            content = response_json["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMClientError(
                f"{self.provider_config.display_name} response missing choices[0].message.content: {response_json}"
            ) from exc
        if not isinstance(content, str) or not content.strip():
            raise LLMClientError(f"{self.provider_config.display_name} response content is empty")
        return content

    def chat_completion(
        self,
        messages: list[dict[str, Any]],
        *,
        tools: list[dict[str, Any]] | None = None,
        tool_choice: str = "auto",
        request_id: str = "chat_completion",
        max_tokens: int | None = None,
    ) -> dict[str, Any]:
        """Make a chat completion request with optional tool/function calling.

        Args:
            messages: List of message objects with 'role' and 'content'
            tools: Optional list of tool definitions (OpenAI function format)
            tool_choice: How to choose tools ("auto", "none", or specific tool)
            request_id: Identifier for logging/debugging
            max_tokens: Maximum tokens to generate

        Returns:
            Complete response JSON including any tool_calls

        Raises:
            LLMClientError: If the request fails
        """
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
        }

        if max_tokens:
            payload["max_tokens"] = max_tokens

        # Add tools if provided
        if tools:
            payload["tools"] = tools
            if tool_choice != "auto":
                payload["tool_choice"] = tool_choice

        # Add thinking parameter if supported
        if self.provider_config.supports_thinking and self.thinking:
            payload["thinking"] = {"type": self.thinking}

        url = self._chat_completions_url()
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        for attempt in range(1, self.max_retries + 1):
            try:
                req = request.Request(
                    url,
                    data=json.dumps(payload).encode("utf-8"),
                    headers=headers,
                    method="POST",
                )

                with request.urlopen(req, timeout=self.timeout_seconds) as response:
                    response_body = response.read().decode("utf-8")

                response_json = json.loads(response_body)

                # Write raw response for debugging
                if self.raw_output_dir:
                    safe_id = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in request_id)
                    path = self.raw_output_dir / f"{safe_id}.attempt_{attempt}.json"
                    record = {
                        "request_id": request_id,
                        "attempt": attempt,
                        "provider": self.provider,
                        "model": self.model,
                        "messages": self._redacted_for_log(messages),
                        "tools": tools,
                        "response": response_json,
                        "usage": response_json.get("usage"),
                    }
                    path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")

                return response_json

            except error.HTTPError as exc:
                error_body = exc.read().decode("utf-8", errors="replace")
                if attempt < self.max_retries:
                    time.sleep(self.retry_delay_seconds * attempt)
                    continue
                raise LLMClientError(
                    f"{self.provider_config.display_name} HTTP {exc.code}: {error_body}"
                ) from exc

            except (error.URLError, TimeoutError) as exc:
                if attempt < self.max_retries:
                    time.sleep(self.retry_delay_seconds * attempt)
                    continue
                raise LLMClientError(
                    f"{self.provider_config.display_name} connection failed: {exc}"
                ) from exc

            except json.JSONDecodeError as exc:
                raise LLMClientError(
                    f"{self.provider_config.display_name} returned non-JSON response"
                ) from exc

        raise LLMClientError(f"{self.provider_config.display_name} max retries exceeded")

    def _redacted_for_log(self, value: Any) -> Any:
        if isinstance(value, list):
            return [self._redacted_for_log(item) for item in value]
        if isinstance(value, dict):
            redacted: dict[str, Any] = {}
            for key, item in value.items():
                if key in {"data_url", "url"} and isinstance(item, str) and item.startswith("data:image/"):
                    redacted[key] = "[image data_url omitted]"
                else:
                    redacted[key] = self._redacted_for_log(item)
            return redacted
        return value

    def generate_image(
        self,
        *,
        prompt: str,
        size: str = "1024x1024",
        n: int = 1,
        response_format: str | None = "b64_json",
        request_id: str = "image_generation",
    ) -> dict[str, Any]:
        """Make an OpenAI-compatible image generation request."""
        payload: dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "n": n,
            "size": size,
        }
        if response_format:
            payload["response_format"] = response_format

        try:
            response_json = self._post_json(self._image_generations_url(), payload)
        except LLMClientError as exc:
            if response_format and "response_format" in str(exc):
                payload.pop("response_format", None)
                response_json = self._post_json(self._image_generations_url(), payload)
            else:
                raise

        if self.raw_output_dir:
            safe_id = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in request_id)
            path = self.raw_output_dir / f"{safe_id}.image.json"
            record = {
                "request_id": request_id,
                "provider": self.provider,
                "model": self.model,
                "size": size,
                "response_id": response_json.get("id"),
                "created": response_json.get("created"),
                "data_count": len(response_json.get("data") or []),
            }
            path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
        return response_json

    def _write_raw_response(
        self,
        request_id: str,
        attempt: int,
        content: str,
        response_json: dict[str, Any],
    ) -> None:
        if not self.raw_output_dir:
            return
        safe_id = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in request_id)
        path = self.raw_output_dir / f"{safe_id}.attempt_{attempt}.json"
        record = {
            "request_id": request_id,
            "attempt": attempt,
            "provider": self.provider,
            "model": self.model,
            "content": content,
            "usage": response_json.get("usage"),
            "response_id": response_json.get("id"),
        }
        path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")


class DeepSeekClient(OpenAICompatibleClient):
    """Backward-compatible client name; defaults to DeepSeek, with config fallback handled centrally."""
