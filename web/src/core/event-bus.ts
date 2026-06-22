import type { AppEvent, EventListener, Unsubscribe } from "../types/events";

export class EventBus {
  private readonly listeners = new Map<string, Set<EventListener>>();

  subscribe<TPayload = unknown>(type: string, listener: EventListener<TPayload>): Unsubscribe {
    const typedListener = listener as EventListener;
    const listenersForType = this.listeners.get(type) ?? new Set<EventListener>();
    listenersForType.add(typedListener);
    this.listeners.set(type, listenersForType);

    return () => {
      listenersForType.delete(typedListener);
      if (listenersForType.size === 0) {
        this.listeners.delete(type);
      }
    };
  }

  publish<TPayload = unknown>(event: AppEvent<TPayload>): void {
    const listenersForType = this.listeners.get(event.type);
    if (!listenersForType) {
      return;
    }

    for (const listener of [...listenersForType]) {
      void listener(event);
    }
  }

  listenerCount(type?: string): number {
    if (type) {
      return this.listeners.get(type)?.size ?? 0;
    }
    return [...this.listeners.values()].reduce((count, listeners) => count + listeners.size, 0);
  }

  clear(): void {
    this.listeners.clear();
  }
}

const appEventBus = new EventBus();

export function getEventBus(): EventBus {
  return appEventBus;
}
