import { ApiClient, getApiClient } from "../core/api-client";
import { EventBus, getEventBus } from "../core/event-bus";
import { Store, getStore } from "../core/store";
import type { SessionDetailResponse, SessionOrderBy, SessionsResponse } from "../types/api";
import { EventType } from "../types/events";

export interface SessionListFilters {
  flag?: string;
  orderBy?: SessionOrderBy;
  descending?: boolean;
  offset?: number;
  limit?: number;
  append?: boolean;
  autoSelectFirst?: boolean;
}

export class SessionService {
  constructor(
    private readonly apiClient: ApiClient = getApiClient(),
    private readonly eventBus: EventBus = getEventBus(),
    private readonly store: Store = getStore()
  ) {}

  async loadSessions(filters: SessionListFilters = {}): Promise<SessionsResponse> {
    const orderBy = filters.orderBy ?? this.store.select((state) => state.overview.filters.orderBy);
    const descending = filters.descending ?? this.defaultDescending(orderBy);
    const flag = filters.flag ?? this.store.select((state) => state.overview.filters.flag);
    const limit = filters.limit ?? this.store.select((state) => state.overview.limit);
    const offset = filters.offset ?? 0;
    const append = filters.append ?? false;
    const autoSelectFirst = filters.autoSelectFirst ?? !append;

    this.store.update(
      (state) => ({
        ...state,
        overview: {
          ...state.overview,
          loading: !append,
          loadingMore: append,
          error: null,
          filters: {
            flag: flag ?? "",
            orderBy,
            descending
          }
        }
      }),
      "session-service:load-start"
    );

    try {
      const payload = await this.apiClient.get<SessionsResponse>("/api/sessions", {
        params: {
          limit,
          offset,
          order_by: orderBy,
          descending,
          flag
        }
      });

      this.store.update(
        (state) => ({
          ...state,
          overview: {
            ...state.overview,
            sessions: append ? [...state.overview.sessions, ...payload.sessions] : payload.sessions,
            total: payload.total,
            limit: payload.limit,
            offset: payload.offset + payload.sessions.length,
            hasMore: payload.offset + payload.sessions.length < payload.total,
            loading: false,
            loadingMore: false,
            error: null
          }
        }),
        "session-service:load-success"
      );
      this.eventBus.publish({
        type: EventType.SessionLoaded,
        payload,
        timestamp: Date.now(),
        source: "session-service"
      });
      if (autoSelectFirst && payload.sessions.length) {
        const currentSelected = this.store.select((state) => state.overview.selectedSessionId);
        const stillVisible = payload.sessions.some((session) => session.session_id === currentSelected);
        if (!stillVisible) {
          void this.selectSession(payload.sessions[0].session_id);
        }
      }
      return payload;
    } catch (error) {
      this.store.update(
        (state) => ({
          ...state,
          overview: {
            ...state.overview,
            loading: false,
            loadingMore: false,
            error: error instanceof Error ? error.message : String(error)
          }
        }),
        "session-service:load-error"
      );
      throw error;
    }
  }

  async loadMoreSessions(): Promise<SessionsResponse> {
    const state = this.store.select((snapshot) => snapshot.overview);
    return this.loadSessions({
      flag: state.filters.flag,
      orderBy: state.filters.orderBy,
      descending: state.filters.descending,
      limit: state.limit,
      offset: state.offset,
      append: true,
      autoSelectFirst: false
    });
  }

  async selectSession(sessionId: number): Promise<SessionDetailResponse> {
    this.eventBus.publish({
      type: EventType.SessionSelected,
      payload: { sessionId },
      timestamp: Date.now(),
      source: "session-service"
    });
    this.store.update(
      (state) => ({
        ...state,
        overview: {
          ...state.overview,
          selectedSessionId: sessionId,
          selectedSession: null,
          detailLoading: true,
          error: null
        }
      }),
      "session-service:detail-start"
    );

    try {
      const detail = await this.apiClient.get<SessionDetailResponse>(`/api/sessions/${sessionId}`);
      this.store.update(
        (state) => ({
          ...state,
          overview: {
            ...state.overview,
            selectedSession: detail,
            detailLoading: false,
            error: null
          }
        }),
        "session-service:detail-success"
      );
      this.eventBus.publish({
        type: EventType.SessionDetailLoaded,
        payload: detail,
        timestamp: Date.now(),
        source: "session-service"
      });
      return detail;
    } catch (error) {
      this.store.update(
        (state) => ({
          ...state,
          overview: {
            ...state.overview,
            detailLoading: false,
            error: error instanceof Error ? error.message : String(error)
          }
        }),
        "session-service:detail-error"
      );
      throw error;
    }
  }

  defaultDescending(orderBy: SessionOrderBy): boolean {
    return orderBy !== "time" && orderBy !== "session_id";
  }
}
