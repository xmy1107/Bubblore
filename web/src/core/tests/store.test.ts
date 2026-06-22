import { describe, expect, it, vi } from "vitest";

import { EventBus } from "../event-bus";
import { Store } from "../store";
import { EventType } from "../../types/events";

class MemoryStorage implements Storage {
  private readonly values = new Map<string, string>();

  get length(): number {
    return this.values.size;
  }

  clear(): void {
    this.values.clear();
  }

  getItem(key: string): string | null {
    return this.values.get(key) ?? null;
  }

  key(index: number): string | null {
    return [...this.values.keys()][index] ?? null;
  }

  removeItem(key: string): void {
    this.values.delete(key);
  }

  setItem(key: string, value: string): void {
    this.values.set(key, value);
  }
}

describe("Store", () => {
  it("updates state and emits change events", () => {
    const bus = new EventBus();
    const listener = vi.fn();
    bus.subscribe(EventType.StateChanged, listener);
    const store = new Store({ eventBus: bus, storage: new MemoryStorage() });

    store.setPage("query", "test");

    expect(store.select((state) => state.currentPage)).toBe("query");
    expect(listener).toHaveBeenCalledOnce();
    expect(listener.mock.calls[0][0].source).toBe("test");
  });

  it("persists and restores state", () => {
    const storage = new MemoryStorage();
    const store = new Store({ storage, storageKey: "state" });
    store.setPage("agent");
    store.persist();

    const restored = new Store({ storage, storageKey: "state" });
    restored.restore();

    expect(restored.select((state) => state.currentPage)).toBe("agent");
  });
});
