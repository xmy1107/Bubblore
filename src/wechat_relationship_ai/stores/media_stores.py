from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from wechat_relationship_ai.services.media_service import extract_raw_media_metadata
from wechat_relationship_ai.ingestion.voice_transcripts import load_voice_transcripts, voice_filename_basename


class RawMediaStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._mtime_ns: int | None = None
        self._metadata: dict[str, dict[str, Any]] | None = None

    def load(self) -> dict[str, dict[str, Any]]:
        if not self.path.exists():
            self._metadata = {}
            self._mtime_ns = None
            return {}
        stat = self.path.stat()
        if self._metadata is None or self._mtime_ns != stat.st_mtime_ns:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            raw_messages = payload.get("messages") if isinstance(payload, dict) else []
            metadata_by_id: dict[str, dict[str, Any]] = {}
            if isinstance(raw_messages, list):
                for item in raw_messages:
                    if not isinstance(item, dict):
                        continue
                    local_id = item.get("localId")
                    if local_id is None:
                        continue
                    metadata = extract_raw_media_metadata(item)
                    if metadata:
                        metadata_by_id[str(local_id)] = metadata
            self._metadata = metadata_by_id
            self._mtime_ns = stat.st_mtime_ns
        return self._metadata


class VoiceTranscriptStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._mtime_ns: int | None = None
        self._metadata: dict[str, dict[str, str]] | None = None

    def load(self) -> dict[str, dict[str, str]]:
        if not self.path.exists():
            self._metadata = {}
            self._mtime_ns = None
            return {}
        stat = self.path.stat()
        if self._metadata is None or self._mtime_ns != stat.st_mtime_ns:
            transcripts = load_voice_transcripts(self.path, missing_ok=True)
            self._metadata = {
                str(local_id): {
                    "transcript_text": transcript.text,
                    "media_path": voice_filename_basename(transcript.filename),
                    "media_name": voice_filename_basename(transcript.filename),
                }
                for local_id, transcript in transcripts.items()
            }
            self._mtime_ns = stat.st_mtime_ns
        return self._metadata
