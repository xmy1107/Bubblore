from __future__ import annotations

import base64
import json
import os
import re
import time
from pathlib import Path
from typing import Any
from urllib import error, request

from wechat_relationship_ai.agent.config_files import model_selection
from wechat_relationship_ai.infrastructure.env import load_env_file
from wechat_relationship_ai.infrastructure.llm_client import LLMClientError, OpenAICompatibleClient


DEFAULT_GENERATED_IMAGE_DIR = Path("tmp/generated_images")
DEFAULT_APIMART_BASE_URL = "https://api.apimart.ai/v1"
DEFAULT_APIMART_IMAGE_MODEL = "gpt-image-2-official"
DEFAULT_APIMART_IMAGE_RESOLUTION = "2k"
DEFAULT_APIMART_IMAGE_MODERATION = "low"
DEFAULT_IMAGE_TIMEOUT_SECONDS = 150.0
DEFAULT_IMAGE_FALLBACK_TIMEOUT_SECONDS = 240.0
DEFAULT_IMAGE_DOWNLOAD_TIMEOUT_SECONDS = 20.0
IMAGE_SIZE_PATTERN = re.compile(r"^\d{2,5}x\d{2,5}$")
APIMART_SIZE_PATTERN = re.compile(r"^(auto|\d{1,2}:\d{1,2}|\d{2,5}x\d{2,5})$", re.IGNORECASE)
APIMART_RESOLUTIONS = {"1k", "2k", "4k"}
APIMART_MODERATIONS = {"auto", "low"}
APIMART_QUALITIES = {"auto", "low", "medium", "high"}
APIMART_OUTPUT_FORMATS = {"png", "jpeg", "webp"}
APIMART_TERMINAL_SUCCESS = {"completed", "succeeded", "success"}
APIMART_TERMINAL_FAILURE = {"failed", "failure", "error", "cancelled", "canceled"}
APIMART_OPENAI_SIZE_TO_RATIO = {
    "1024x1024": "1:1",
    "1792x1024": "16:9",
    "1024x1792": "9:16",
}


