import { ApiClient, getApiClient } from "../core/api-client";
import { Store, getStore } from "../core/store";
import type { SearchResponse } from "../types/api";

export interface SearchOptions {
  query: string;
  chunkType?: string;
}

export class SearchService {
  constructor(
    private readonly apiClient: ApiClient = getApiClient(),
    private readonly store: Store = getStore()
  ) {}

  async query(options: SearchOptions): Promise<SearchResponse> {
    const query = options.query.trim();
    if (!query) {
      throw new Error("query is required");
    }
    this.store.update(
      (state) => ({
        ...state,
        analysis: {
          ...state.analysis,
          query,
          searchType: options.chunkType ?? "",
          searchLoading: true,
          searchError: null
        }
      }),
      "search-service:start"
    );

    try {
      const payload = await this.apiClient.get<SearchResponse>("/api/vector-rag/query", {
        params: {
          query,
          limit: 30,
          chunk_type: options.chunkType
        }
      });
      this.store.update(
        (state) => ({
          ...state,
          analysis: {
            ...state.analysis,
            searchResults: payload.results,
            searchLoading: false,
            searchError: null
          }
        }),
        "search-service:success"
      );
      return payload;
    } catch (error) {
      this.store.update(
        (state) => ({
          ...state,
          analysis: {
            ...state.analysis,
            searchLoading: false,
            searchError: error instanceof Error ? error.message : String(error)
          }
        }),
        "search-service:error"
      );
      throw error;
    }
  }
}
