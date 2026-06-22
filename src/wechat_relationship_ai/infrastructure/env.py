from __future__ import annotations

import os
from pathlib import Path


def env_file_path(path: str | Path | None = None) -> Path:
    return Path(path or os.environ.get("WECHAT_AI_ENV_PATH") or ".env")


def read_env_file_values(path: str | Path | None = None) -> dict[str, str]:
    env_path = env_file_path(path)
    if not env_path.exists():
        return {}

    values: dict[str, str] = {}
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key:
            values[key] = value.strip().strip("'\"")
    return values


def load_env_file(path: str | Path | None = None) -> None:
    env_path = env_file_path(path)
    if not env_path.exists():
        return

    for key, value in read_env_file_values(env_path).items():
        if key and key not in os.environ:
            os.environ[key] = value


def update_env_file(updates: dict[str, str], path: str | Path | None = None) -> None:
    env_path = env_file_path(path)
    lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    pending = dict(updates)
    updated_lines: list[str] = []

    for raw_line in lines:
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            updated_lines.append(raw_line)
            continue
        key, _value = stripped.split("=", 1)
        key = key.strip()
        if key in pending:
            value = pending.pop(key)
            updated_lines.append(f"{key}={value}")
            os.environ[key] = value
        else:
            updated_lines.append(raw_line)

    for key, value in pending.items():
        updated_lines.append(f"{key}={value}")
        os.environ[key] = value

    env_path.parent.mkdir(parents=True, exist_ok=True)
    env_path.write_text("\n".join(updated_lines).rstrip() + "\n", encoding="utf-8")
