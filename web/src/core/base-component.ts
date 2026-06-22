import { EventBus, getEventBus } from "./event-bus";
import { Store, getStore } from "./store";
import type { EventListener, Unsubscribe } from "../types/events";

export abstract class BaseComponent extends HTMLElement {
  protected readonly eventBus: EventBus;
  protected readonly store: Store;
  protected readonly root: ShadowRoot;
  private readonly subscriptions: Unsubscribe[] = [];

  constructor() {
    super();
    this.eventBus = getEventBus();
    this.store = getStore();
    this.root = this.attachShadow({ mode: "open" });
  }

  connectedCallback(): void {
    this.render();
    this.attachEventListeners();
  }

  disconnectedCallback(): void {
    for (const unsubscribe of this.subscriptions.splice(0)) {
      unsubscribe();
    }
    this.cleanup();
  }

  protected abstract render(): void;

  protected attachEventListeners(): void {}

  protected cleanup(): void {}

  protected emit<TPayload = unknown>(type: string, payload: TPayload): void {
    this.eventBus.publish({
      type,
      payload,
      timestamp: Date.now(),
      source: this.tagName.toLowerCase()
    });
  }

  protected subscribe<TPayload = unknown>(type: string, listener: EventListener<TPayload>): void {
    this.subscriptions.push(this.eventBus.subscribe(type, listener));
  }
}
