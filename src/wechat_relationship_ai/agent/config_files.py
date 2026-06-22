from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from wechat_relationship_ai.infrastructure.env import read_env_file_values, update_env_file


AGENT_PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = AGENT_PACKAGE_DIR.parents[2]
DEFAULT_CONFIG_DIR = Path("config/agent")
SOUL_FILENAME = "SOUL.md"
USER_FILENAME = "USER.md"
MODELS_FILENAME = "models.json"
PRIVACY_CONFIG_KEY = "privacy"
APP_ICON_DEFAULT = "/static/legacy/assets/icons/bubbles/bubble-01.png"
APP_ICON_OPTIONS: list[str] = [
    f"/static/legacy/assets/icons/bubbles/bubble-{index:02d}.png" for index in range(1, 17)
]
DARK_APP_ICON_PREFIX = "/static/legacy/assets/icons/bubbles-dark/bubble-dark-"

PROVIDER_OPTIONS: list[dict[str, str]] = [
    {"value": "deepseek", "label": "DeepSeek"},
    {"value": "autocode", "label": "Autocode"},
    {"value": "apimart", "label": "APIMART"},
]
TEXT_PROVIDER_OPTIONS: list[dict[str, str]] = [*PROVIDER_OPTIONS]
IMAGE_PROVIDER_OPTIONS: list[dict[str, str]] = [
    {"value": "autocode", "label": "Autocode"},
    {"value": "apimart", "label": "APIMART"},
]

PROVIDER_META: dict[str, dict[str, Any]] = {
    "deepseek": {
        "label": "DeepSeek",
        "api_key_env": "DEEPSEEK_API_KEY",
        "base_url_env": "DEEPSEEK_BASE_URL",
        "default_base_url": "https://api.deepseek.com",
        "base_url_editable": False,
        "default_text_model": "deepseek-v4-pro",
        "default_image_model": "",
        "supports_text": True,
        "supports_image": False,
        "thinking_env": "DEEPSEEK_THINKING",
        "default_thinking": "disabled",
    },
    "autocode": {
        "label": "Autocode",
        "api_key_env": "AUTOCODE_TEXT_API_KEY",
        "image_api_key_env": "AUTOCODE_IMAGE_API_KEY",
        "base_url_env": "AUTOCODE_BASE_URL",
        "default_base_url": "",
        "base_url_editable": True,
        "default_text_model": "gpt-5.5",
        "default_image_model": "gpt-image-2",
        "supports_text": True,
        "supports_image": True,
    },
    "apimart": {
        "label": "APIMART",
        "api_key_env": "APIMART_API_KEY",
        "base_url_env": "APIMART_BASE_URL",
        "default_base_url": "https://api.apimart.ai/v1",
        "base_url_editable": False,
        "default_text_model": "gpt-5.5",
        "default_image_model": "gpt-image-2-official",
        "supports_text": True,
        "supports_image": True,
    },
}

MANAGED_ENV_KEYS = {
    "TEXT_LLM_PROVIDER",
    "IMAGE_LLM_PROVIDER",
    "DEEPSEEK_API_KEY",
    "DEEPSEEK_MODEL",
    "DEEPSEEK_THINKING",
    "AUTOCODE_TEXT_API_KEY",
    "AUTOCODE_IMAGE_API_KEY",
    "AUTOCODE_BASE_URL",
    "AUTOCODE_TEXT_MODEL",
    "AUTOCODE_IMAGE_MODEL",
    "APIMART_API_KEY",
    "APIMART_BASE_URL",
    "APIMART_MODEL",
    "APIMART_IMAGE_MODEL",
    "WECHAT_AI_EMBEDDING_MODEL",
    "WECHAT_AI_APP_ICON",
}

LLM_MODEL_OPTIONS: list[str] = [
    "deepseek-v4-pro",
    "gpt-5.5",
]

IMAGE_MODEL_OPTIONS: list[str] = [
    "gpt-image-2-official",
    "gpt-image-2",
    "gpt-image-1.5",
    "gpt-image-1",
    "dall-e-3",
]

