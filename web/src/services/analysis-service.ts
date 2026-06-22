import { ApiClient, getApiClient } from "../core/api-client";
import { Store, getStore } from "../core/store";
import type { FindingsResponse, TimeseriesResponse, TrendMetric } from "../types/api";

export interface FindingFilters {
  findingType?: string;
  minSeverity?: number;
}

export class AnalysisService {
  constructor(
    private readonly apiClient: ApiClient = getApiClient(),
    private readonly store: Store = getStore()
  ) {}

  async loadFindings(filters: FindingFilters = {}): Promise<FindingsResponse> {
    const findingType = filters.findingType ?? this.store.select((state) => state.overview.findingFilters.findingType);
    const minSeverity = filters.minSeverity ?? this.store.select((state) => state.overview.findingFilters.minSeverity);

    this.store.update(
      (state) => ({
        ...state,
        overview: {
          ...state.overview,
          findingLoading: true,
          error: null,
          findingFilters: {
            findingType: findingType ?? "",
            minSeverity
          }
        }
      }),
      "analysis-service:findings-start"
    );

    try {
      const payload = await this.apiClient.get<FindingsResponse>("/api/findings", {
        params: {
          limit: 100,
          min_severity: minSeverity,
          finding_type: findingType
        }
      });
      this.store.update(
        (state) => ({
          ...state,
          overview: {
            ...state.overview,
            findings: payload.findings,
            findingTotal: payload.total,
            findingLoading: false,
            error: null
          }
        }),
        "analysis-service:findings-success"
      );
      return payload;
    } catch (error) {
      this.store.update(
        (state) => ({
          ...state,
          overview: {
            ...state.overview,
            findingLoading: false,
            error: error instanceof Error ? error.message : String(error)
          }
        }),
        "analysis-service:findings-error"
      );
      throw error;
    }
  }

  async loadTrend(metric?: TrendMetric): Promise<TimeseriesResponse> {
    const nextMetric = metric ?? this.store.select((state) => state.overview.trendMetric);
    this.store.update(
      (state) => ({
        ...state,
        overview: {
          ...state.overview,
          trendMetric: nextMetric,
          trendLoading: true,
          error: null
        }
      }),
      "analysis-service:trend-start"
    );

    try {
      const payload = await this.apiClient.get<TimeseriesResponse>("/api/metrics/timeseries", {
        params: {
          metric: nextMetric,
          bucket: "day"
        }
      });
      this.store.update(
        (state) => ({
          ...state,
          overview: {
            ...state.overview,
            trend: payload,
            trendLoading: false,
            error: null
          }
        }),
        "analysis-service:trend-success"
      );
      return payload;
    } catch (error) {
      this.store.update(
        (state) => ({
          ...state,
          overview: {
            ...state.overview,
            trendLoading: false,
            error: error instanceof Error ? error.message : String(error)
          }
        }),
        "analysis-service:trend-error"
      );
      throw error;
    }
  }
}
