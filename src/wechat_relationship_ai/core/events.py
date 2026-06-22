from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


SAFE_SCALAR_TYPES = (str, int, float, bool, type(None))
MAX_STRING_LENGTH = 240
MAX_LIST_ITEMS = 20
MAX_DICT_ITEMS = 40


@dataclass(frozen=True, slots=True)
class RuntimeEvent:
    type: str
    payload: dict[str, Any] = field(default_factory=dict)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    request_id: str | None = None
    run_id: str | None = None


EventListener = Callable[[RuntimeEvent], None]


class EventBus:
    def __init__(self) -> None:
        self._listeners: list[EventListener] = []

    def subscribe(self, listener: EventListener) -> Callable[[], None]:
        self._listeners.append(listener)

        def unsubscribe() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return unsubscribe

    def publish(
        self,
        event_type: str,
        payload: Mapping[str, Any] | None = None,
        *,
        request_id: str | None = None,
        run_id: str | None = None,
    ) -> RuntimeEvent:
        event = RuntimeEvent(
            type=event_type,
            payload=sanitize_event_payload(dict(payload or {})),
            request_id=request_id,
            run_id=run_id,
        )
        for listener in list(self._listeners):
            listener(event)
        return event


def new_request_id() -> str:
    return uuid4().hex


def sanitize_event_payload(payload: Mapping[str, Any]) -> dict[str, Any]:
    sanitized: dict[str, Any] = {}
    for index, (key, value) in enumerate(payload.items()):
        if index >= MAX_DICT_ITEMS:
            sanitized["truncated"] = True
            break
        sanitized[str(key)] = sanitize_event_value(value)
    return sanitized


def sanitize_event_value(value: Any) -> Any:
    if isinstance(value, str):
        return value if len(value) <= MAX_STRING_LENGTH else f"{value[:MAX_STRING_LENGTH]}..."
    if isinstance(value, SAFE_SCALAR_TYPES):
        return value
    if isinstance(value, Mapping):
        return sanitize_event_payload(value)
    if isinstance(value, (list, tuple, set)):
        items = list(value)
        sanitized = [sanitize_event_value(item) for item in items[:MAX_LIST_ITEMS]]
        if len(items) > MAX_LIST_ITEMS:
            sanitized.append({"truncated": True, "omitted": len(items) - MAX_LIST_ITEMS})
        return sanitized
    return repr(value)[:MAX_STRING_LENGTH]
