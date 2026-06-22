from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

from wechat_relationship_ai.services.media_service import MediaService


def parse_time(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def session_midpoint_timestamp(session: dict[str, Any]) -> float | None:
    start = parse_time(session.get("start_time"))
    end = parse_time(session.get("end_time"))
    if start and end:
        return (start.timestamp() + end.timestamp()) / 2
    if start:
        return start.timestamp()
    if end:
        return end.timestamp()
    return None


def sort_sessions(sessions: list[dict[str, Any]], order_by: str, descending: bool) -> None:
    if order_by == "time":
        sessions.sort(
            key=lambda item: (
                session_midpoint_timestamp(item) is None,
                session_midpoint_timestamp(item) or 0,
                item.get("session_id", 0),
            ),
            reverse=descending,
        )
        return
    sessions.sort(key=lambda item: item.get(order_by, 0), reverse=descending)


def lowfreq_events(summary: dict[str, Any]) -> list[dict[str, Any]]:
    events = summary.get("merged_lowfreq_events")
    if isinstance(events, list) and events:
        return [dict(event) for event in events if isinstance(event, dict)]
    fallback = []
    for index, finding in enumerate(summary.get("lowfreq_findings", []), start=1):
        session_id = int(finding.get("session_id"))
        fallback.append(
            {
                **finding,
                "event_id": f"event_fallback_{index:03d}_s{session_id:04d}",
                "session_id": session_id,
                "session_ids": [session_id],
                "source_finding_ids": [f"f{index:03d}_s{session_id:04d}"],
                "start_session_id": session_id,
                "end_session_id": session_id,
                "merge_reason": "fallback from raw lowfreq finding",
            }
        )
    return fallback


class SessionService:
    def __init__(
        self,
        *,
        session_loader: Callable[[], dict[int, dict[str, Any]]],
        media_service: MediaService,
    ) -> None:
        self._session_loader = session_loader
        self._media_service = media_service

    def list_sessions(
        self,
        summary: dict[str, Any],
        *,
        limit: int,
        offset: int,
        flag: str | None = None,
        min_coldness: float | None = None,
        max_coldness: float | None = None,
        order_by: str = "session_id",
        descending: bool = False,
    ) -> dict[str, Any]:
        sessions = list(summary.get("sessions", []))
        if flag:
            sessions = [session for session in sessions if flag in session.get("flags", [])]
        if min_coldness is not None:
            sessions = [session for session in sessions if session.get("coldness_score", 0) >= min_coldness]
        if max_coldness is not None:
            sessions = [session for session in sessions if session.get("coldness_score", 0) <= max_coldness]
        sort_sessions(sessions, order_by, descending)
        return {
            "total": len(sessions),
            "limit": limit,
            "offset": offset,
            "sessions": sessions[offset : offset + limit],
        }

    def get_session_detail(self, summary: dict[str, Any], session_id: int) -> dict[str, Any] | None:
        session = self._find_summary_session(summary, session_id)
        if session is None:
            return None
        findings = [
            finding
            for finding in summary.get("lowfreq_findings", [])
            if self._safe_int(finding.get("session_id"), default=-1) == session_id
        ]
        events = [
            event
            for event in lowfreq_events(summary)
            if session_id in [int(item) for item in event.get("session_ids", [])]
        ]
        message_session, message_source = self._resolve_message_session(summary_session=session, session_id=session_id)
        messages = self._build_messages_from_session(message_session)
        return {
            "session": session,
            "lowfreq_findings": findings,
            "lowfreq_events": events,
            "messages": messages,
            "message_session": message_source,
        }

    def build_session_messages(self, session_id: int, *, limit: int | None = None) -> list[dict[str, Any]]:
        session = self._session_loader().get(session_id)
        if not session:
            return []
        messages = [dict(message) for message in session.get("messages", []) if isinstance(message, dict)]
        if limit is not None:
            messages = messages[:limit]
        return [self._prepare_message_for_display(message) for message in messages]

    def _build_messages_from_session(
        self,
        session: dict[str, Any] | None,
        *,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        if not session:
            return []
        messages = [dict(message) for message in session.get("messages", []) if isinstance(message, dict)]
        if limit is not None:
            messages = messages[:limit]
        return [self._prepare_message_for_display(message) for message in messages]

    def _prepare_message_for_display(self, message: dict[str, Any]) -> dict[str, Any]:
        output = self._media_service.prepare_message_for_display(message)
        output["sender_side"] = self._sender_side(message.get("sender"))
        return output

    @staticmethod
    def _sender_side(sender: Any) -> str:
        value = str(sender or "").strip()
        if value in {"USER_A", "自己", "参与者A", "朋友A", "男方"}:
            return "a"
        if value in {"USER_B", "对方", "参与者B", "朋友B", "女方"}:
            return "b"
        return "system"

    def _resolve_message_session(
        self,
        *,
        summary_session: dict[str, Any],
        session_id: int,
    ) -> tuple[dict[str, Any] | None, dict[str, Any]]:
        sessions = self._session_loader()
        exact = sessions.get(session_id)
        if exact and self._session_times_match(summary_session, exact):
            return exact, self._message_source("session_id", session_id, exact)

        fallback = self._find_session_by_time(summary_session, sessions, exclude_session_id=session_id)
        if fallback:
            return fallback, self._message_source(
                "time_match",
                session_id,
                fallback,
                warning="消息存档的 session_id 与摘要不一致，已按会话起止时间匹配聊天记录。",
            )

        if exact and not self._has_comparable_times(summary_session, exact):
            return exact, self._message_source("session_id_unverified", session_id, exact)

        warning = (
            "消息存档中没有找到与该摘要会话匹配的聊天记录。"
            if not exact
            else "消息存档中同 id 会话指向了不同时间段，已隐藏聊天记录以避免错配。"
        )
        return None, self._message_source("missing" if not exact else "mismatch", session_id, exact, warning=warning)

    def _find_session_by_time(
        self,
        summary_session: dict[str, Any],
        sessions: dict[int, dict[str, Any]],
        *,
        exclude_session_id: int,
    ) -> dict[str, Any] | None:
        for candidate_id, candidate in sessions.items():
            if candidate_id == exclude_session_id:
                continue
            if self._session_times_match(summary_session, candidate):
                return candidate
        return None

    def _message_source(
        self,
        strategy: str,
        requested_session_id: int,
        source_session: dict[str, Any] | None,
        *,
        warning: str | None = None,
    ) -> dict[str, Any]:
        payload = {
            "requested_session_id": requested_session_id,
            "source_session_id": self._safe_int((source_session or {}).get("session_id"), default=None),
            "match_strategy": strategy,
            "source_start_time": (source_session or {}).get("start_time"),
            "source_end_time": (source_session or {}).get("end_time"),
        }
        if warning:
            payload["warning"] = warning
        return payload

    def _session_times_match(self, summary_session: dict[str, Any], message_session: dict[str, Any]) -> bool:
        summary_start = parse_time(summary_session.get("start_time"))
        summary_end = parse_time(summary_session.get("end_time"))
        message_start = parse_time(message_session.get("start_time"))
        message_end = parse_time(message_session.get("end_time"))
        if not all([summary_start, summary_end, message_start, message_end]):
            return False
        return self._seconds_apart(summary_start, message_start) <= 1 and self._seconds_apart(summary_end, message_end) <= 1

    @staticmethod
    def _seconds_apart(left: datetime, right: datetime) -> float:
        try:
            return abs((left - right).total_seconds())
        except TypeError:
            return abs((left.replace(tzinfo=None) - right.replace(tzinfo=None)).total_seconds())

    def _has_comparable_times(self, summary_session: dict[str, Any], message_session: dict[str, Any]) -> bool:
        return all(
            [
                parse_time(summary_session.get("start_time")),
                parse_time(summary_session.get("end_time")),
                parse_time(message_session.get("start_time")),
                parse_time(message_session.get("end_time")),
            ]
        )

    def _find_summary_session(self, summary: dict[str, Any], session_id: int) -> dict[str, Any] | None:
        for session in summary.get("sessions", []):
            if self._safe_int(session.get("session_id"), default=-1) == session_id:
                return session
        return None

    @staticmethod
    def _safe_int(value: Any, *, default: Any) -> Any:
        try:
            return int(value)
        except (TypeError, ValueError):
            return default
