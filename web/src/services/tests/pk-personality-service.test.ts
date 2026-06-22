import { describe, expect, it, vi } from "vitest";

import { ApiClient } from "../../core/api-client";
import { Store } from "../../core/store";
import { PersonalityService } from "../personality-service";
import { PkService } from "../pk-service";
import type { PersonalityResponse, PkResponse, PkRuntimeEvent, PkSessionsResponse } from "../../types/api";

describe("PkService", () => {
  it("streams a pk session and stores the result", async () => {
    async function* streamEvents(): AsyncIterable<PkRuntimeEvent> {
      yield { event: "pk.round.start", request_id: "pk_req", action: "start" };
      yield {
        event: "pk.result",
        request_id: "pk_req",
        result: {
          session_id: "pk1",
          source: "llm",
          evaluation: { support_score: 12 }
        }
      };
      yield { event: "pk.round.end", request_id: "pk_req", status: "ok" };
    }
    const apiClient = {
      postNdjson: vi.fn(() => streamEvents()),
      post: vi.fn()
    } as unknown as ApiClient;
    const store = new Store({ storage: undefined });
    const service = new PkService(apiClient, store);

    await service.submit("一次争议");

    expect(apiClient.postNdjson).toHaveBeenCalledWith("/api/pk/start-events", {
      event: "一次争议",
      speaker: "joint",
      perspective: "joint",
      limit: 8
    });
    expect(apiClient.post).not.toHaveBeenCalled();
    expect(store.select((state) => state.pk.activeSessionId)).toBe("pk1");
    expect(store.select((state) => state.pk.result?.evaluation?.support_score)).toBe(12);
    expect(store.select((state) => state.pk.events)).toHaveLength(3);
  });

  it("falls back to the persisted pk endpoint when streaming fails", async () => {
    async function* failedStream(): AsyncIterable<PkRuntimeEvent> {
      throw new Error("stream down");
    }
    const payload: PkResponse = {
      session_id: "pk1",
      evaluation: { support_score: 12 }
    };
    const apiClient = {
      postNdjson: vi.fn(() => failedStream()),
      post: vi.fn().mockResolvedValue(payload)
    } as unknown as ApiClient;
    const store = new Store({ storage: undefined });
    const service = new PkService(apiClient, store);

    await service.submit("一次争议");

    expect(apiClient.post).toHaveBeenCalledWith("/api/pk/start", {
      event: "一次争议",
      speaker: "joint",
      perspective: "joint",
      limit: 8
    });
    expect(store.select((state) => state.pk.activeSessionId)).toBe("pk1");
    expect(store.select((state) => state.pk.result)).toEqual(payload);
  });

  it("loads and deletes persisted pk sessions", async () => {
    const sessions: PkSessionsResponse = {
      sessions: [{ session_id: "pk1", title: "一次争议", round_count: 1, input_count: 2 }]
    };
    const detail: PkResponse = {
      session_id: "pk1",
      evaluation: { support_score: -8 }
    };
    const apiClient = {
      get: vi.fn().mockResolvedValueOnce(sessions).mockResolvedValueOnce(detail),
      delete: vi.fn().mockResolvedValue({ deleted: true, session_id: "pk1" })
    } as unknown as ApiClient;
    const store = new Store({ storage: undefined });
    const service = new PkService(apiClient, store);

    await service.loadSessions();
    await service.loadSession("pk1");
    await service.deleteSession("pk1");

    expect(apiClient.get).toHaveBeenNthCalledWith(1, "/api/pk/sessions", { params: { limit: 30 } });
    expect(apiClient.get).toHaveBeenNthCalledWith(2, "/api/pk/sessions/pk1");
    expect(apiClient.delete).toHaveBeenCalledWith("/api/pk/sessions/pk1");
    expect(store.select((state) => state.pk.sessions)).toEqual([]);
    expect(store.select((state) => state.pk.activeSessionId)).toBeNull();
    expect(store.select((state) => state.pk.result)).toBeNull();
  });
});

describe("PersonalityService", () => {
  it("sends messages with the selected mode", async () => {
    const payload: PersonalityResponse = {
      mode: "psychologist",
      answer: "回应",
      messages: [
        { role: "user", content: "我该怎么说" },
        { role: "assistant", content: "回应" }
      ]
    };
    const apiClient = { post: vi.fn().mockResolvedValue(payload) } as unknown as ApiClient;
    const store = new Store({ storage: undefined });
    const service = new PersonalityService(apiClient, store);
    service.setMode("psychologist");

    await service.sendMessage("我该怎么说");

    expect(apiClient.post).toHaveBeenCalledWith("/api/personality-agent/chat", {
      mode: "psychologist",
      messages: [{ role: "user", content: "我该怎么说" }],
      limit: 8,
      use_llm: true
    });
    expect(store.select((state) => state.personality.messages)).toEqual(payload.messages);
  });
});
