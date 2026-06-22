export interface HealthResponse {
  status: string;
  summary_path: string;
  summary_exists: boolean;
  search_index_path: string;
  search_index_exists: boolean;
  vector_index_path: string;
  vector_index_exists: boolean;
  sessions_path: string;
  sessions_exists: boolean;
}

export interface SummaryResponse {
  relationship_profile?: Record<string, unknown>;
  session_count?: number;
  fast_batches?: number;
  lowfreq_findings_count?: number;
  merged_lowfreq_events_count?: number;
  average_scores?: Record<string, number>;
  flag_counts?: Record<string, number>;
  finding_counts?: Record<string, number>;
  resolution_counts?: Record<string, number>;
}

export type SessionOrderBy =
  | "time"
  | "session_id"
  | "coldness_score"
  | "sweetness_score"
  | "care_score"
  | "user_a_emotion_score"
  | "user_b_emotion_score";

export interface SessionSummary {
  session_id: number;
  start_time?: string;
  end_time?: string;
  message_count?: number;
  vibe?: string;
  flags?: string[];
  sweetness_score?: number;
  care_score?: number;
  coldness_score?: number;
  user_a_emotion_score?: number;
  user_b_emotion_score?: number;
}

export interface SessionsResponse {
  total: number;
  limit: number;
  offset: number;
  sessions: SessionSummary[];
}

export interface SessionMessage {
  message_id?: string;
  time?: string;
  sender?: string;
  kind?: string;
  text?: string;
  transcript_text?: string;
  media_url?: string;
  media_name?: string;
  duration_ms?: number;
}

export interface LowFrequencyFinding {
  event_id?: string;
  session_id?: number;
  start_session_id?: number;
  end_session_id?: number;
  start_time?: string;
  end_time?: string;
  message_count?: number;
  finding_type?: string;
  title?: string;
  summary?: string;
  severity?: number;
  resolution_state?: string;
}

export interface FindingsResponse {
  total: number;
  limit: number;
  offset: number;
  findings: LowFrequencyFinding[];
}

export type TrendMetric =
  | "user_a_emotion_score"
  | "user_b_emotion_score"
  | "sweetness_score"
  | "care_score"
  | "coldness_score";

export interface TrendPoint {
  session_id?: number;
  session_ids?: number[];
  start_time?: string;
  end_time?: string;
  date?: string;
  x: number;
  value: number;
  session_count?: number;
}

export interface TimeseriesResponse {
  metric: TrendMetric;
  bucket: "raw" | "day";
  points: TrendPoint[];
}

export interface SearchResult {
  session_id?: number | null;
  chunk_id?: string;
  chunk_type?: string;
  doc_type?: string;
  score?: number;
  text?: string;
  snippet?: string;
  start_time?: string;
  end_time?: string;
  metadata?: Record<string, unknown>;
}

export interface SearchResponse {
  query: string;
  results: SearchResult[];
  meta?: Record<string, unknown>;
}

export interface AgentMessage {
  role: "user" | "assistant" | string;
  content: string;
  followups?: string[];
}

export interface AgentChart {
  kind?: string;
  title?: string;
  note?: string;
  points?: Array<Record<string, unknown>>;
  rows?: Array<Record<string, unknown>>;
  series?: Array<Record<string, unknown>>;
}

export interface AgentChatResponse {
  run_id?: string;
  source?: string;
  answer?: string;
  workspace_answer?: string | string[];
  messages?: AgentMessage[];
  followups?: string[];
  charts?: AgentChart[];
  evidence?: SearchResult[];
  evidence_summary?: Record<string, unknown>;
  tools_used?: string[];
  safety?: Record<string, unknown>;
  rag_meta?: Record<string, unknown>;
}

export interface AgentRunSummary {
  run_id: string;
  created_at?: string;
  task?: string;
  source?: string;
}

export interface AgentRunsResponse {
  runs: AgentRunSummary[];
}

export interface AgentRuntimeEvent {
  event: string;
  request_id?: string;
  status?: string;
  content?: string;
  message?: {
    type?: string;
    content?: string | Record<string, unknown>;
    timestamp?: number;
    metadata?: Record<string, unknown>;
  };
}

export interface AgentConfigResponse {
  soul_md: string;
  user_md: string;
  soul_template: string;
  soul_templates: Record<string, string>;
  ui?: {
    app_icon?: string;
    app_icon_default?: string;
    app_icon_options?: string[];
  };
  models?: {
    text_provider?: string;
    text_model?: string;
    image_provider?: string;
    image_model?: string;
    agent_provider?: string;
    agent_model?: string;
    personality_provider?: string;
    personality_model?: string;
    pk_provider?: string;
    pk_model?: string;
    embedding_model?: string;
  };
  provider_options?: Array<{ value: string; label: string }>;
  llm_model_options?: string[];
  image_model_options?: string[];
  embedding_model_options?: string[];
  paths?: Record<string, string>;
}

export interface PkEvaluation {
  support_score?: number;
  participant_a_case?: string;
  participant_b_case?: string;
  male_case?: string;
  female_case?: string;
  common_ground?: string;
  next_step?: string;
  suggested_message?: string;
  [key: string]: unknown;
}

export interface PkResponse {
  session_id?: string | null;
  source?: string;
  input_count?: number;
  round_count?: number;
  round?: Record<string, unknown>;
  evaluation?: PkEvaluation;
  evidence?: SearchResult[];
  evidence_summary?: Record<string, unknown>;
}

export interface PkSessionSummary {
  session_id: string;
  created_at?: string;
  updated_at?: string;
  perspective?: string;
  round_count?: number;
  input_count?: number;
  title?: string;
  latest_evaluation?: PkEvaluation;
}

export interface PkSessionsResponse {
  sessions: PkSessionSummary[];
}

export interface PkRuntimeEvent {
  event: string;
  request_id?: string;
  action?: string;
  status?: string;
  content?: string;
  result?: PkResponse;
}

export interface PersonalityResponse {
  mode?: string;
  mode_label?: string;
  source?: string;
  answer?: string;
  suggested_reply?: string;
  analysis?: string;
  messages?: AgentMessage[];
  evidence?: SearchResult[];
  evidence_summary?: Record<string, unknown>;
  safety?: Record<string, unknown>;
  rag_meta?: Record<string, unknown>;
}

export interface TraitNode {
  trait_id: string;
  label: string;
  side: string;
  keywords?: string[];
  event_count?: number;
  weight?: number;
}

export interface TraitEventNode {
  event_id: string;
  title?: string;
  summary?: string;
  finding_type?: string;
  severity?: number;
  resolution_state?: string;
  session_ids?: number[];
  start_session_id?: number;
  end_session_id?: number;
  start_time?: string;
  end_time?: string;
}

export interface TraitEventLink {
  event_id: string;
  trait_id: string;
  side: string;
  relevance: number;
}

export interface TraitGraphResponse {
  relationship_profile?: Record<string, unknown>;
  participant_a_traits: TraitNode[];
  participant_b_traits: TraitNode[];
  events: TraitEventNode[];
  links: TraitEventLink[];
  meta?: Record<string, unknown>;
}

export interface MessageSessionSource {
  requested_session_id: number;
  source_session_id?: number | null;
  match_strategy: string;
  source_start_time?: string;
  source_end_time?: string;
  warning?: string;
}

export interface SessionDetailResponse {
  session: SessionSummary;
  lowfreq_findings: LowFrequencyFinding[];
  lowfreq_events: LowFrequencyFinding[];
  messages: SessionMessage[];
  message_session?: MessageSessionSource;
}
