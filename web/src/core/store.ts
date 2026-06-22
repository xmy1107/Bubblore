import { EventBus, getEventBus } from "./event-bus";
import { EventType } from "../types/events";
import { defaultState, type StoreState } from "../types/state";

type StateListener = (state: StoreState) => void;

export interface StoreOptions {
  eventBus?: EventBus;
  initialState?: StoreState;
  storage?: Storage;
  storageKey?: string;
}

export class Store {
  private state: StoreState;
  private readonly eventBus: EventBus;
  private readonly listeners = new Set<StateListener>();
  private readonly storage?: Storage;
  private readonly storageKey: string;

  constructor(options: StoreOptions = {}) {
    this.eventBus = options.eventBus ?? getEventBus();
    this.state = structuredClone(options.initialState ?? defaultState);
    this.storage = options.storage ?? safeLocalStorage();
    this.storageKey = options.storageKey ?? "wechat-ai:frontend-state";
  }

  getSnapshot(): StoreState {
    return structuredClone(this.state);
  }

  select<TResult>(selector: (state: StoreState) => TResult): TResult {
    return selector(this.getSnapshot());
  }

  subscribe(listener: StateListener): () => void {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  update(updater: (state: StoreState) => StoreState, source = "store"): StoreState {
    this.state = updater(this.getSnapshot());
    this.emitChange(source);
    return this.getSnapshot();
  }

  setPage(page: string, source = "store"): void {
    this.update(
      (state) => ({
        ...state,
        currentPage: page
      }),
      source
    );
  }

  persist(): void {
    this.storage?.setItem(this.storageKey, JSON.stringify(this.state));
  }

  restore(): StoreState {
    const raw = this.storage?.getItem(this.storageKey);
    if (!raw) {
      return this.getSnapshot();
    }

    const parsed = JSON.parse(raw) as Partial<StoreState>;
    this.state = {
      ...structuredClone(defaultState),
      ...parsed
    };
    this.emitChange("store:restore");
    return this.getSnapshot();
  }

  private emitChange(source: string): void {
    const snapshot = this.getSnapshot();
    for (const listener of [...this.listeners]) {
      listener(snapshot);
    }
    this.eventBus.publish({
      type: EventType.StateChanged,
      payload: snapshot,
      timestamp: Date.now(),
      source
    });
  }
}

function safeLocalStorage(): Storage | undefined {
  try {
    return globalThis.localStorage;
  } catch {
    return undefined;
  }
}

const appStore = new Store();

export function getStore(): Store {
  return appStore;
}
