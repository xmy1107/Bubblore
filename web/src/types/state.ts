import type {
  LowFrequencyFinding,
  SessionDetailResponse,
  SessionOrderBy,
  SessionSummary,
  SummaryResponse,
  TimeseriesResponse,
  TrendMetric
} from "./api";
import type { AgentChatResponse, AgentMessage, AgentRunSummary, AgentRuntimeEvent, SearchResult } from "./api";
import type { PersonalityResponse, PkResponse, PkRuntimeEvent, PkSessionSummary } from "./api";
import type { TraitGraphResponse } from "./api";

export interface OverviewState {
  sessions: SessionSummary[];
  selectedSession: SessionDetailResponse | null;
  selectedSessionId: number | null;
  total: number;
  limit: number;
  offset: number;
  hasMore: boolean;
  loading: boolean;
  loadingMore: boolean;
  detailLoading: boolean;
  error: string | null;
  summary: SummaryResponse | null;
  findings: LowFrequencyFinding[];
  findingTotal: number;
  findingLoading: boolean;
  findingFilters: {
    findingType: string;
    minSeverity: number;
  };
  trend: TimeseriesResponse | null;
  trendMetric: TrendMetric;
  trendLoading: boolean;
  filters: {
    flag: string;
    orderBy: SessionOrderBy;
    descending: boolean;
  };
}

export interface AnalysisState {
  query: string;
  searchType: string;
  searchResults: SearchResult[];
  searchLoading: boolean;
  searchError: string | null;
  messages: AgentMessage[];
  activeRunId: string | null;
  agentLoading: boolean;
  agentResult: AgentChatResponse | null;
  agentEvents: AgentRuntimeEvent[];
  agentRuns: AgentRunSummary[];
  agentRunsLoading: boolean;
  agentError: string | null;
}

export interface PkState {
  activeSessionId: string | null;
  perspective: string;
  loading: boolean;
  result: PkResponse | null;
  events: PkRuntimeEvent[];
  sessions: PkSessionSummary[];
  sessionsLoading: boolean;
  error: string | null;
}

export interface PersonalityState {
  mode: string;
  messages: AgentMessage[];
  loading: boolean;
  result: PersonalityResponse | null;
  error: string | null;
}

export interface MapState {
  selectedEventId: string | null;
  graph: TraitGraphResponse | null;
  minSeverity: number;
  loading: boolean;
  error: string | null;
}

export interface StoreState {
  profile: Record<string, unknown> | null;
  currentPage: string;
  overview: OverviewState;
  analysis: AnalysisState;
  pk: PkState;
  personality: PersonalityState;
  map: MapState;
}

export const defaultState: StoreState = {
  profile: null,
  currentPage: "overview",
  overview: {
    sessions: [],
    selectedSession: null,
    selectedSessionId: null,
    total: 0,
    limit: 50,
    offset: 0,
    hasMore: false,
    loading: false,
    loadingMore: false,
    detailLoading: false,
    error: null,
    summary: null,
    findings: [],
    findingTotal: 0,
    findingLoading: false,
    findingFilters: {
      findingType: "",
      minSeverity: 75
    },
    trend: null,
    trendMetric: "sweetness_score",
    trendLoading: false,
    filters: {
      flag: "",
      orderBy: "session_id",
      descending: false
    }
  },
  analysis: {
    query: "",
    searchType: "",
    searchResults: [],
    searchLoading: false,
    searchError: null,
    messages: [],
    activeRunId: null,
    agentLoading: false,
    agentResult: null,
    agentEvents: [],
    agentRuns: [],
    agentRunsLoading: false,
    agentError: null
  },
  pk: {
    activeSessionId: null,
    perspective: "joint",
    loading: false,
    result: null,
    events: [],
    sessions: [],
    sessionsLoading: false,
    error: null
  },
  personality: {
    mode: "incendiary",
    messages: [],
    loading: false,
    result: null,
    error: null
  },
  map: {
    selectedEventId: null,
    graph: null,
    minSeverity: 75,
    loading: false,
    error: null
  }
};