class ImageGenerationService:
    def __init__(
        self,
        *,
        output_dir: Path | None = None,
        raw_output_dir: Path | None = None,
        legacy_output_dirs: list[Path] | None = None,
    ) -> None:
        self.output_dir = Path(
            output_dir
            or os.environ.get("WECHAT_AI_GENERATED_IMAGE_DIR")
            or DEFAULT_GENERATED_IMAGE_DIR
        )
        self.raw_output_dir = Path(
            raw_output_dir
            or os.environ.get("WECHAT_AI_IMAGE_RAW_OUTPUT_DIR")
            or self.output_dir / "_raw"
        )
        self.legacy_output_dirs = (
            [Path(item) for item in legacy_output_dirs]
            if legacy_output_dirs is not None
            else self._legacy_output_dirs_from_env()
        )

    def generate(self, payload: dict[str, Any]) -> dict[str, Any]:
        prompt = str(payload.get("prompt") or payload.get("task") or "").strip()
        if not prompt:
            raise ValueError("prompt is required")
        provider, config_model = model_selection("image")
        selected_provider = str(payload.get("provider") or provider or "auto")
        selected_model = str(payload.get("model") or config_model or "").strip() or None
        request_id = str(payload.get("request_id") or f"image_{int(time.time())}")

        if self._should_use_apimart_first(selected_provider):
            return self._generate_with_apimart(
                payload,
                prompt=prompt,
                request_id=request_id,
                configured_model=selected_model,
            )

        try:
            return self._generate_openai_compatible(
                payload,
                prompt=prompt,
                request_id=request_id,
                selected_provider=selected_provider,
                selected_model=selected_model,
            )
        except LLMClientError as exc:
            if (
                selected_provider.strip().lower() != "apimart"
                and self._apimart_api_key()
            ):
                try:
                    fallback_payload = {
                        **payload,
                        "timeout_seconds": self._timeout_seconds(
                            payload,
                            "WECHAT_AI_IMAGE_FALLBACK_TIMEOUT_SECONDS",
                            "APIMART_IMAGE_FALLBACK_TIMEOUT_SECONDS",
                            default=DEFAULT_IMAGE_FALLBACK_TIMEOUT_SECONDS,
                            payload_key="fallback_timeout_seconds",
                        ),
                    }
                    result = self._generate_with_apimart(
                        fallback_payload,
                        prompt=prompt,
                        request_id=request_id,
                        configured_model=selected_model,
                    )
                except LLMClientError as fallback_exc:
                    primary_error = self._short_error(exc)
                    fallback_error = self._short_error(fallback_exc)
                    raise LLMClientError(
                        f"{selected_provider} image generation failed: {primary_error}; "
                        f"apimart fallback failed: {fallback_error}"
                    ) from fallback_exc
                result["fallback_from_provider"] = selected_provider
                result["fallback_reason"] = self._short_error(exc)
                return result
            raise

    def _generate_openai_compatible(
        self,
        payload: dict[str, Any],
        *,
        prompt: str,
        request_id: str,
        selected_provider: str,
        selected_model: str | None,
    ) -> dict[str, Any]:
        size = self._normalize_size(payload.get("size"))
        timeout_seconds = self._timeout_seconds(
            payload,
            "WECHAT_AI_IMAGE_TIMEOUT_SECONDS",
            "AUTOCODE_IMAGE_TIMEOUT_SECONDS",
            "IMAGE_TIMEOUT_SECONDS",
            default=DEFAULT_IMAGE_TIMEOUT_SECONDS,
        )
        client = OpenAICompatibleClient(
            provider=selected_provider,
            model=selected_model,
            raw_output_dir=self.raw_output_dir,
            timeout_seconds=timeout_seconds,
            max_retries=int(payload.get("max_retries") or 1),
            temperature=0.2,
            scope="image",
        )
        response = client.generate_image(
            prompt=prompt,
            size=size,
            n=1,
            response_format="url",
            request_id=request_id,
        )
        data = response.get("data")
        if not isinstance(data, list) or not data:
            raise LLMClientError(f"{client.provider_config.display_name} image response missing data")

        image_path, source = self._persist_first_image(data[0], request_id=request_id, payload=payload)
        return {
            "provider": client.provider,
            "model": client.model,
            "prompt": prompt,
            "size": size,
            "image_path": str(image_path),
            "image_url": f"/api/agent/images/{image_path.name}",
            "source": source,
            "response_id": response.get("id"),
            "created": response.get("created"),
        }

    def _generate_with_apimart(
        self,
        payload: dict[str, Any],
        *,
        prompt: str,
        request_id: str,
        configured_model: str | None,
    ) -> dict[str, Any]:
        api_key = self._apimart_api_key()
        if not api_key:
            raise LLMClientError("APIMART_API_KEY is not set")

        model = self._apimart_model(payload.get("model"), configured_model)
        size = self._normalize_apimart_size(payload.get("size"))
        resolution = self._normalize_apimart_resolution(payload.get("resolution"))
        moderation = self._normalize_apimart_moderation(payload.get("moderation"))
        quality = self._normalize_apimart_quality(payload.get("quality"))
        output_format = self._normalize_apimart_output_format(payload.get("output_format"))
        timeout_seconds = self._timeout_seconds(
            payload,
            "WECHAT_AI_IMAGE_TIMEOUT_SECONDS",
            "APIMART_IMAGE_TIMEOUT_SECONDS",
            "IMAGE_TIMEOUT_SECONDS",
            default=DEFAULT_IMAGE_TIMEOUT_SECONDS,
        )
        poll_interval_seconds = float(
            payload.get("poll_interval_seconds")
            or os.environ.get("APIMART_IMAGE_POLL_INTERVAL_SECONDS")
            or 4
        )
        initial_poll_delay_seconds = float(
            payload.get("initial_poll_delay_seconds")
            or os.environ.get("APIMART_IMAGE_INITIAL_POLL_DELAY_SECONDS")
            or 10
        )

        request_payload: dict[str, Any] = {
            "model": model,
            "prompt": prompt,
            "size": size,
            "resolution": resolution,
            "moderation": moderation,
            "quality": quality,
            "n": int(payload.get("n") or 1),
        }
        if output_format:
            request_payload["output_format"] = output_format
        if payload.get("output_compression") is not None:
            request_payload["output_compression"] = int(payload["output_compression"])
        if payload.get("image_urls"):
            request_payload["image_urls"] = payload["image_urls"]
        if payload.get("mask_url"):
            request_payload["mask_url"] = payload["mask_url"]

        submit_response = self._apimart_post_json(
            self._apimart_image_generations_url(),
            request_payload,
            api_key=api_key,
            timeout_seconds=timeout_seconds,
        )
        task_id = self._extract_apimart_task_id(submit_response)
        self._write_apimart_raw(
            request_id,
            "submit",
            {
                "request_id": request_id,
                "provider": "apimart",
                "model": model,
                "size": size,
                "resolution": resolution,
                "moderation": moderation,
                "task_id": task_id,
                "response_code": submit_response.get("code"),
            },
        )

        task_response = self._poll_apimart_task(
            task_id,
            api_key=api_key,
            timeout_seconds=timeout_seconds,
            poll_interval_seconds=poll_interval_seconds,
            initial_poll_delay_seconds=initial_poll_delay_seconds,
        )
        task_data = self._apimart_response_data(task_response)
        image_url = self._extract_apimart_image_url(task_data)
        image_path: Path | None
        try:
            image_path, source = self._persist_first_image({"url": image_url}, request_id=request_id, payload=payload)
            public_image_url = f"/api/agent/images/{image_path.name}"
        except LLMClientError as exc:
            image_path = None
            source = "apimart_result_url"
            public_image_url = image_url
            download_error = self._short_error(exc)
        else:
            download_error = None
        self._write_apimart_raw(
            request_id,
            "task",
            {
                "request_id": request_id,
                "provider": "apimart",
                "model": model,
                "task_id": task_id,
                "status": task_data.get("status"),
                "progress": task_data.get("progress"),
                "actual_time": task_data.get("actual_time"),
                "cost": task_data.get("cost"),
            },
        )
        return {
            "provider": "apimart",
            "model": model,
            "prompt": prompt,
            "size": size,
            "resolution": resolution,
            "moderation": moderation,
            "quality": quality,
            "image_path": str(image_path) if image_path else None,
            "image_url": public_image_url,
            "remote_image_url": image_url,
            "source": f"apimart_task_{source}",
            "response_id": task_id,
            "task_id": task_id,
            "created": None,
            "download_error": download_error,
        }

    def file_path(self, filename: str) -> Path | None:
        safe_name = Path(filename).name
        if safe_name != filename:
            return None
        for root in self._image_lookup_roots():
            path = (root / safe_name).resolve()
            resolved_root = root.resolve()
            if resolved_root not in path.parents and path != resolved_root:
                continue
            if path.exists() and path.is_file():
                return path
        return None

    def _image_lookup_roots(self) -> list[Path]:
        roots: list[Path] = []
        seen: set[Path] = set()
        for root in [self.output_dir, *self.legacy_output_dirs, DEFAULT_GENERATED_IMAGE_DIR]:
            resolved = Path(root).resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            roots.append(Path(root))
        return roots

    def _legacy_output_dirs_from_env(self) -> list[Path]:
        raw = os.environ.get("WECHAT_AI_GENERATED_IMAGE_LEGACY_DIRS") or ""
        return [Path(item.strip()) for item in raw.split(os.pathsep) if item.strip()]

    def _normalize_size(self, value: Any) -> str:
        size = str(value or os.environ.get("IMAGE_SIZE") or "1024x1024").strip()
        if not IMAGE_SIZE_PATTERN.match(size):
            raise ValueError("size must look like 1024x1024")
        return size

    def _should_use_apimart_first(self, provider: str) -> bool:
        normalized_provider = provider.strip().lower()
        return normalized_provider == "apimart"

    def _apimart_api_key(self) -> str | None:
        load_env_file()
        from wechat_relationship_ai.agent.config_files import provider_runtime_config

        value = provider_runtime_config("apimart", scope="image").get("api_key") or os.environ.get("APIMART_API_KEY")
        return value.strip() if value and value.strip() else None

    def _apimart_model(self, payload_model: Any, configured_model: str | None) -> str:
        from wechat_relationship_ai.agent.config_files import provider_runtime_config

        model = str(
            os.environ.get("APIMART_IMAGE_MODEL")
            or payload_model
            or configured_model
            or provider_runtime_config("apimart", scope="image").get("image_model")
            or ""
        ).strip()
        if not model or model in {"dall-e-3", "gpt-image-2", "gpt-image-1.5", "gpt-image-1"}:
            return DEFAULT_APIMART_IMAGE_MODEL
        if not model.endswith("-official"):
            return DEFAULT_APIMART_IMAGE_MODEL
        return model

    def _normalize_apimart_size(self, value: Any) -> str:
        raw = str(value or os.environ.get("APIMART_IMAGE_SIZE") or "1:1").strip().lower()
        size = APIMART_OPENAI_SIZE_TO_RATIO.get(raw, raw)
        if not APIMART_SIZE_PATTERN.match(size):
            raise ValueError("APIMART size must look like 1:1, 16:9, auto, or 2048x2048")
        return size

    def _normalize_apimart_resolution(self, value: Any) -> str:
        resolution = str(value or os.environ.get("APIMART_IMAGE_RESOLUTION") or DEFAULT_APIMART_IMAGE_RESOLUTION).strip().lower()
        if resolution not in APIMART_RESOLUTIONS:
            raise ValueError("APIMART resolution must be one of 1k, 2k, 4k")
        return resolution

    def _normalize_apimart_moderation(self, value: Any) -> str:
        moderation = str(value or os.environ.get("APIMART_IMAGE_MODERATION") or DEFAULT_APIMART_IMAGE_MODERATION).strip().lower()
        if moderation not in APIMART_MODERATIONS:
            raise ValueError("APIMART moderation must be auto or low")
        return moderation

    def _normalize_apimart_quality(self, value: Any) -> str:
        quality = str(value or os.environ.get("APIMART_IMAGE_QUALITY") or "auto").strip().lower()
        if quality not in APIMART_QUALITIES:
            raise ValueError("APIMART quality must be auto, low, medium, or high")
        return quality

    def _normalize_apimart_output_format(self, value: Any) -> str | None:
        output_format = str(value or os.environ.get("APIMART_IMAGE_OUTPUT_FORMAT") or "").strip().lower()
        if not output_format:
            return None
        if output_format not in APIMART_OUTPUT_FORMATS:
            raise ValueError("APIMART output_format must be png, jpeg, or webp")
        return output_format

    def _apimart_base_url(self) -> str:
        load_env_file()
        from wechat_relationship_ai.agent.config_files import provider_runtime_config

        base_url = (
            provider_runtime_config("apimart", scope="image").get("base_url")
            or os.environ.get("APIMART_BASE_URL")
            or DEFAULT_APIMART_BASE_URL
        ).strip().rstrip("/")
        if base_url.endswith("/images/generations"):
            return base_url.rsplit("/images/generations", 1)[0]
        if base_url.endswith("/tasks"):
            return base_url.rsplit("/tasks", 1)[0]
        if not base_url.endswith("/v1"):
            base_url = f"{base_url}/v1"
        return base_url

    def _apimart_image_generations_url(self) -> str:
        return f"{self._apimart_base_url()}/images/generations"

    def _apimart_task_url(self, task_id: str) -> str:
        return f"{self._apimart_base_url()}/tasks/{task_id}"

    def _apimart_post_json(
        self,
        url: str,
        payload: dict[str, Any],
        *,
        api_key: str,
        timeout_seconds: float,
    ) -> dict[str, Any]:
        return self._apimart_request_json(
            url,
            method="POST",
            api_key=api_key,
            timeout_seconds=timeout_seconds,
            payload=payload,
        )

    def _apimart_get_json(self, url: str, *, api_key: str, timeout_seconds: float) -> dict[str, Any]:
        return self._apimart_request_json(
            url,
            method="GET",
            api_key=api_key,
            timeout_seconds=timeout_seconds,
        )

    def _apimart_request_json(
        self,
        url: str,
        *,
        method: str,
        api_key: str,
        timeout_seconds: float,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
        http_request = request.Request(
            url,
            data=body,
            method=method,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
        )
        try:
            with request.urlopen(http_request, timeout=timeout_seconds) as response:
                response_body = response.read().decode("utf-8")
        except error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise LLMClientError(f"APIMART HTTP {exc.code}: {detail}") from exc
        except (error.URLError, TimeoutError, OSError) as exc:
            raise LLMClientError(f"APIMART connection failed: {exc}") from exc

        try:
            response_json = json.loads(response_body)
        except json.JSONDecodeError as exc:
            raise LLMClientError(f"APIMART returned non-JSON response: {response_body[:500]}") from exc
        if not isinstance(response_json, dict):
            raise LLMClientError("APIMART returned non-object response")
        return response_json

    def _extract_apimart_task_id(self, response: dict[str, Any]) -> str:
        data = response.get("data")
        item: Any
        if isinstance(data, list) and data:
            item = data[0]
        elif isinstance(data, dict):
            item = data
        else:
            item = response
        if not isinstance(item, dict):
            raise LLMClientError("APIMART image response missing task data")
        task_id = item.get("task_id") or item.get("id")
        if not isinstance(task_id, str) or not task_id.strip():
            raise LLMClientError(f"APIMART image response missing task_id: {self._short_payload(response)}")
        return task_id.strip()

    def _poll_apimart_task(
        self,
        task_id: str,
        *,
        api_key: str,
        timeout_seconds: float,
        poll_interval_seconds: float,
        initial_poll_delay_seconds: float,
    ) -> dict[str, Any]:
        deadline = time.monotonic() + timeout_seconds
        if initial_poll_delay_seconds > 0:
            time.sleep(min(initial_poll_delay_seconds, max(0.0, deadline - time.monotonic())))

        last_response: dict[str, Any] | None = None
        while time.monotonic() < deadline:
            last_response = self._apimart_get_json(
                self._apimart_task_url(task_id),
                api_key=api_key,
                timeout_seconds=min(30.0, max(1.0, deadline - time.monotonic())),
            )
            data = self._apimart_response_data(last_response)
            status = str(data.get("status") or "").strip().lower()
            if status in APIMART_TERMINAL_SUCCESS:
                return last_response
            if status in APIMART_TERMINAL_FAILURE:
                detail = data.get("error") or data.get("message") or data.get("reason") or status
                raise LLMClientError(f"APIMART task {task_id} failed: {self._short_payload(detail)}")
            time.sleep(min(poll_interval_seconds, max(0.0, deadline - time.monotonic())))

        suffix = f"; last response: {self._short_payload(last_response)}" if last_response else ""
        raise LLMClientError(f"APIMART task {task_id} timed out after {timeout_seconds:.0f}s{suffix}")

    def _apimart_response_data(self, response: dict[str, Any]) -> dict[str, Any]:
        data = response.get("data")
        if isinstance(data, dict):
            return data
        if isinstance(data, list) and data and isinstance(data[0], dict):
            return data[0]
        if "status" in response or "result" in response:
            return response
        raise LLMClientError(f"APIMART response missing data: {self._short_payload(response)}")

    def _extract_apimart_image_url(self, task_data: dict[str, Any]) -> str:
        result = task_data.get("result")
        if not isinstance(result, dict):
            raise LLMClientError(f"APIMART task result missing result: {self._short_payload(task_data)}")
        images = result.get("images")
        if not isinstance(images, list) or not images:
            raise LLMClientError(f"APIMART task result missing images: {self._short_payload(task_data)}")
        first_image = images[0]
        if not isinstance(first_image, dict):
            raise LLMClientError("APIMART task image item must be an object")
        urls = first_image.get("url")
        image_url: Any
        if isinstance(urls, list) and urls:
            image_url = urls[0]
        else:
            image_url = urls
        if not isinstance(image_url, str) or not image_url.strip():
            raise LLMClientError(f"APIMART task image missing url: {self._short_payload(task_data)}")
        return image_url.strip()

    def _write_apimart_raw(self, request_id: str, suffix: str, record: dict[str, Any]) -> None:
        if not self.raw_output_dir:
            return
        self.raw_output_dir.mkdir(parents=True, exist_ok=True)
        safe_id = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in request_id)
        path = self.raw_output_dir / f"{safe_id}.apimart_{suffix}.json"
        path.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")

    def _short_payload(self, payload: Any) -> str:
        try:
            text = json.dumps(payload, ensure_ascii=False)
        except TypeError:
            text = str(payload)
        return text[:500]

    def _short_error(self, exc: Exception) -> str:
        text = str(exc)
        text = re.sub(r"Bearer\s+[A-Za-z0-9._~+/=-]+", "Bearer [REDACTED]", text)
        return text[:500]

    def _is_timeout_error(self, exc: Exception) -> bool:
        text = str(exc).lower()
        return "timeout" in text or "timed out" in text

    def _timeout_seconds(
        self,
        payload: dict[str, Any],
        *env_names: str,
        default: float,
        payload_key: str = "timeout_seconds",
    ) -> float:
        value: Any = payload.get(payload_key)
        if value is None or value == "":
            value = next((os.environ.get(name) for name in env_names if os.environ.get(name)), None)
        try:
            seconds = float(value) if value is not None and value != "" else float(default)
        except (TypeError, ValueError):
            seconds = float(default)
        return max(1.0, min(seconds, 300.0))

    def _download_timeout_seconds(self, payload: dict[str, Any]) -> float:
        value: Any = payload.get("download_timeout_seconds")
        if value is None or value == "":
            value = (
                os.environ.get("WECHAT_AI_IMAGE_DOWNLOAD_TIMEOUT_SECONDS")
                or os.environ.get("IMAGE_DOWNLOAD_TIMEOUT_SECONDS")
            )
        try:
            seconds = float(value) if value is not None and value != "" else DEFAULT_IMAGE_DOWNLOAD_TIMEOUT_SECONDS
        except (TypeError, ValueError):
            seconds = DEFAULT_IMAGE_DOWNLOAD_TIMEOUT_SECONDS
        return max(1.0, min(seconds, 120.0))

    def _persist_first_image(self, item: Any, *, request_id: str, payload: dict[str, Any]) -> tuple[Path, str]:
        if not isinstance(item, dict):
            raise LLMClientError("image response data item must be an object")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        safe_id = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in request_id)[:80] or "image"

        b64_json = item.get("b64_json")
        if isinstance(b64_json, str) and b64_json.strip():
            image_bytes = base64.b64decode(b64_json)
            path = self._unique_path(f"{safe_id}.png")
            path.write_bytes(image_bytes)
            return path, "b64_json"

        image_url = item.get("url")
        if isinstance(image_url, str) and image_url.strip():
            path = self._unique_path(f"{safe_id}.png")
            self._download_image(image_url, path, timeout_seconds=self._download_timeout_seconds(payload))
            return path, "url"

        raise LLMClientError("image response data item missing b64_json or url")

    def _unique_path(self, filename: str) -> Path:
        path = self.output_dir / filename
        if not path.exists():
            return path
        stem = path.stem
        suffix = path.suffix or ".png"
        for index in range(2, 1000):
            candidate = self.output_dir / f"{stem}-{index}{suffix}"
            if not candidate.exists():
                return candidate
        raise LLMClientError("could not allocate generated image filename")

    def _download_image(self, image_url: str, output_path: Path, *, timeout_seconds: float) -> None:
        http_request = request.Request(
            image_url,
            headers={
                "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                "(KHTML, like Gecko) Chrome/125.0 Safari/537.36",
            },
        )
        try:
            with request.urlopen(http_request, timeout=timeout_seconds) as response:
                output_path.write_bytes(response.read())
        except (error.URLError, TimeoutError, OSError) as exc:
            raise LLMClientError(f"failed to download generated image: {exc}") from exc
