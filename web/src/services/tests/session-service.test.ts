import { describe, expect, it, vi } from "vitest";

import { ApiClient } from "../../core/api-client";
import { EventBus } from "../../core/event-bus";
import { Store } from "../../core/store";
import { SessionService } from "../session-service";
import { EventType } from "../../types/events";
import type { SessionDetailResponse, SessionsResponse } from "../../types/api";

describe("SessionService", () => {
  it("loads sessions, stores filters, and emits a loaded event", async () => {
    const payload: SessionsResponse = {
      total: 1,
      limit: 1000,
      offset: 0,
      sessions: [{ session_id: 7, vibe: "一次支持", flags: ["support"] }]
    };
    const apiClient = { get: vi.fn().mockResolvedValue(payload) } as unknown as ApiClient;
    const eventBus = new EventBus();
    const listener = vi.fn();
    eventBus.subscribe(EventType.SessionLoaded, listener);
    const store = new Store({ eventBus, storage: undefined });
    const service = new SessionService(apiClient, eventBus, store);

    await service.loadSessions({ flag: "support", orderBy: "coldness_score", autoSelectFirst: false });

    expect(apiClient.get).toHaveBeenCalledWith("/api/sessions", {
      params: {
        limit: 50,
        offset: 0,
        order_by: "coldness_score",
        descending: true,
        flag: "support"
      }
    });
    expect(store.select((state) => state.overview.sessions)).toEqual(payload.sessions);
    expect(store.select((state) => state.overview.filters.flag)).toBe("support");
    expect(store.select((state) => state.overview.hasMore)).toBe(false);
    expect(listener).toHaveBeenCalledOnce();
  });

  it("appends additional sessions when loading more", async () => {
    const first: SessionsResponse = {
      total: 2,
      limit: 1,
      offset: 0,
      sessions: [{ session_id: 1 }]
    };
    const second: SessionsResponse = {
      total: 2,
      limit: 1,
      offset: 1,
      sessions: [{ session_id: 2 }]
    };
    const apiClient = { get: vi.fn().mockResolvedValueOnce(first).mockResolvedValueOnce(second) } as unknown as ApiClient;
    const store = new Store({ storage: undefined });
    const service = new SessionService(apiClient, new EventBus(), store);

    await service.loadSessions({ limit: 1, autoSelectFirst: false });
    await service.loadMoreSessions();

    expect(store.select((state) => state.overview.sessions.map((session) => session.session_id))).toEqual([1, 2]);
    expect(apiClient.get).toHaveBeenNthCalledWith(2, "/api/sessions", {
      params: {
        limit: 1,
        offset: 1,
        order_by: "session_id",
        descending: false,
        flag: ""
      }
    });
  });

  it("loads selected session detail into the store", async () => {
    const detail: SessionDetailResponse = {
      session: { session_id: 9, vibe: "详情" },
      lowfreq_findings: [],
      lowfreq_events: [],
      messages: [{ message_id: "m1", text: "hello" }]
    };
    const apiClient = { get: vi.fn().mockResolvedValue(detail) } as unknown as ApiClient;
    const eventBus = new EventBus();
    const listener = vi.fn();
    eventBus.subscribe(EventType.SessionDetailLoaded, listener);
    const store = new Store({ eventBus, storage: undefined });
    const service = new SessionService(apiClient, eventBus, store);

    await service.selectSession(9);

    expect(apiClient.get).toHaveBeenCalledWith("/api/sessions/9");
    expect(store.select((state) => state.overview.selectedSession)).toEqual(detail);
    expect(store.select((state) => state.overview.selectedSessionId)).toBe(9);
    expect(listener).toHaveBeenCalledOnce();
  });
});
