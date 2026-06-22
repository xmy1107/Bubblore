from __future__ import annotations

from wechat_relationship_ai.core.events import EventBus, sanitize_event_payload


def test_event_bus_publishes_sanitized_events() -> None:
    bus = EventBus()
    seen = []
    bus.subscribe(seen.append)

    event = bus.publish(
        "agent.run.start",
        {
            "session_id": 7,
            "text": "x" * 300,
            "items": list(range(25)),
        },
        request_id="req1",
    )

    assert seen == [event]
    assert event.type == "agent.run.start"
    assert event.request_id == "req1"
    assert str(event.payload["text"]).endswith("...")
    assert event.payload["items"][-1]["truncated"] is True


def test_sanitize_event_payload_limits_nested_mapping() -> None:
    payload = sanitize_event_payload({"nested": {"secret": "a" * 500}})

    assert str(payload["nested"]["secret"]).endswith("...")
