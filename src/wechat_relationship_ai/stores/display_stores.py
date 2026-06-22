from __future__ import annotations

from pathlib import Path

from wechat_relationship_ai.privacy.display import load_redaction_forward_map, load_redaction_reverse_map


class DisplayMapStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._mtime_ns: int | None = None
        self._reverse_map: dict[str, str] | None = None

    def load(self) -> dict[str, str]:
        if not self.path.exists():
            self._reverse_map = {}
            self._mtime_ns = None
            return {}
        stat = self.path.stat()
        if self._reverse_map is None or self._mtime_ns != stat.st_mtime_ns:
            self._reverse_map = load_redaction_reverse_map(self.path)
            self._mtime_ns = stat.st_mtime_ns
        return self._reverse_map


class StorageMapStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._mtime_ns: int | None = None
        self._forward_map: dict[str, str] | None = None

    def load(self) -> dict[str, str]:
        if not self.path.exists():
            self._forward_map = {}
            self._mtime_ns = None
            return {}
        stat = self.path.stat()
        if self._forward_map is None or self._mtime_ns != stat.st_mtime_ns:
            self._forward_map = load_redaction_forward_map(self.path)
            self._mtime_ns = stat.st_mtime_ns
        return self._forward_map
