import { ApiClient, getApiClient } from "../core/api-client";
import { Store, getStore } from "../core/store";
import type { AgentChatResponse, AgentMessage, AgentRunsResponse, AgentRuntimeEvent } from "../types/api";

export class AgentService {
  constructor(
    private readonly apiClient: ApiClient = getApiClient(),
    private readonly store: Store = getStore()
  ) {}

  async sendMessage(content: string): Promise<AgentChatResponse> {
    const message = content.trim();
    if (!message) {
      throw new Error("message is required");
    }
    const current = this.store.select((state) => state.analysis);
    const messages: AgentMessage[] = [...current.messages, { role: "user", content: message }];
    this.store.update(
      (state) => ({
        ...state,
        analysis: {
          ...state.analysis,
          messages,
          agentLoading: true,
          agentResult: null,
          agentEvents: [],
          agentError: null
        }
      }),
      "agent-service:start"
    );

    try {
      const streamResult = await this.runEventStream(message);
      if (streamResult) {
        return streamResult;
      }
    } catch (error) {
      // Fall back to the persisted local chat endpoint when v2 streaming is unavailable.
      this.store.update(
        (state) => ({
          ...state,
          analysis: {
            ...state.analysis,
            agentLoading: true,
            agentError: error instanceof Error ? error.message : String(error)
          }
        }),
        "agent-service:stream-fallback"
      );
    }

    try {
      const payload = await this.apiClient.post<AgentChatResponse>("/api/agent/chat", {
        messages,
        run_id: current.activeRunId,
        limit: 8,
        use_llm: true
      });
      this.store.update(
        (state) => ({
          ...state,
          analysis: {
            ...state.analysis,
            activeRunId: payload.run_id ?? state.analysis.activeRunId,
            messages: payload.messages?.length ? payload.messages : [...messages, { role: "assistant", content: payload.answer || "" }],
            agentResult: payload,
            agentLoading: false,
            agentError: null
          }
        }),
        "agent-service:success"
      );
      return payload;
    } catch (error) {
      this.store.update(
        (state) => ({
          ...state,
          analysis: {
            ...state.analysis,
            agentLoading: false,
            agentError: error instanceof Error ? error.message : String(error)
          }
        }),
        "agent-service:error"
      );
      throw error;
    }
  }

  newChat(): void {
    this.store.update(
      (state) => ({
        ...state,
        analysis: {
          ...state.analysis,
          messages: [],
          activeRunId: null,
          agentResult: null,
          agentEvents: [],
          agentError: null
        }
      }),
      "agent-service:new-chat"
    );
  }

  async loadRuns(limit = 30): Promise<AgentRunsResponse> {
    this.store.update(
      (state) => ({
        ...state,
        analysis: {
          ...state.analysis,
          agentRunsLoading: true,
          agentError: null
        }
      }),
      "agent-service:runs-start"
    );
    try {
      const payload = await this.apiClient.get<AgentRunsResponse>("/api/agent/runs", {
        params: { limit }
      });
      this.store.update(
        (state) => ({
          ...state,
          analysis: {
            ...state.analysis,
            agentRuns: payload.runs || [],
            agentRunsLoading: false,
            agentError: null
          }
        }),
        "agent-service:runs-success"
      );
      return payload;
    } catch (error) {
      this.store.update(
        (state) => ({
          ...state,
          analysis: {
            ...state.analysis,
            agentRunsLoading: false,
            agentError: error instanceof Error ? error.message : String(error)
          }
        }),
        "agent-service:runs-error"
      );
      throw error;
    }
  }

  async loadRun(runId: string): Promise<AgentChatResponse> {
    const id = runId.trim();
    if (!id) {
      throw new Error("run_id is required");
    }
    this.store.update(
      (state) => ({
        ...state,
        analysis: {
          ...state.analysis,
          agentRunsLoading: true,
          agentError: null
        }
      }),
      "agent-service:run-detail-start"
    );
    try {
      const payload = await this.apiClient.get<AgentChatResponse>(`/api/agent/runs/${encodeURIComponent(id)}`);
      this.store.update(
        (state) => ({
          ...state,
          analysis: {
            ...state.analysis,
            activeRunId: payload.run_id ?? id,
            messages: payload.messages || [],
            agentResult: payload,
            agentEvents: [],
            agentRunsLoading: false,
            agentError: null
          }
        }),
        "agent-service:run-detail-success"
      );
      return payload;
    } catch (error) {
      this.store.update(
        (state) => ({
          ...state,
          analysis: {
            ...state.analysis,
            agentRunsLoading: false,
            agentError: error instanceof Error ? error.message : String(error)
          }
        }),
        "agent-service:run-detail-error"
      );
      throw error;
    }
  }

