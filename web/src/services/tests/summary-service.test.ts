import { describe, expect, it, vi } from "vitest";

import { ApiClient } from "../../core/api-client";
import { Store } from "../../core/store";
import { SummaryService } from "../summary-service";
import type { SummaryResponse } from "../../types/api";

describe("SummaryService", () => {
  it("loads summary into overview state and profile", async () => {
    const summary: SummaryResponse = {
      relationship_profile: { relationship_type: "friends" },
      session_count: 3
    };
    const apiClient = { get: vi.fn().mockResolvedValue(summary) } as unknown as ApiClient;
    const store = new Store({ storage: undefined });
    const service = new SummaryService(apiClient, store);

    await service.loadSummary();

    expect(apiClient.get).toHaveBeenCalledWith("/api/summary");
    expect(store.select((state) => state.overview.summary)).toEqual(summary);
    expect(store.select((state) => state.profile)).toEqual(summary.relationship_profile);
  });
});
