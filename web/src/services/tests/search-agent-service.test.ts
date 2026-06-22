import { describe, expect, it, vi } from "vitest";

import { ApiClient } from "../../core/api-client";
import { Store } from "../../core/store";
import { AgentService } from "../agent-service";
import { SearchService } from "../search-service";
import type { AgentChatResponse, AgentRuntimeEvent, AgentRunsResponse, SearchResponse } from "../../types/api";

describe("SearchService", () => {
  it("queries vector rag and stores results", async () => {
    const payload: SearchResponse = {
      query: "冷淡",
      results: [{ session_id: 1, text: "冷淡之后修复" }]
    };
    const apiClient = { get: vi.fn().mockResolvedValue(payload) } as unknown as ApiClient;
    const store = new Store({ storage: undefined });
    const service = new SearchService(apiClient, store);

    await service.query({ query: "冷淡", chunkType: "message_window" });

    expect(apiClient.get).toHaveBeenCalledWith("/api/vector-rag/query", {
      params: {
        query: "冷淡",
        limit: 30,
        chunk_type: "message_window"
      }
    });
    expect(store.select((state) => state.analysis.searchResults)).toEqual(payload.results);
  });
});

describe("AgentService", () => {
  it("streams runtime events and stores the final response", async () => {
    async function* streamEvents(): AsyncIterable<AgentRuntimeEvent> {
      yield { event: "agent.message.update", request_id: "req1", message: { type: "thinking", content: "开始运行 Agent" } };
      yield { event: "agent.message.update", request_id: "req1", message: { type: "tool_call", content: { tool: "search_chat_history", arguments: { query: "冷淡" } } } };
      yield {
        event: "agent.message.update",
        request_id: "req1",
        message: {
          type: "tool_result",
          content: {
            tool: "search_chat_history",
            success: true,
            data: {
              count: 1,
              results: [{ session_id: 7, chunk_type: "message_window", text: "证据片段" }]
            }
          }
        }
      };
      yield { event: "agent.message.update", request_id: "req1", message: { type: "text", content: "回答" } };
      yield { event: "agent.run.end", request_id: "req1", status: "ok" };
    }
    const apiClient = {
      postNdjson: vi.fn(() => streamEvents()),
      post: vi.fn()
    } as unknown as ApiClient;
    const store = new Store({ storage: undefined });
    const service = new AgentService(apiClient, store);

    const payload = await service.sendMessage("分析冷淡");

    expect(apiClient.postNdjson).toHaveBeenCalledWith("/api/agent/run-v2-events", { input: "分析冷淡" });
    expect(apiClient.post).not.toHaveBeenCalled();
    expect(payload).toMatchObject({
      run_id: "req1",
      source: "runtime_stream",
      answer: "回答",
      tools_used: ["search_chat_history"]
    });
    expect(store.select((state) => state.analysis.activeRunId)).toBe("req1");
    expect(store.select((state) => state.analysis.messages)).toEqual([
      { role: "user", content: "分析冷淡" },
      { role: "assistant", content: "回答" }
    ]);
    expect(store.select((state) => state.analysis.agentEvents)).toHaveLength(5);
    expect(store.select((state) => state.analysis.agentResult?.evidence?.[0]?.session_id)).toBe(7);
  });

  it("falls back to the persisted chat endpoint when streaming fails", async () => {
    async function* failedStream(): AsyncIterable<AgentRuntimeEvent> {
      throw new Error("stream down");
    }
    const payload: AgentChatResponse = {
      run_id: "run1",
      answer: "回答",
      messages: [
        { role: "user", content: "分析冷淡" },
        { role: "assistant", content: "回答" }
      ]
    };
    const apiClient = {
      postNdjson: vi.fn(() => failedStream()),
      post: vi.fn().mockResolvedValue(payload)
    } as unknown as ApiClient;
    const store = new Store({ storage: undefined });
    const service = new AgentService(apiClient, store);

    await service.sendMessage("分析冷淡");

    expect(apiClient.post).toHaveBeenCalledWith("/api/agent/chat", {
      messages: [{ role: "user", content: "分析冷淡" }],
      run_id: null,
      limit: 8,
      use_llm: true
    });
    expect(store.select((state) => state.analysis.activeRunId)).toBe("run1");
    expect(store.select((state) => state.analysis.messages)).toEqual(payload.messages);
  });

  it("loads and deletes persisted agent runs", async () => {
    const runs: AgentRunsResponse = {
      runs: [{ run_id: "run1", task: "冷淡复盘", source: "local", created_at: "2025-01-01T10:00:00" }]
    };
    const detail: AgentChatResponse = {
      run_id: "run1",
      answer: "回答",
      messages: [{ role: "assistant", content: "回答" }]
    };
    const apiClient = {
      get: vi.fn().mockResolvedValueOnce(runs).mockResolvedValueOnce(detail),
      delete: vi.fn().mockResolvedValue({ deleted: true, run_id: "run1" })
    } as unknown as ApiClient;
    const store = new Store({ storage: undefined });
    const service = new AgentService(apiClient, store);

    await service.loadRuns();
    await service.loadRun("run1");
    await service.deleteRun("run1");

    expect(apiClient.get).toHaveBeenNthCalledWith(1, "/api/agent/runs", { params: { limit: 30 } });
    expect(apiClient.get).toHaveBeenNthCalledWith(2, "/api/agent/runs/run1");
    expect(apiClient.delete).toHaveBeenCalledWith("/api/agent/runs/run1");
    expect(store.select((state) => state.analysis.agentRuns)).toEqual([]);
    expect(store.select((state) => state.analysis.activeRunId)).toBeNull();
    expect(store.select((state) => state.analysis.agentResult)).toBeNull();
  });
});
