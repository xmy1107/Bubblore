import { describe, expect, it, vi } from "vitest";

import { ApiClient } from "../../core/api-client";
import { Store } from "../../core/store";
import { AnalysisService } from "../analysis-service";
import type { FindingsResponse, TimeseriesResponse } from "../../types/api";

describe("AnalysisService", () => {
  it("loads findings with filters", async () => {
    const payload: FindingsResponse = {
      total: 1,
      limit: 100,
      offset: 0,
      findings: [{ event_id: "e1", finding_type: "cold", severity: 80 }]
    };
    const apiClient = { get: vi.fn().mockResolvedValue(payload) } as unknown as ApiClient;
    const store = new Store({ storage: undefined });
    const service = new AnalysisService(apiClient, store);

    await service.loadFindings({ findingType: "cold", minSeverity: 70 });

    expect(apiClient.get).toHaveBeenCalledWith("/api/findings", {
      params: {
        limit: 100,
        min_severity: 70,
        finding_type: "cold"
      }
    });
    expect(store.select((state) => state.overview.findings)).toEqual(payload.findings);
    expect(store.select((state) => state.overview.findingFilters.findingType)).toBe("cold");
  });

  it("loads trend data", async () => {
    const payload: TimeseriesResponse = {
      metric: "coldness_score",
      bucket: "day",
      points: [{ x: 1, value: 40 }]
    };
    const apiClient = { get: vi.fn().mockResolvedValue(payload) } as unknown as ApiClient;
    const store = new Store({ storage: undefined });
    const service = new AnalysisService(apiClient, store);

    await service.loadTrend("coldness_score");

    expect(apiClient.get).toHaveBeenCalledWith("/api/metrics/timeseries", {
      params: {
        metric: "coldness_score",
        bucket: "day"
      }
    });
    expect(store.select((state) => state.overview.trend)).toEqual(payload);
  });
});
