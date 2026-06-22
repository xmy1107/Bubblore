from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from wechat_relationship_ai.services.object_paths import object_path


PathProvider = Callable[[], Path | str]
RawTextContextLoader = Callable[[list[dict[str, Any]]], tuple[list[dict[str, Any]], dict[str, Any]]]


class RawTextContextService:
    """Attach authorized local raw text snippets to RAG results."""

    def __init__(
        self,
        *,
        sessions_path: Path | str | PathProvider | None = None,
        max_messages_per_result: int = 16,
        max_chars_per_result: int = 2400,
    ) -> None:
        self._sessions_path = sessions_path or (lambda: object_path("sessions", "data/derived/sessions.json"))
        self._max_messages_per_result = max(1, max_messages_per_result)
        self._max_chars_per_result = max(200, max_chars_per_result)
        self._cache_key: tuple[Path, float, int] | None = None
        self._cache_sessions: dict[str, dict[str, Any]] = {}

    def enrich_results(self, results: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        sessions, source_state = self._load_sessions()
        if not sessions:
            return list(results), {
                "raw_text_context_authorized": True,
                "raw_text_context_count": 0,
                "raw_text_context_source": source_state,
            }

        enriched_results: list[dict[str, Any]] = []
        context_count = 0
        message_count = 0
        for item in results:
            if not isinstance(item, dict):
                enriched_results.append(item)
                continue
            context = self._context_for_result(item, sessions)
            if not context["text"]:
                enriched_results.append(item)
                continue
            enriched = dict(item)
            metadata = dict(enriched.get("metadata") or {})
            metadata["raw_text_context"] = True
            metadata["raw_text_message_count"] = context["message_count"]
            enriched["metadata"] = metadata
            enriched["raw_text_context"] = context["text"]
            enriched_results.append(enriched)
            context_count += 1
            message_count += context["message_count"]

        return enriched_results, {
            "raw_text_context_authorized": True,
            "raw_text_context_count": context_count,
            "raw_text_context_message_count": message_count,
            "raw_text_context_source": source_state,
        }

    def _load_sessions(self) -> tuple[dict[str, dict[str, Any]], str]:
        path = self._resolve_path(self._sessions_path)
        try:
            stat = path.stat()
        except OSError:
            return {}, "missing_derived_sessions"
        cache_key = (path, stat.st_mtime, stat.st_size)
        if self._cache_key == cache_key:
            return self._cache_sessions, "derived_sessions"
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            self._cache_key = cache_key
            self._cache_sessions = {}
            return {}, "invalid_derived_sessions"

        raw_sessions = payload.get("sessions") if isinstance(payload, dict) else payload
        sessions: dict[str, dict[str, Any]] = {}
        if isinstance(raw_sessions, list):
            for session in raw_sessions:
                if not isinstance(session, dict):
                    continue
                session_id = self._key(session.get("session_id"))
                if not session_id:
                    continue
                sessions[session_id] = session
        self._cache_key = cache_key
        self._cache_sessions = sessions
        return sessions, "derived_sessions"

    def _context_for_result(
        self,
        item: dict[str, Any],
        sessions: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        metadata = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
        session = sessions.get(self._key(item.get("session_id")))
        if not session:
            session = sessions.get(self._key(metadata.get("original_session_id")))
        if not session:
            return {"text": "", "message_count": 0}
        messages = [message for message in session.get("messages") or [] if isinstance(message, dict)]
        if not messages:
            return {"text": "", "message_count": 0}

        selected = self._messages_by_ids(item, messages)
        if not selected:
            selected = self._messages_by_time_range(item, messages)
        if not selected:
            selected = messages[: self._max_messages_per_result]

        lines: list[str] = []
        for message in selected[: self._max_messages_per_result]:
            line = self._format_message(message)
            if line:
                lines.append(line)
        text = "\n".join(lines).strip()
        if len(text) > self._max_chars_per_result:
            text = text[: self._max_chars_per_result].rstrip() + "\n..."
        return {"text": text, "message_count": len(lines)}

    def _messages_by_ids(self, item: dict[str, Any], messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        metadata = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
        raw_ids = item.get("message_ids") or metadata.get("evidence_message_ids") or []
        if not isinstance(raw_ids, list):
            return []
        wanted = {self._key(message_id) for message_id in raw_ids if self._key(message_id)}
        if not wanted:
            return []
        return [
            message
            for message in messages
            if any(self._key(message.get(key)) in wanted for key in ("message_id", "id", "local_id", "localId"))
        ]

    def _messages_by_time_range(self, item: dict[str, Any], messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        start = self._parse_time(item.get("start_time"))
        end = self._parse_time(item.get("end_time"))
        if start is None and end is None:
            return []
        selected: list[dict[str, Any]] = []
        for message in messages:
            current = self._parse_time(
                message.get("time")
                or message.get("timestamp")
                or message.get("create_time")
                or message.get("datetime")
            )
            if current is None:
                continue
            if start is not None and current < start:
                continue
            if end is not None and current > end:
                continue
            selected.append(message)
        return selected

    def _format_message(self, message: dict[str, Any]) -> str:
        text = str(
            message.get("text")
            or message.get("content")
            or message.get("msg")
            or message.get("message")
            or ""
        ).strip()
        if not text:
            return ""
        sender = str(message.get("sender") or message.get("from") or message.get("role") or "").strip()
        timestamp = str(
            message.get("time")
            or message.get("timestamp")
            or message.get("create_time")
            or message.get("datetime")
            or ""
        ).strip()
        prefix = " ".join(part for part in (f"[{timestamp}]" if timestamp else "", sender) if part)
        return f"{prefix}: {text}" if prefix else text

    def _resolve_path(self, provider: Path | str | PathProvider) -> Path:
        if callable(provider):
            return Path(provider())
        return Path(provider)

    def _key(self, value: Any) -> str:
        return str(value).strip() if value is not None else ""

    def _parse_time(self, value: Any) -> datetime | None:
        text = str(value or "").strip()
        if not text:
            return None
        normalized = text.replace("Z", "+00:00")
        try:
            return datetime.fromisoformat(normalized)
        except ValueError:
            pass
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%Y-%m-%d %H:%M"):
            try:
                return datetime.strptime(text, fmt)
            except ValueError:
                continue
        return None
