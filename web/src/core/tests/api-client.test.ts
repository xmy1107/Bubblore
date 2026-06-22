import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiClient, ApiError } from "../api-client";
import { EventBus } from "../event-bus";
import { EventType } from "../../types/events";

describe("ApiClient", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("builds query params and parses JSON responses", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { "Content-Type": "application/json" }
      })
    );
    const client = new ApiClient("http://localhost");

    const payload = await client.get<{ ok: boolean }>("/api/sessions", {
      params: {
        page: 2,
        empty: "",
        flag: "repair"
      }
    });

    expect(payload).toEqual({ ok: true });
    expect(fetchMock.mock.calls[0][0]).toBe("http://localhost/api/sessions?page=2&flag=repair");
  });

  it("publishes an error event for non-ok responses", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("missing", { status: 404 }));
    const bus = new EventBus();
    const listener = vi.fn();
    bus.subscribe(EventType.ErrorOccurred, listener);
    const client = new ApiClient("http://localhost", bus);

    await expect(client.get("/api/missing")).rejects.toBeInstanceOf(ApiError);
    expect(listener).toHaveBeenCalledOnce();
    expect(listener.mock.calls[0][0].payload).toEqual({
      path: "/api/missing",
      message: "missing"
    });
  });

  it("streams NDJSON responses", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response('{"event":"start"}\n{"event":"end","status":"ok"}\n', {
        status: 200,
        headers: { "Content-Type": "application/x-ndjson" }
      })
    );
    const client = new ApiClient("http://localhost");
    const events: Array<Record<string, unknown>> = [];

    for await (const event of client.postNdjson<Record<string, unknown>>("/api/agent/run-v2-events", { input: "冷淡趋势" })) {
      events.push(event);
    }

    expect(events).toEqual([{ event: "start" }, { event: "end", status: "ok" }]);
    expect(fetchMock.mock.calls[0][0]).toBe("http://localhost/api/agent/run-v2-events");
    expect(fetchMock.mock.calls[0][1]).toMatchObject({
      method: "POST",
      body: JSON.stringify({ input: "冷淡趋势" })
    });
  });
});
