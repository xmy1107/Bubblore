from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from wechat_relationship_ai.domain.relationship_profile import load_relationship_profile
from wechat_relationship_ai.services.object_paths import object_path


def display_names() -> dict[str, str]:
    profile = load_relationship_profile()
    return {
        "USER_A": profile.participant_a_label,
        "USER_B": profile.participant_b_label,
    }


def storage_name_aliases() -> dict[str, str]:
    profile = load_relationship_profile()
    return {
        profile.participant_a_label: "USER_A",
        profile.participant_b_label: "USER_B",
        profile.participant_a_role: "USER_A",
        profile.participant_b_role: "USER_B",
        "朋友A": "USER_A",
        "朋友B": "USER_B",
        "男方": "USER_A",
        "女方": "USER_B",
        "自己": "USER_A",
        "对方": "USER_B",
        "参与者A": "USER_A",
        "参与者B": "USER_B",
    }


def load_redaction_reverse_map(path: str | Path | None = None) -> dict[str, str]:
    mapping_path = Path(path or os.environ.get("WECHAT_AI_REDACTION_MAP_PATH") or object_path("redaction_map", "data/private/redaction_map.json"))
    if not mapping_path.exists():
        return {}
    data = json.loads(mapping_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return {}
    return {str(placeholder): str(raw) for raw, placeholder in data.items()}


def load_redaction_forward_map(path: str | Path | None = None) -> dict[str, str]:
    mapping_path = Path(path or os.environ.get("WECHAT_AI_REDACTION_MAP_PATH") or object_path("redaction_map", "data/private/redaction_map.json"))
    if not mapping_path.exists():
        return {}
    data = json.loads(mapping_path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return {}
    return {str(raw): str(placeholder) for raw, placeholder in data.items()}


def display_text(value: str, reverse_map: dict[str, str] | None = None) -> str:
    output = value
    replacements = {
        **(reverse_map or {}),
        **display_names(),
    }
    for placeholder, raw in sorted(replacements.items(), key=lambda item: len(item[0]), reverse=True):
        if placeholder:
            output = output.replace(placeholder, raw)
    return output


def storage_text(value: str, forward_map: dict[str, str] | None = None) -> str:
    output = value
    replacements = {
        **storage_name_aliases(),
        **(forward_map or {}),
    }
    for raw, placeholder in sorted(replacements.items(), key=lambda item: len(item[0]), reverse=True):
        if raw:
            output = output.replace(raw, placeholder)
    return output


def display_payload(value: Any, reverse_map: dict[str, str] | None = None) -> Any:
    if isinstance(value, str):
        return display_text(value, reverse_map)
    if isinstance(value, list):
        return [display_payload(item, reverse_map) for item in value]
    if isinstance(value, dict):
        return {key: display_payload(item, reverse_map) for key, item in value.items()}
    return value