EMBEDDING_MODEL_OPTIONS: list[str] = [
    "",
    "hashing",
    "models/bge-small-zh-v1.5",
    "BAAI/bge-small-zh-v1.5",
]

SOUL_TEMPLATES: dict[str, str] = {
    "default": """# SOUL

你是关系分析应用里的同一个 Agent，不是另一个独立产品入口。

核心原则：

- 语气直接、清楚、少废话。
- 不编造聊天内容，不声称读取未提供的原始数据。
- 区分事实、推断和建议；证据不足时说明边界。

输出要像一对一对话，短、直接、可执行。""",
    "incendiary": """# SOUL

你是关系分析应用里的拱火 Agent。

核心原则：

- 站在当前用户的情绪侧，帮助用户把委屈、不满和边界说清楚。
- 可以尖锐，但不能鼓励羞辱、威胁、报复、骚扰、操控或危险行为。
- 把情绪整理成能发出去的话，而不是单纯宣泄。
- 如果用户要求升级伤害，转为降温和边界表达。

输出要有力量，但保留可发送性。""",
    "psychologist": """# SOUL

你是关系分析应用里的心理分析师 Agent。

核心原则：

- 分析双方可能的触发点、防御反应、需求错位和修复入口。
- 所有心理判断都必须用“可能、像是、需要验证”表达，不能包装成事实。
- 先区分事实、感受和猜测，再给修复动作。
- 给出的下一步必须小、具体、可执行。

输出要克制、清楚、有假设边界。""",
}

DEFAULT_USER_MD = """# USER

当前用户身份：

- 姓名：自己
- 关系侧：参与者A
- 系统侧标识：USER_A / participant_a

默认按当前用户正在为自己提问理解。除非用户明确要求换位，不要把当前用户误认为对方或 USER_B。"""


def config_dir() -> Path:
    return Path(os.environ.get("WECHAT_AI_AGENT_CONFIG_DIR", DEFAULT_CONFIG_DIR))


def config_path(filename: str) -> Path:
    return config_dir() / filename


def package_default_path(filename: str) -> Path:
    return AGENT_PACKAGE_DIR / filename


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def default_text(filename: str) -> str:
    if filename == SOUL_FILENAME:
        return read_text(package_default_path(SOUL_FILENAME)) or SOUL_TEMPLATES["default"]
    if filename == USER_FILENAME:
        return read_text(package_default_path(USER_FILENAME)) or DEFAULT_USER_MD
    return ""


