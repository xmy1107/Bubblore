import { ApiClient, getApiClient } from "../core/api-client";
import { Store, getStore } from "../core/store";
import type { PkResponse, PkRuntimeEvent, PkSessionsResponse } from "../types/api";

export class PkService {
  constructor(
    private readonly apiClient: ApiClient = getApiClient(),
    private readonly store: Store = getStore()
  ) {}

  async submit(message: string): Promise<PkResponse> {
    const text = message.trim();
    if (!text) throw new Error("message is required");
    const pk = this.store.select((state) => state.pk);
    this.store.update(
      (state) => ({
        ...state,
        pk: { ...state.pk, loading: true, events: [], error: null }
      }),
      "pk-service:start"
    );
    const request = this.buildRequest(text, pk);
    try {
      const streamed = await this.submitEventStream(request);
      if (streamed) {
        return streamed;
      }
    } catch (error) {
      this.store.update(
        (state) => ({
          ...state,
          pk: { ...state.pk, loading: true, error: error instanceof Error ? error.message : String(error) }
        }),
        "pk-service:stream-fallback"
      );
    }

    try {
      const payload = await this.apiClient.post<PkResponse>(request.fallbackPath, request.body);
      this.store.update(
        (state) => ({
          ...state,
          pk: {
            ...state.pk,
            activeSessionId: payload.session_id ?? state.pk.activeSessionId,
            result: payload,
            loading: false,
            error: null
          }
        }),
        "pk-service:success"
      );
      return payload;
    } catch (error) {
      this.store.update(
        (state) => ({
          ...state,
          pk: { ...state.pk, loading: false, error: error instanceof Error ? error.message : String(error) }
        }),
        "pk-service:error"
      );
      throw error;
    }
  }

  setPerspective(perspective: string): void {
    this.store.update(
      (state) => ({
        ...state,
        pk: { ...state.pk, perspective }
      }),
      "pk-service:perspective"
    );
  }

  async loadSessions(limit = 30): Promise<PkSessionsResponse> {
    this.store.update(
      (state) => ({
        ...state,
        pk: {
          ...state.pk,
          sessionsLoading: true,
          error: null
        }
      }),
      "pk-service:sessions-start"
    );
    try {
      const payload = await this.apiClient.get<PkSessionsResponse>("/api/pk/sessions", {
        params: { limit }
      });
      this.store.update(
        (state) => ({
          ...state,
          pk: {
            ...state.pk,
            sessions: payload.sessions || [],
            sessionsLoading: false,
            error: null
          }
        }),
        "pk-service:sessions-success"
      );
      return payload;
    } catch (error) {
      this.store.update(
        (state) => ({
          ...state,
          pk: {
            ...state.pk,
            sessionsLoading: false,
            error: error instanceof Error ? error.message : String(error)
          }
        }),
        "pk-service:sessions-error"
      );
      throw error;
    }
  }

  async loadSession(sessionId: string): Promise<PkResponse> {
    const id = sessionId.trim();
    if (!id) {
      throw new Error("session_id is required");
    }
    this.store.update(
      (state) => ({
        ...state,
        pk: {
          ...state.pk,
          sessionsLoading: true,
          error: null
        }
      }),
      "pk-service:session-detail-start"
    );
    try {
      const payload = await this.apiClient.get<PkResponse>(`/api/pk/sessions/${encodeURIComponent(id)}`);
      this.store.update(
        (state) => ({
          ...state,
          pk: {
            ...state.pk,
            activeSessionId: payload.session_id ?? id,
            result: payload,
            events: [],
            sessionsLoading: false,
            error: null
          }
        }),
        "pk-service:session-detail-success"
      );
      return payload;
    } catch (error) {
      this.store.update(
        (state) => ({
          ...state,
          pk: {
            ...state.pk,
            sessionsLoading: false,
            error: error instanceof Error ? error.message : String(error)
          }
        }),
        "pk-service:session-detail-error"
      );
      throw error;
    }
  }

  async deleteSession(sessionId: string): Promise<void> {
    const id = sessionId.trim();
    if (!id) {
      throw new Error("session_id is required");
    }
    await this.apiClient.delete<{ deleted: boolean; session_id: string }>(`/api/pk/sessions/${encodeURIComponent(id)}`);
    this.store.update(
      (state) => ({
        ...state,
        pk: {
          ...state.pk,
          sessions: state.pk.sessions.filter((session) => session.session_id !== id),
          activeSessionId: state.pk.activeSessionId === id ? null : state.pk.activeSessionId,
          result: state.pk.activeSessionId === id ? null : state.pk.result,
          events: state.pk.activeSessionId === id ? [] : state.pk.events,
          error: null
        }
      }),
      "pk-service:session-delete"
    );
  }

  private buildRequest(text: string, pk: { activeSessionId: string | null; perspective: string }): { streamPath: string; fallbackPath: string; body: Record<string, unknown> } {
    return pk.activeSessionId
      ? {
          streamPath: "/api/pk/round-events",
          fallbackPath: "/api/pk/round",
          body: {
            session_id: pk.activeSessionId,
            message: text,
            speaker: pk.perspective,
            perspective: pk.perspective,
            limit: 8
          }
        }
      : {
          streamPath: "/api/pk/start-events",
          fallbackPath: "/api/pk/start",
          body: {
            event: text,
            speaker: pk.perspective,
            perspective: pk.perspective,
            limit: 8
          }
        };
  }

  private async submitEventStream(request: { streamPath: string; body: Record<string, unknown> }): Promise<PkResponse | null> {
    const events: PkRuntimeEvent[] = [];
    let result: PkResponse | null = null;
    let streamError: Error | null = null;
    for await (const event of this.apiClient.postNdjson<PkRuntimeEvent>(request.streamPath, request.body)) {
      events.push(event);
      if (event.event === "pk.result" && event.result) {
        result = event.result;
      }
      if (event.event === "error") {
        streamError = new Error(event.content || "PK runtime error");
      }
      this.store.update(
        (state) => ({
          ...state,
          pk: {
            ...state.pk,
            activeSessionId: result?.session_id ?? state.pk.activeSessionId,
            result: result ?? state.pk.result,
            events: [...events],
            loading: !streamError && event.event !== "pk.round.end",
            error: streamError?.message ?? null
          }
        }),
        "pk-service:stream-event"
      );
    }
    if (streamError) {
      throw streamError;
    }
    if (result) {
      this.store.update(
        (state) => ({
          ...state,
          pk: {
            ...state.pk,
            activeSessionId: result?.session_id ?? state.pk.activeSessionId,
            result,
            loading: false,
            error: null
          }
        }),
        "pk-service:stream-end"
      );
    }
    return result;
  }
}
