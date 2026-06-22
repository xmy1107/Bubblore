from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from fastapi import HTTPException


class SearchIndexStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._mtime_ns: int | None = None
        self._index: dict[str, Any] | None = None

    def load(self) -> dict[str, Any]:
        if not self.path.exists():
            raise HTTPException(
                status_code=503,
                detail=f"search index not found: {self.path}",
            )
        stat = self.path.stat()
        if self._index is None or self._mtime_ns != stat.st_mtime_ns:
            payload = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(payload, dict):
                raise HTTPException(status_code=500, detail="search index must be a JSON object")
            self._index = payload
            self._mtime_ns = stat.st_mtime_ns
        return self._index


class VectorIndexStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._mtime_ns: int | None = None
        self._meta: dict[str, Any] | None = None
        self._chunks: list[dict[str, Any]] | None = None
        self._model_name: str | None = None
        self._model: Any = None

    def load(self) -> tuple[dict[str, Any], list[dict[str, Any]], str, Any]:
        if not self.path.exists():
            raise HTTPException(
                status_code=503,
                detail=f"vector index not found: {self.path}",
            )
        stat = self.path.stat()
        if self._meta is None or self._chunks is None or self._mtime_ns != stat.st_mtime_ns:
            from wechat_relationship_ai.rag.vector_rag import DEFAULT_MODEL_NAME, load_embedding_model, load_index

            meta, chunks = load_index(self.path)
            model_name = str(meta.get("embedding_model") or os.environ.get("WECHAT_AI_EMBEDDING_MODEL") or DEFAULT_MODEL_NAME)
            self._meta = meta
            self._chunks = chunks
            self._model_name = model_name
            self._model = load_embedding_model(model_name)
            self._mtime_ns = stat.st_mtime_ns
        return self._meta, self._chunks, self._model_name or "hashing", self._model
