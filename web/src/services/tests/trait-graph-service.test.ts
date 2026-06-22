import { describe, expect, it, vi } from "vitest";

import { ApiClient } from "../../core/api-client";
import { Store } from "../../core/store";
import { TraitGraphService } from "../trait-graph-service";
import type { TraitGraphResponse } from "../../types/api";

describe("TraitGraphService", () => {
  it("loads graph and selects the first event", async () => {
    const graph: TraitGraphResponse = {
      participant_a_traits: [{ trait_id: "a1", label: "支持", side: "participant_a" }],
      participant_b_traits: [],
      events: [{ event_id: "e1", title: "事件" }],
      links: [{ event_id: "e1", trait_id: "a1", side: "participant_a", relevance: 0.8 }]
    };
    const apiClient = { get: vi.fn().mockResolvedValue(graph) } as unknown as ApiClient;
    const store = new Store({ storage: undefined });
    const service = new TraitGraphService(apiClient, store);

    await service.loadGraph(60);

    expect(apiClient.get).toHaveBeenCalledWith("/api/trait-event-graph", {
      params: { min_severity: 60 }
    });
    expect(store.select((state) => state.map.graph)).toEqual(graph);
    expect(store.select((state) => state.map.selectedEventId)).toBe("e1");
  });
});
