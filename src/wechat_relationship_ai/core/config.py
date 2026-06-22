from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class RuntimeConfig:
    summary_path: Path
    search_index_path: Path
    vector_index_path: Path
    sessions_path: Path
    raw_data_path: Path
    transcripts_path: Path
    redaction_map_path: Path
    agent_run_dir: Path
    pk_dir: Path
    web_dir: Path

    @classmethod
    def from_env(cls) -> RuntimeConfig:
        from wechat_relationship_ai.webapi import api_deps

        return cls(
            summary_path=api_deps.get_summary_path(),
            search_index_path=api_deps.get_search_index_path(),
            vector_index_path=api_deps.get_vector_index_path(),
            sessions_path=api_deps.get_sessions_path(),
            raw_data_path=api_deps.get_raw_data_path(),
            transcripts_path=api_deps.get_transcripts_path(),
            redaction_map_path=api_deps.get_redaction_map_path(),
            agent_run_dir=api_deps.get_agent_run_dir(),
            pk_dir=api_deps.get_pk_session_dir(),
            web_dir=api_deps.WEB_DIR,
        )

    def private_paths(self) -> dict[str, Path]:
        return {
            "raw_data": self.raw_data_path,
            "transcripts": self.transcripts_path,
            "redaction_map": self.redaction_map_path,
        }