  async deleteRun(runId: string): Promise<void> {
    const id = runId.trim();
    if (!id) {
      throw new Error("run_id is required");
    }
    await this.apiClient.delete<{ deleted: boolean; run_id: string }>(`/api/agent/runs/${encodeURIComponent(id)}`);
    this.store.update(
      (state) => ({
        ...state,
        analysis: {
          ...state.analysis,
          agentRuns: state.analysis.agentRuns.filter((run) => run.run_id !== id),
          activeRunId: state.analysis.activeRunId === id ? null : state.analysis.activeRunId,
          messages: state.analysis.activeRunId === id ? [] : state.analysis.messages,
          agentResult: state.analysis.activeRunId === id ? null : state.analysis.agentResult,
          agentEvents: state.analysis.activeRunId === id ? [] : state.analysis.agentEvents,
          agentError: null
        }
      }),
      "agent-service:run-delete"
    );
  }

  private async runEventStream(input: string): Promise<AgentChatResponse | null> {
    const events: AgentRuntimeEvent[] = [];
    const answerParts: string[] = [];
    const charts: NonNullable<AgentChatResponse["charts"]> = [];
    const evidence: NonNullable<AgentChatResponse["evidence"]> = [];
    const toolsUsed: string[] = [];
    let requestId: string | undefined;
    let streamError: Error | null = null;

    for await (const event of this.apiClient.postNdjson<AgentRuntimeEvent>("/api/agent/run-v2-events", { input })) {
      events.push(event);
      requestId = event.request_id || requestId;
      const message = event.message;
      if (event.event === "error" || message?.type === "error") {
        streamError = new Error(stringContent(message?.content) || event.content || "Agent runtime error");
      }
      if (!streamError && message?.type === "text") {
        const content = stringContent(message.content);
        if (content) {
          answerParts.push(content);
        }
      }
      if (!streamError && message?.type === "tool_call") {
        const tool = objectContent(message.content).tool;
        if (typeof tool === "string" && !toolsUsed.includes(tool)) {
          toolsUsed.push(tool);
        }
      }
      if (!streamError && message?.type === "tool_result") {
        const content = objectContent(message.content);
        const tool = typeof content.tool === "string" ? content.tool : "";
        if (tool && !toolsUsed.includes(tool)) {
          toolsUsed.push(tool);
        }
        const data = objectContent(content.data);
        if (isChartLike(data)) {
          charts.push(data);
        }
        const results = Array.isArray(data.results) ? data.results : [];
        for (const item of results) {
          if (isRecord(item)) {
            evidence.push(item);
          }
        }
      }
      const answer = answerParts.join("\n\n").trim();
      this.store.update(
        (state) => ({
          ...state,
          analysis: {
            ...state.analysis,
            activeRunId: requestId ?? state.analysis.activeRunId,
            agentEvents: [...events],
            agentResult: {
              ...(state.analysis.agentResult || {}),
              run_id: requestId,
              source: "runtime_stream",
              answer: answer || "Agent 正在运行工具链。",
              workspace_answer: answer || "Agent 正在运行工具链。",
              charts: [...charts],
              evidence: [...evidence],
              tools_used: [...toolsUsed]
            },
            agentLoading: !streamError && event.event !== "agent.run.end",
            agentError: streamError?.message ?? null
          }
        }),
        "agent-service:stream-event"
      );
    }

    const finalText = answerParts.join("\n\n").trim();
    if (streamError) {
      throw streamError;
    }
    if (!finalText && !charts.length && !evidence.length && !toolsUsed.length) {
      return null;
    }
    const result: AgentChatResponse = {
      run_id: requestId,
      source: "runtime_stream",
      answer: finalText,
      workspace_answer: finalText,
      messages: finalText ? [...this.store.select((state) => state.analysis.messages), { role: "assistant", content: finalText }] : undefined,
      charts,
      evidence,
      tools_used: toolsUsed
    };
    this.store.update(
      (state) => ({
        ...state,
        analysis: {
          ...state.analysis,
          messages: result.messages ?? state.analysis.messages,
          activeRunId: requestId ?? state.analysis.activeRunId,
          agentResult: result,
          agentLoading: false
        }
      }),
      "agent-service:stream-end"
    );
    return result;
  }

}

function stringContent(value: unknown): string {
  return typeof value === "string" ? value.trim() : "";
}

function objectContent(value: unknown): Record<string, unknown> {
  return isRecord(value) ? value : {};
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isChartLike(value: Record<string, unknown>): boolean {
  return typeof value.kind === "string" && (Array.isArray(value.points) || Array.isArray(value.rows) || Array.isArray(value.series));
}
