from __future__ import annotations

from pathlib import Path


def object_path(attr: str, fallback: str | Path) -> Path:
    from wechat_relationship_ai.infrastructure.env import load_env_file
    from wechat_relationship_ai.services.object_workspace_service import current_object_paths

    load_env_file()
    paths = current_object_paths()
    if paths is None:
        return Path(fallback)
    return Path(getattr(paths, attr))


def object_derived_path(relative: str, fallback: str | Path) -> Path:
    from wechat_relationship_ai.infrastructure.env import load_env_file
    from wechat_relationship_ai.services.object_workspace_service import current_object_paths

    load_env_file()
    paths = current_object_paths()
    if paths is None:
        return Path(fallback)
    return paths.derived_dir / relative
