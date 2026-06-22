import { EventBus, getEventBus } from "./event-bus";
import { EventType } from "../types/events";

export interface RequestOptions extends RequestInit {
  params?: Record<string, string | number | boolean | null | undefined>;
}

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly path: string,
    message: string
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export class ApiClient {
  constructor(
    private readonly baseUrl = "",
    private readonly eventBus: EventBus = getEventBus()
  ) {}

  async get<TResponse>(path: string, options: RequestOptions = {}): Promise<TResponse> {
    return this.request<TResponse>(path, {
      ...options,
      method: "GET"
    });
  }

  async post<TResponse>(path: string, body?: unknown, options: RequestOptions = {}): Promise<TResponse> {
    return this.request<TResponse>(path, {
      ...options,
      method: "POST",
      body: body === undefined ? options.body : JSON.stringify(body)
    });
  }

  async delete<TResponse>(path: string, options: RequestOptions = {}): Promise<TResponse> {
    return this.request<TResponse>(path, {
      ...options,
      method: "DELETE"
    });
  }

  async *postNdjson<TResponse>(path: string, body?: unknown, options: RequestOptions = {}): AsyncIterable<TResponse> {
    const url = this.buildUrl(path, options.params);
    const headers = new Headers(options.headers);
    headers.set("Content-Type", "application/json");
    try {
      const response = await fetch(url, {
        ...options,
        method: "POST",
        headers,
        body: body === undefined ? options.body : JSON.stringify(body)
      });
      if (!response.ok) {
        throw new ApiError(response.status, path, await response.text());
      }
      if (!response.body) {
        return;
      }
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() ?? "";
        for (const line of lines) {
          const trimmed = line.trim();
          if (trimmed) {
            yield JSON.parse(trimmed) as TResponse;
          }
        }
      }
      buffer += decoder.decode();
      const trimmed = buffer.trim();
      if (trimmed) {
        yield JSON.parse(trimmed) as TResponse;
      }
    } catch (error) {
      this.eventBus.publish({
        type: EventType.ErrorOccurred,
        payload: {
          path,
          message: error instanceof Error ? error.message : String(error)
        },
        timestamp: Date.now(),
        source: "api-client"
      });
      throw error;
    }
  }

  async request<TResponse>(path: string, options: RequestOptions = {}): Promise<TResponse> {
    const url = this.buildUrl(path, options.params);
    const headers = new Headers(options.headers);
    if (options.body !== undefined && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }

    try {
      const response = await fetch(url, {
        ...options,
        headers
      });

      if (!response.ok) {
        throw new ApiError(response.status, path, await response.text());
      }

      if (response.status === 204) {
        return undefined as TResponse;
      }

      return (await response.json()) as TResponse;
    } catch (error) {
      this.eventBus.publish({
        type: EventType.ErrorOccurred,
        payload: {
          path,
          message: error instanceof Error ? error.message : String(error)
        },
        timestamp: Date.now(),
        source: "api-client"
      });
      throw error;
    }
  }

  private buildUrl(path: string, params?: RequestOptions["params"]): string {
    const url = new URL(path, this.baseUrl || globalThis.location?.origin || "http://localhost");
    for (const [key, value] of Object.entries(params ?? {})) {
      if (value !== null && value !== undefined && value !== "") {
        url.searchParams.set(key, String(value));
      }
    }
    return this.baseUrl ? url.toString() : `${url.pathname}${url.search}`;
  }
}

const appApiClient = new ApiClient();

export function getApiClient(): ApiClient {
  return appApiClient;
}
