from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import HTTPException


class SessionMessageStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._mtime_ns: int | None = None
        self._sessions: dict[int, dict[str, Any]] | None = None

    def load(self) -> dict[int, dict[str, Any]]:
        if not self.path.exists():
            return {}
        stat = self.path.stat()
        if self._sessions is None or self._mtime_ns != stat.st_mtime_ns:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(payload, list):
                raise HTTPException(status_code=500, detail="sessions file must be a JSON list")
            sessions: dict[int, dict[str, Any]] = {}
            for item in payload:
                if not isinstance(item, dict):
                    continue
                try:
                    session_id = int(item.get("session_id"))
                except (TypeError, ValueError):
                    continue
                sessions[session_id] = item
            self._sessions = sessions
            self._mtime_ns = stat.st_mtime_ns
        return self._sessions
