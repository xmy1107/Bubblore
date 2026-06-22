import { ApiClient, getApiClient } from "../core/api-client";
import { Store, getStore } from "../core/store";
import type { AgentMessage, PersonalityResponse } from "../types/api";

export class PersonalityService {
  constructor(
    private readonly apiClient: ApiClient = getApiClient(),
    private readonly store: Store = getStore()
  ) {}

  async sendMessage(content: string): Promise<PersonalityResponse> {
    const message = content.trim();
    if (!message) throw new Error("message is required");
    const current = this.store.select((state) => state.personality);
    const messages: AgentMessage[] = [...current.messages, { role: "user", content: message }];
    this.store.update(
      (state) => ({
        ...state,
        personality: { ...state.personality, messages, loading: true, error: null }
      }),
      "personality-service:start"
    );
    try {
      const payload = await this.apiClient.post<PersonalityResponse>("/api/personality-agent/chat", {
        mode: current.mode,
        messages,
        limit: 8,
        use_llm: true
      });
      this.store.update(
        (state) => ({
          ...state,
          personality: {
            ...state.personality,
            messages: payload.messages?.length ? payload.messages : [...messages, { role: "assistant", content: payload.answer || payload.suggested_reply || "" }],
            result: payload,
            loading: false,
            error: null
          }
        }),
        "personality-service:success"
      );
      return payload;
    } catch (error) {
      this.store.update(
        (state) => ({
          ...state,
          personality: { ...state.personality, loading: false, error: error instanceof Error ? error.message : String(error) }
        }),
        "personality-service:error"
      );
      throw error;
    }
  }

  setMode(mode: string): void {
    this.store.update(
      (state) => ({
        ...state,
        personality: {
          ...state.personality,
          mode: mode === "psychologist" ? "psychologist" : "incendiary"
        }
      }),
      "personality-service:mode"
    );
  }
}
