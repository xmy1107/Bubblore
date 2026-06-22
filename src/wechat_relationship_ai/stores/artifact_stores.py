from __future__ import annotations

import json
import os
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

import fcntl

from wechat_relationship_ai.domain.schemas import AgentArtifact
from wechat_relationship_ai.stores.display_stores import DisplayMapStore, StorageMapStore
from wechat_relationship_ai.stores.index_stores import SearchIndexStore, VectorIndexStore
from wechat_relationship_ai.stores.media_stores import RawMediaStore, VoiceTranscriptStore
from wechat_relationship_ai.stores.session_store import SessionMessageStore
from wechat_relationship_ai.stores.summary_store import SummaryStore


DEFAULT_AGENT_ARTIFACT_DIR = Path("data/derived/agent_artifacts")


def default_agent_artifact_dir() -> Path:
    from wechat_relationship_ai.services.object_paths import object_path

    return object_path("agent_artifacts", DEFAULT_AGENT_ARTIFACT_DIR)


@contextmanager
def file_lock(path: Path):
    lock_path = path.with_suffix(path.suffix + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as temp_file:
            json.dump(payload, temp_file, ensure_ascii=False, indent=2)
            temp_file.write("\n")
        Path(temp_name).replace(path)
    except Exception:
        Path(temp_name).unlink(missing_ok=True)
        raise


def safe_artifact_id(artifact_id: str) -> str:
    return "".join(char for char in str(artifact_id) if char.isalnum() or char in {"_", "-"})


class AgentArtifactStore:
    """Persist Agent artifact manifests for workspace rendering and recovery."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = Path(path or os.environ.get("WECHAT_AI_AGENT_ARTIFACT_DIR") or default_agent_artifact_dir())

    def create(
        self,
        artifact: dict[str, Any],
        *,
        run_id: str | None = None,
        tool_name: str | None = None,
        artifact_id: str | None = None,
    ) -> dict[str, Any]:
        now = datetime.now().isoformat(timespec="seconds")
        raw_id = artifact_id or artifact.get("artifact_id") or f"artifact_{uuid.uuid4().hex[:12]}"
        safe_id = safe_artifact_id(str(raw_id)) or f"artifact_{uuid.uuid4().hex[:12]}"
        payload = {
            **artifact,
            "artifact_id": safe_id,
            "run_id": artifact.get("run_id") or run_id,
            "tool_name": artifact.get("tool_name") or tool_name,
            "created_at": artifact.get("created_at") or now,
            "updated_at": now,
        }
        model = AgentArtifact.model_validate(payload)
        dumped = model.model_dump(mode="json", exclude_none=True)
        path = self._path_for(safe_id)
        with file_lock(path):
            atomic_write_json(path, dumped)
        return dumped

    def read(self, artifact_id: str) -> dict[str, Any]:
        safe_id = safe_artifact_id(artifact_id)
        if not safe_id or safe_id != artifact_id:
            raise FileNotFoundError(artifact_id)
        path = self._path_for(safe_id)
        if not path.exists():
            raise FileNotFoundError(artifact_id)
        payload = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError(f"artifact manifest must be a JSON object: {path}")
        return AgentArtifact.model_validate(payload).model_dump(mode="json", exclude_none=True)

    def list(self, *, run_id: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        records: list[dict[str, Any]] = []
        for path in sorted(self.path.glob("*.json"), key=lambda item: item.stat().st_mtime_ns, reverse=True):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                record = AgentArtifact.model_validate(payload).model_dump(mode="json", exclude_none=True)
            except Exception:
                continue
            if run_id is not None and record.get("run_id") != run_id:
                continue
            records.append(record)
            if len(records) >= limit:
                break
        return records

    def update_status(
        self,
        artifact_id: str,
        *,
        status: str,
        error: str | None = None,
    ) -> dict[str, Any]:
        payload = self.read(artifact_id)
        payload["status"] = status
        payload["updated_at"] = datetime.now().isoformat(timespec="seconds")
        if error is not None:
            payload["error"] = error
        model = AgentArtifact.model_validate(payload)
        dumped = model.model_dump(mode="json", exclude_none=True)
        path = self._path_for(str(dumped["artifact_id"]))
        with file_lock(path):
            atomic_write_json(path, dumped)
        return dumped

    def update(self, artifact_id: str, artifact: dict[str, Any]) -> dict[str, Any]:
        safe_id = safe_artifact_id(artifact_id)
        if not safe_id or safe_id != artifact_id:
            raise FileNotFoundError(artifact_id)
        path = self._path_for(safe_id)
        with file_lock(path):
            if not path.exists():
                raise FileNotFoundError(artifact_id)
            existing = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(existing, dict):
                raise ValueError(f"artifact manifest must be a JSON object: {path}")
            payload = {
                **existing,
                **artifact,
                "artifact_id": safe_id,
                "created_at": existing.get("created_at"),
                "updated_at": datetime.now().isoformat(timespec="seconds"),
            }
            model = AgentArtifact.model_validate(payload)
            dumped = model.model_dump(mode="json", exclude_none=True)
            atomic_write_json(path, dumped)
        return dumped

    def delete(self, artifact_id: str) -> bool:
        safe_id = safe_artifact_id(artifact_id)
        if not safe_id or safe_id != artifact_id:
            return False
        path = self._path_for(safe_id)
        with file_lock(path):
            if not path.exists():
                return False
            path.unlink()
        return True

    def _path_for(self, artifact_id: str) -> Path:
        return self.path / f"{artifact_id}.json"


__all__ = [
    "AgentArtifactStore",
    "DisplayMapStore",
    "RawMediaStore",
    "SearchIndexStore",
    "SessionMessageStore",
    "StorageMapStore",
    "SummaryStore",
    "VectorIndexStore",
    "VoiceTranscriptStore",
]
