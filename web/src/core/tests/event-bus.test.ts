import { describe, expect, it, vi } from "vitest";

import { EventBus } from "../event-bus";
import { EventType } from "../../types/events";

describe("EventBus", () => {
  it("publishes events to subscribers and supports unsubscribe", () => {
    const bus = new EventBus();
    const listener = vi.fn();
    const unsubscribe = bus.subscribe(EventType.SessionSelected, listener);

    bus.publish({
      type: EventType.SessionSelected,
      payload: { sessionId: 12 },
      timestamp: 100
    });

    expect(listener).toHaveBeenCalledWith({
      type: EventType.SessionSelected,
      payload: { sessionId: 12 },
      timestamp: 100
    });
    expect(bus.listenerCount(EventType.SessionSelected)).toBe(1);

    unsubscribe();
    bus.publish({
      type: EventType.SessionSelected,
      payload: { sessionId: 13 },
      timestamp: 101
    });

    expect(listener).toHaveBeenCalledTimes(1);
    expect(bus.listenerCount(EventType.SessionSelected)).toBe(0);
  });
});
