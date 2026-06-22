from __future__ import annotations

import os
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any


PathProvider = Callable[[], Path]
ProfileProvider = Callable[[dict[str, Any] | None], dict[str, Any]]


def path_info(path: Path) -> dict[str, Any]:
    exists = path.exists()
    stat = path.stat() if exists else None
    return {
        "path": str(path),
        "exists": exists,
        "size_bytes": stat.st_size if stat else None,
        "modified_at": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds") if stat else None,
    }


def default_pk_dir() -> Path:
    from wechat_relationship_ai.services.object_paths import object_path

    return object_path("pk_sessions", "data/derived/pk_sessions")


class SummaryService:
    def __init__(
        self,
        *,
        summary_path: PathProvider,
        search_index_path: PathProvider,
        vector_index_path: PathProvider,
        sessions_path: PathProvider,
        transcripts_path: PathProvider,
        redaction_map_path: PathProvider,
        agent_run_dir: PathProvider,
        relationship_profile: ProfileProvider,
        pk_dir: PathProvider | None = None,
    ) -> None:
        self._summary_path = summary_path
        self._search_index_path = search_index_path
        self._vector_index_path = vector_index_path
        self._sessions_path = sessions_path
        self._transcripts_path = transcripts_path
        self._redaction_map_path = redaction_map_path
        self._agent_run_dir = agent_run_dir
        self._relationship_profile = relationship_profile
        self._pk_dir = pk_dir or (lambda: Path(os.environ.get("WECHAT_AI_PK_DIR") or default_pk_dir()))

    def health(self) -> dict[str, Any]:
        summary_path = self._summary_path()
        search_index_path = self._search_index_path()
        agent_run_dir = self._agent_run_dir()
        from wechat_relationship_ai.agent.config_files import effective_model_config

        models = effective_model_config()
        return {
            "status": "ok",
            "summary_path": str(summary_path),
            "summary_exists": summary_path.exists(),
            "search_index_path": str(search_index_path),
            "search_index_exists": search_index_path.exists(),
            "vector_index_path": str(self._vector_index_path()),
            "vector_index_exists": self._vector_index_path().exists(),
            "sessions_path": str(self._sessions_path()),
            "sessions_exists": self._sessions_path().exists(),
            "transcripts_path": str(self._transcripts_path()),
            "transcripts_exists": self._transcripts_path().exists(),
            "redaction_map_exists": self._redaction_map_path().exists(),
            "relationship_profile": self._relationship_profile(None),
            "agent_run_dir": str(agent_run_dir),
            "agent_run_dir_exists": agent_run_dir.exists(),
            "text_provider": models["text_provider"],
            "image_provider": models["image_provider"],
        }

    def system_status(self, summary: dict[str, Any]) -> dict[str, Any]:
        agent_run_dir = self._agent_run_dir()
        pk_dir = self._pk_dir()
        agent_runs = len(list(agent_run_dir.glob("*.json"))) if agent_run_dir.exists() else 0
        pk_sessions = len(list(pk_dir.glob("*.json"))) if pk_dir.exists() else 0
        from wechat_relationship_ai.agent.config_files import effective_model_config

        models = effective_model_config()
        return {
            "status": "ok",
            "summary": {
                "relationship_profile": self._relationship_profile(summary),
                "session_count": summary.get("session_count", 0),
                "merged_events": summary.get("merged_lowfreq_events_count", summary.get("lowfreq_findings_count", 0)),
                "fast_batches": summary.get("fast_batches", 0),
            },
            "files": {
                "summary": path_info(self._summary_path()),
                "search_index": path_info(self._search_index_path()),
                "vector_index": path_info(self._vector_index_path()),
                "sessions": path_info(self._sessions_path()),
                "transcripts": path_info(self._transcripts_path()),
                "redaction_map": path_info(self._redaction_map_path()),
            },
            "models": {
                "text_provider": models["text_provider"],
                "text_model": models["text_model"],
                "image_provider": models["image_provider"],
                "image_model": models["image_model"],
                "embedding_model": models["embedding_model"] or "index default",
            },
            "relationship_profile": self._relationship_profile(summary),
            "runs": {
                "agent_run_dir": str(agent_run_dir),
                "agent_runs": agent_runs,
                "pk_dir": str(pk_dir),
                "pk_sessions": pk_sessions,
            },
        }

    def summary_overview(self, summary: dict[str, Any]) -> dict[str, Any]:
        return {
            "relationship_profile": self._relationship_profile(summary),
            "session_count": summary.get("session_count", 0),
            "fast_batches": summary.get("fast_batches", 0),
            "lowfreq_findings_count": summary.get("lowfreq_findings_count", 0),
            "merged_lowfreq_events_count": summary.get(
                "merged_lowfreq_events_count",
                summary.get("lowfreq_findings_count", 0),
            ),
            "average_scores": summary.get("average_scores", {}),
            "flag_counts": summary.get("flag_counts", {}),
            "finding_counts": summary.get("merged_finding_counts") or summary.get("finding_counts", {}),
            "resolution_counts": summary.get("merged_resolution_counts") or summary.get("resolution_counts", {}),
        }
