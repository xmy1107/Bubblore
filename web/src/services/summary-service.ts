import { ApiClient, getApiClient } from "../core/api-client";
import { Store, getStore } from "../core/store";
import type { SummaryResponse } from "../types/api";

export class SummaryService {
  constructor(
    private readonly apiClient: ApiClient = getApiClient(),
    private readonly store: Store = getStore()
  ) {}

  async loadSummary(): Promise<SummaryResponse> {
    const summary = await this.apiClient.get<SummaryResponse>("/api/summary");
    this.store.update(
      (state) => ({
        ...state,
        profile: summary.relationship_profile ?? state.profile,
        overview: {
          ...state.overview,
          summary
        }
      }),
      "summary-service:load-success"
    );
    return summary;
  }
}
