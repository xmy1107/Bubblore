from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import HTTPException


class SummaryStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._mtime_ns: int | None = None
        self._summary: dict[str, Any] | None = None

    def load(self) -> dict[str, Any]:
        if not self.path.exists():
            raise HTTPException(
                status_code=503,
                detail=f"analysis summary not found: {self.path}",
            )
        stat = self.path.stat()
        if self._summary is None or self._mtime_ns != stat.st_mtime_ns:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(payload, dict):
                raise HTTPException(status_code=500, detail="analysis summary must be a JSON object")
            self._summary = payload
            self._mtime_ns = stat.st_mtime_ns
        return self._summary
