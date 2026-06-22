import { ApiClient, getApiClient } from "../core/api-client";
import { Store, getStore } from "../core/store";
import type { TraitGraphResponse } from "../types/api";

export class TraitGraphService {
  constructor(
    private readonly apiClient: ApiClient = getApiClient(),
    private readonly store: Store = getStore()
  ) {}

  async loadGraph(minSeverity?: number): Promise<TraitGraphResponse> {
    const threshold = minSeverity ?? this.store.select((state) => state.map.minSeverity);
    this.store.update(
      (state) => ({
        ...state,
        map: { ...state.map, minSeverity: threshold, loading: true, error: null }
      }),
      "trait-graph-service:start"
    );
    try {
      const graph = await this.apiClient.get<TraitGraphResponse>("/api/trait-event-graph", {
        params: { min_severity: threshold }
      });
      this.store.update(
        (state) => ({
          ...state,
          profile: graph.relationship_profile ?? state.profile,
          map: {
            ...state.map,
            graph,
            selectedEventId: graph.events.some((event) => event.event_id === state.map.selectedEventId)
              ? state.map.selectedEventId
              : graph.events[0]?.event_id ?? null,
            loading: false,
            error: null
          }
        }),
        "trait-graph-service:success"
      );
      return graph;
    } catch (error) {
      this.store.update(
        (state) => ({
          ...state,
          map: { ...state.map, loading: false, error: error instanceof Error ? error.message : String(error) }
        }),
        "trait-graph-service:error"
      );
      throw error;
    }
  }

  selectEvent(eventId: string): void {
    this.store.update(
      (state) => ({
        ...state,
        map: { ...state.map, selectedEventId: eventId }
      }),
      "trait-graph-service:select-event"
    );
  }
}
