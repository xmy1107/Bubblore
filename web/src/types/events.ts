export enum EventType {
  StateChanged = "state:changed",
  NavigationChanged = "nav:changed",
  SessionSelected = "session:selected",
  SessionLoaded = "session:loaded",
  SessionDetailLoaded = "session:detail_loaded",
  AgentMessageStart = "agent:message_start",
  AgentMessageUpdate = "agent:message_update",
  AgentMessageEnd = "agent:message_end",
  ErrorOccurred = "error:occurred"
}

export interface AppEvent<TPayload = unknown> {
  type: EventType | string;
  payload: TPayload;
  timestamp: number;
  source?: string;
}

export type EventListener<TPayload = unknown> = (event: AppEvent<TPayload>) => void | Promise<void>;

export type Unsubscribe = () => void;