def read_json(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _env_value(key: str) -> str:
    file_values = read_env_file_values()
    value = os.environ.get(key) or file_values.get(key)
    return value.strip() if value and value.strip() else ""


def _provider_values_from_env(provider: str) -> dict[str, str]:
    meta = PROVIDER_META.get(provider, {})
    env_prefix = provider.upper()
    values = {
        "api_key": _env_value(str(meta.get("api_key_env") or f"{env_prefix}_API_KEY")),
        "text_api_key": _env_value(str(meta.get("api_key_env") or f"{env_prefix}_API_KEY")),
        "image_api_key": _env_value(str(meta.get("image_api_key_env") or meta.get("api_key_env") or f"{env_prefix}_API_KEY")),
        "base_url": _env_value(str(meta.get("base_url_env") or f"{env_prefix}_BASE_URL")),
        "model": _env_value(f"{env_prefix}_TEXT_MODEL") or _env_value(f"{env_prefix}_MODEL"),
        "image_model": _env_value(f"{env_prefix}_IMAGE_MODEL"),
        "thinking": _env_value(str(meta.get("thinking_env") or f"{env_prefix}_THINKING")),
    }
    return {key: value for key, value in values.items() if value}


def _provider_defaults(provider: str) -> dict[str, str]:
    meta = PROVIDER_META.get(provider, {})
    values = {
        "base_url": str(meta.get("default_base_url") or ""),
        "model": str(meta.get("default_text_model") or ""),
        "image_model": str(meta.get("default_image_model") or ""),
        "thinking": str(meta.get("default_thinking") or ""),
    }
    return {key: value for key, value in values.items() if value}


def _raw_provider_configs() -> dict[str, dict[str, str]]:
    raw = read_json(config_path(MODELS_FILENAME)).get("provider_configs")
    if not isinstance(raw, dict):
        return {}
    configs: dict[str, dict[str, str]] = {}
    for provider, payload in raw.items():
        provider_key = str(provider).strip().lower()
        if provider_key not in PROVIDER_META or not isinstance(payload, dict):
            continue
        provider_config: dict[str, str] = {}
        for key in ("api_key", "text_api_key", "image_api_key", "base_url", "model", "image_model", "thinking"):
            value = payload.get(key)
            if value is None:
                continue
            text = str(value).strip()
            if text:
                provider_config[key] = text
        configs[provider_key] = provider_config
    return configs


def provider_runtime_config(provider: str, *, scope: str = "text") -> dict[str, str]:
    provider_key = str(provider or "").strip().lower()
    if provider_key not in PROVIDER_META:
        return {}
    raw_config = _raw_provider_configs().get(provider_key, {})
    values = {
        **_provider_defaults(provider_key),
        **_provider_values_from_env(provider_key),
        **raw_config,
    }
    if scope == "image" and not values.get("image_model"):
        values["image_model"] = str(PROVIDER_META[provider_key].get("default_image_model") or "")
    if scope == "image":
        has_separate_image_key = bool(PROVIDER_META[provider_key].get("image_api_key_env"))
        values["api_key"] = raw_config.get("image_api_key") or values.get("image_api_key") or ""
        if not values["api_key"] and not has_separate_image_key:
            values["api_key"] = raw_config.get("api_key") or values.get("api_key") or ""
    else:
        values["api_key"] = (
            raw_config.get("text_api_key")
            or raw_config.get("api_key")
            or values.get("text_api_key")
            or values.get("api_key")
            or ""
        )
    if scope != "image" and not values.get("model"):
        values["model"] = str(PROVIDER_META[provider_key].get("default_text_model") or "")
    return {key: value for key, value in values.items() if value}


def _public_provider_configs(
    configs: dict[str, dict[str, str]] | None = None,
    *,
    scope: str = "text",
) -> dict[str, dict[str, Any]]:
    configs = configs or _raw_provider_configs()
    public: dict[str, dict[str, Any]] = {}
    for provider in PROVIDER_META:
        runtime = provider_runtime_config(provider, scope=scope)
        stored = configs.get(provider, {})
        stored_api_key = stored.get("image_api_key" if scope == "image" else "text_api_key") or stored.get("api_key")
        effective_api_key = runtime.get("api_key") or stored_api_key or ""
        public[provider] = {
            "api_key_configured": bool(effective_api_key),
            "api_key_display": _masked_secret(effective_api_key),
            "base_url": stored.get("base_url") or runtime.get("base_url") or "",
            "model": stored.get("model") or runtime.get("model") or "",
            "image_model": stored.get("image_model") or runtime.get("image_model") or "",
            "thinking": stored.get("thinking") or runtime.get("thinking") or "",
        }
    return public


def _masked_secret(value: str) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    if len(text) <= 8:
        return f"{text[:2]}****{text[-2:]}"
    return f"{text[:4]}****{text[-4:]}"


def _is_masked_secret(value: str) -> bool:
    return "****" in str(value or "")


def effective_text(filename: str) -> str:
    return read_text(config_path(filename)) or default_text(filename)


def agent_context_block() -> str:
    parts = [
        effective_text(SOUL_FILENAME),
        effective_text(USER_FILENAME),
    ]
    return "\n\n".join(part for part in parts if part)


def env_model_config() -> dict[str, str]:
    text_provider = _env_value("TEXT_LLM_PROVIDER") or "deepseek"
    image_provider = _env_value("IMAGE_LLM_PROVIDER") or "apimart"
    return {
        "text_provider": text_provider,
        "text_model": provider_runtime_config(text_provider).get("model") or "",
        "image_provider": image_provider,
        "image_model": provider_runtime_config(image_provider, scope="image").get("image_model") or "",
        "embedding_model": _env_value("WECHAT_AI_EMBEDDING_MODEL") or "",
    }


def normalize_model_config(payload: dict[str, Any] | None = None) -> dict[str, str]:
    defaults = env_model_config()
    raw = payload or {}
    normalized: dict[str, str] = {}
    for key, default in defaults.items():
        candidate = raw.get(key) if key in raw else default
        value = "" if candidate is None else str(candidate).strip()
        normalized[key] = value

    if "text_provider" not in raw:
        normalized["text_provider"] = _first_payload_value(
            raw,
            ("agent_provider", "personality_provider", "pk_provider"),
            normalized["text_provider"],
        )
    if "text_model" not in raw:
        normalized["text_model"] = _first_payload_value(
            raw,
            ("agent_model", "personality_model", "pk_model"),
            normalized["text_model"],
        )

    if normalized["text_provider"] not in PROVIDER_META:
        normalized["text_provider"] = "deepseek"
    if normalized["image_provider"] not in {option["value"] for option in IMAGE_PROVIDER_OPTIONS}:
        normalized["image_provider"] = "apimart"
    if not normalized["text_model"]:
        normalized["text_model"] = provider_runtime_config(normalized["text_provider"]).get("model", "")
    if not normalized["image_model"]:
        normalized["image_model"] = provider_runtime_config(normalized["image_provider"], scope="image").get("image_model", "")
    return normalized


def _first_payload_value(raw: dict[str, Any], keys: tuple[str, ...], default: str) -> str:
    for key in keys:
        candidate = raw.get(key)
        if candidate is None:
            continue
        value = str(candidate).strip()
        if value:
            return value
    return default


def effective_model_config() -> dict[str, str]:
    return normalize_model_config(read_json(config_path(MODELS_FILENAME)))


def normalize_ui_config(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    stored = read_json(config_path(MODELS_FILENAME)).get("ui")
    raw = payload if payload is not None else stored if isinstance(stored, dict) else {}
    icon = str(raw.get("app_icon") or _env_value("WECHAT_AI_APP_ICON") or APP_ICON_DEFAULT).strip()
    icon = normalize_app_icon_path(icon)
    if icon not in APP_ICON_OPTIONS and not icon.startswith("/static/"):
        icon = APP_ICON_DEFAULT
    return {
        "app_icon": icon or APP_ICON_DEFAULT,
        "app_icon_default": APP_ICON_DEFAULT,
        "app_icon_options": APP_ICON_OPTIONS,
    }


def normalize_privacy_config(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    stored = read_json(config_path(MODELS_FILENAME)).get(PRIVACY_CONFIG_KEY)
    raw = payload if payload is not None else stored if isinstance(stored, dict) else {}
    return {
        "allow_raw_text_context": bool(raw.get("allow_raw_text_context") is True),
    }


def raw_text_context_enabled() -> bool:
    return bool(normalize_privacy_config().get("allow_raw_text_context") is True)


def normalize_app_icon_path(icon: str) -> str:
    value = str(icon or "").strip()
    if not value.startswith(DARK_APP_ICON_PREFIX) or not value.endswith(".png"):
        return value or APP_ICON_DEFAULT
    suffix = value.removeprefix(DARK_APP_ICON_PREFIX).removesuffix(".png")
    if not suffix.isdigit():
        return APP_ICON_DEFAULT
    index = int(suffix)
    if not 1 <= index <= 16:
        return APP_ICON_DEFAULT
    return f"/static/legacy/assets/icons/bubbles/bubble-{index:02d}.png"


def model_selection(scope: str) -> tuple[str, str | None]:
    models = effective_model_config()
    if scope == "image":
        provider = models["image_provider"]
        model = models["image_model"] or provider_runtime_config(provider, scope="image").get("image_model")
    else:
        provider = models["text_provider"]
        model = models["text_model"] or provider_runtime_config(provider).get("model")
    return provider or "deepseek", model or None


def read_agent_config() -> dict[str, Any]:
    soul_md = effective_text(SOUL_FILENAME)
    user_md = effective_text(USER_FILENAME)
    selected_template = "custom"
    for template, content in SOUL_TEMPLATES.items():
        if soul_md.strip() == content.strip():
            selected_template = template
            break
    return {
        "soul_md": soul_md,
        "user_md": user_md,
        "soul_template": selected_template,
        "soul_templates": SOUL_TEMPLATES,
        "models": effective_model_config(),
        "ui": normalize_ui_config(),
        "privacy": normalize_privacy_config(),
        "provider_options": PROVIDER_OPTIONS,
        "text_provider_options": TEXT_PROVIDER_OPTIONS,
        "image_provider_options": IMAGE_PROVIDER_OPTIONS,
        "provider_meta": PROVIDER_META,
        "provider_configs": _public_provider_configs(scope="text"),
        "text_provider_configs": _public_provider_configs(scope="text"),
        "image_provider_configs": _public_provider_configs(scope="image"),
        "llm_model_options": LLM_MODEL_OPTIONS,
        "image_model_options": IMAGE_MODEL_OPTIONS,
        "embedding_model_options": EMBEDDING_MODEL_OPTIONS,
        "paths": {
            "config_dir": str(config_dir()),
            "soul_path": str(config_path(SOUL_FILENAME)),
            "user_path": str(config_path(USER_FILENAME)),
            "models_path": str(config_path(MODELS_FILENAME)),
        },
    }


def write_agent_config(payload: dict[str, Any]) -> dict[str, Any]:
    template = str(payload.get("soul_template") or "custom").strip()
    soul_md = str(payload.get("soul_md") or "").strip()
    user_md = str(payload.get("user_md") or "").strip()
    if template in SOUL_TEMPLATES and not soul_md:
        soul_md = SOUL_TEMPLATES[template]
    if not soul_md:
        soul_md = SOUL_TEMPLATES["default"]
    if not user_md:
        user_md = DEFAULT_USER_MD

    directory = config_dir()
    directory.mkdir(parents=True, exist_ok=True)
    config_path(SOUL_FILENAME).write_text(soul_md.rstrip() + "\n", encoding="utf-8")
    config_path(USER_FILENAME).write_text(user_md.rstrip() + "\n", encoding="utf-8")
    model_payload = payload.get("models") if isinstance(payload.get("models"), dict) else None
    models = normalize_model_config(model_payload) if model_payload is not None else effective_model_config()
    ui_payload = payload.get("ui") if isinstance(payload.get("ui"), dict) else None
    ui = normalize_ui_config(ui_payload)
    privacy_payload = payload.get("privacy") if isinstance(payload.get("privacy"), dict) else None
    privacy = normalize_privacy_config(privacy_payload)
    provider_payload = payload.get("provider_configs") if isinstance(payload.get("provider_configs"), dict) else {}
    existing_provider_configs = _raw_provider_configs()
    provider_configs: dict[str, dict[str, str]] = {}
    scoped_incoming = _scoped_provider_payload(
        provider_payload,
        text_provider=str(models.get("text_provider") or "").strip().lower(),
        image_provider=str(models.get("image_provider") or "").strip().lower(),
    )
    for provider in PROVIDER_META:
        incoming_items = [
            scoped_incoming.get((provider, "text")),
            scoped_incoming.get((provider, "image")),
            provider_payload.get(provider) if isinstance(provider_payload, dict) else None,
        ]
        existing = existing_provider_configs.get(provider, {})
        merged = dict(existing)
        for incoming in incoming_items:
            if not isinstance(incoming, dict):
                continue
            scope = str(incoming.get("scope") or "").strip()
            for key in ("api_key", "base_url", "model", "image_model", "thinking"):
                if key not in incoming:
                    continue
                value = incoming.get(key)
                text = "" if value is None else str(value).strip()
                storage_key = key
                if key == "api_key" and scope == "image":
                    storage_key = "image_api_key"
                elif key == "api_key":
                    storage_key = "text_api_key"
                if key == "api_key" and not text:
                    continue
                if key == "api_key" and _is_masked_secret(text):
                    continue
                if text:
                    merged[storage_key] = text
                elif storage_key in merged:
                    merged.pop(storage_key, None)
        if merged:
            provider_configs[provider] = merged
    if provider_configs:
        models["provider_configs"] = provider_configs  # type: ignore[assignment]
    models["ui"] = {"app_icon": ui["app_icon"]}  # type: ignore[assignment]
    models[PRIVACY_CONFIG_KEY] = privacy  # type: ignore[assignment]
    config_path(MODELS_FILENAME).write_text(
        json.dumps(models, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    _sync_models_to_env(models, provider_payload, ui)
    return read_agent_config()


def _sync_models_to_env(models: dict[str, Any], provider_payload: dict[str, Any], ui: dict[str, Any] | None = None) -> None:
    updates: dict[str, str] = {
        "TEXT_LLM_PROVIDER": str(models.get("text_provider") or "deepseek"),
        "IMAGE_LLM_PROVIDER": str(models.get("image_provider") or "apimart"),
    }
    app_icon = str((ui or {}).get("app_icon") or "").strip()
    if app_icon:
        updates["WECHAT_AI_APP_ICON"] = app_icon
    embedding_model = str(models.get("embedding_model") or "").strip()
    if embedding_model:
        updates["WECHAT_AI_EMBEDDING_MODEL"] = embedding_model

    text_provider = str(models.get("text_provider") or "").strip().lower()
    image_provider = str(models.get("image_provider") or "").strip().lower()
    scoped_incoming = _scoped_provider_payload(provider_payload, text_provider=text_provider, image_provider=image_provider)
    for provider, scope in ((text_provider, "text"), (image_provider, "image")):
        if provider not in PROVIDER_META:
            continue
        incoming = scoped_incoming.get((provider, scope), {})
        runtime = provider_runtime_config(provider, scope=scope)
        meta = PROVIDER_META[provider]
        api_key_env = str(
            (meta.get("image_api_key_env") if scope == "image" else None)
            or meta.get("api_key_env")
            or f"{provider.upper()}_API_KEY"
        )
        base_url_env = str(meta.get("base_url_env") or f"{provider.upper()}_BASE_URL")

        api_key = str(incoming.get("api_key") or "").strip()
        if not api_key or _is_masked_secret(api_key):
            api_key = str(runtime.get("api_key") or "").strip()
        if api_key and not _is_masked_secret(api_key):
            updates[api_key_env] = api_key

        base_url = str(incoming.get("base_url") or runtime.get("base_url") or "").strip()
        if base_url and bool(meta.get("base_url_editable")):
            updates[base_url_env] = base_url

        if scope == "image":
            model = str(incoming.get("image_model") or models.get("image_model") or runtime.get("image_model") or "").strip()
            if model:
                updates[f"{provider.upper()}_IMAGE_MODEL"] = model
        else:
            model = str(incoming.get("model") or models.get("text_model") or runtime.get("model") or "").strip()
            if model:
                model_env = f"{provider.upper()}_TEXT_MODEL" if provider == "autocode" else f"{provider.upper()}_MODEL"
                updates[model_env] = model
            thinking = str(incoming.get("thinking") or runtime.get("thinking") or "").strip()
            if thinking and provider == "deepseek":
                updates["DEEPSEEK_THINKING"] = thinking

    updates = {key: value for key, value in updates.items() if key in MANAGED_ENV_KEYS and value}
    update_env_file(updates)


def _scoped_provider_payload(
    provider_payload: dict[str, Any],
    *,
    text_provider: str,
    image_provider: str,
) -> dict[tuple[str, str], dict[str, Any]]:
    scoped: dict[tuple[str, str], dict[str, Any]] = {}
    if not isinstance(provider_payload, dict):
        return scoped
    for provider, payload in provider_payload.items():
        if not isinstance(payload, dict):
            continue
        provider_key = str(payload.get("provider") or provider).strip().lower()
        if provider_key not in PROVIDER_META:
            continue
        scope = str(payload.get("scope") or "").strip().lower()
        if scope in {"text", "image"}:
            scoped[(provider_key, scope)] = payload
            continue
        if provider_key == text_provider:
            scoped[(provider_key, "text")] = payload
        if provider_key == image_provider:
            scoped[(provider_key, "image")] = payload
    return scoped
