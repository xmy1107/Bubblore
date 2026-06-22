from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from wechat_relationship_ai.core.config import RuntimeConfig
from wechat_relationship_ai.core.events import EventBus, new_request_id


@dataclass(slots=True)
class RequestSnapshot:
    request_id: str
    config: RuntimeConfig
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class AppRuntime:
    config: RuntimeConfig
    events: EventBus = field(default_factory=EventBus)

    @classmethod
    def from_env(cls) -> AppRuntime:
        return cls(config=RuntimeConfig.from_env())

    def snapshot(self, **metadata: Any) -> RequestSnapshot:
        snapshot = RequestSnapshot(request_id=new_request_id(), config=self.config, metadata=metadata)
        self.events.publish("runtime.snapshot", {"metadata": metadata}, request_id=snapshot.request_id)
        return snapshot
