from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class Sender(StrEnum):
    USER_A = "USER_A"
    USER_B = "USER_B"
    SYSTEM = "SYSTEM"
    UNKNOWN = "UNKNOWN"


class MessageKind(StrEnum):
    TEXT = "text"
    VOICE = "voice"
    IMAGE = "image"
    EMOJI = "emoji"
    VIDEO = "video"
    FILE = "file"
    SYSTEM = "system"
    OTHER = "other"


class MetricSubject(StrEnum):
    USER_A = "USER_A"
    USER_B = "USER_B"
    RELATIONSHIP = "RELATIONSHIP"


class Valence(StrEnum):
    POSITIVE = "positive"
    NEUTRAL = "neutral"
    NEGATIVE = "negative"
    MIXED = "mixed"


class EventType(StrEnum):
    DAILY_LIFE = "daily_life"
    CARE = "care"
    SUPPORT = "support"
    REPAIR = "repair"
    CONFLICT = "conflict"
    COLD_WAR = "cold_war"
    COMMITMENT = "commitment"
    FUTURE_PLAN = "future_plan"
    FAMILY = "family"
    MONEY = "money"
    INTIMACY = "intimacy"
    MILESTONE = "milestone"
    BOUNDARY = "boundary"
    OTHER = "other"


class TraitCategory(StrEnum):
    ATTACHMENT = "attachment"
    COMMUNICATION = "communication"
    INITIATIVE = "initiative"
    EMOTIONAL_REGULATION = "emotional_regulation"
    RESPONSIBILITY = "responsibility"
    DEPENDENCY = "dependency"
    CONTROL = "control"
    AVOIDANCE = "avoidance"
    SUPPORT = "support"
    TRUST = "trust"
    COMMITMENT = "commitment"
    OTHER = "other"


class RawMessage(BaseModel):
    """Subset of WeFlow message fields used by import/backfill code."""

    model_config = ConfigDict(extra="allow")

    localId: int
    formattedTime: str | None = None
    type: str | None = None
    localType: int | None = None
    content: str | None = None
    isSend: int | None = None


class VoiceTranscript(BaseModel):
    filename: str
    text: str


class RedactionStats(BaseModel):
    messages_seen: int = 0
    replacements: int = 0
    placeholder_count: int = 0


class CleanMessage(BaseModel):
    message_id: str
    time: datetime
    sender: Sender
    kind: MessageKind
    text: str
    transcript_text: str | None = None
    source_type: str | None = None
    media_path: str | None = None
    thumb_path: str | None = None
    media_url: str | None = None
    media_name: str | None = None
    duration_ms: int | None = None
    evidence_ref: str


class Session(BaseModel):
    session_id: int
    start_time: datetime
    end_time: datetime
    message_count: int
    messages: list[CleanMessage]


class EvidenceRef(BaseModel):
    message_id: str | None = None
    session_id: int | None = None
    sender: Sender | None = None
    quote: str | None = None
    reason: str | None = None


class MetricPoint(BaseModel):
    name: str
    subject: MetricSubject = MetricSubject.RELATIONSHIP
    value: float = Field(ge=0, le=100)
    confidence: float = Field(ge=0, le=1)
    rationale: str | None = None
    evidence_refs: list[EvidenceRef] = Field(default_factory=list)


class InteractionObservation(BaseModel):
    label: str
    description: str
    actors: list[Sender] = Field(default_factory=list)
    valence: Valence = Valence.NEUTRAL
    intensity: float = Field(ge=0, le=100)
    confidence: float = Field(ge=0, le=1)
    evidence_refs: list[EvidenceRef] = Field(default_factory=list)


class SessionHighFrequency(BaseModel):
    session_id: int
    interaction_vibe: str
    user_a_emotion_score: MetricPoint
    user_b_emotion_score: MetricPoint
    sweetness_score: MetricPoint
    ritual_score: MetricPoint
    care_score: MetricPoint
    coldness_score: MetricPoint
    sweet_moments: list[InteractionObservation] = Field(default_factory=list)
    daily_rituals: list[InteractionObservation] = Field(default_factory=list)
    care_actions: list[InteractionObservation] = Field(default_factory=list)
    cold_or_avoidant_signals: list[InteractionObservation] = Field(default_factory=list)


class TraitUpdate(BaseModel):
    person: Sender
    category: TraitCategory = TraitCategory.OTHER
    trait: str
    score: float = Field(ge=0, le=100)
    delta: float | None = None
    rationale: str
    confidence: float = Field(ge=0, le=1)
    evidence_refs: list[EvidenceRef] = Field(default_factory=list)


class RelationshipEvent(BaseModel):
    event_id: str
    event_type: EventType
    title: str
    summary: str
    session_ids: list[int] = Field(default_factory=list)
    start_time: datetime | None = None
    end_time: datetime | None = None
    participants: list[Sender] = Field(default_factory=list)
    impact_score: float | None = Field(default=None, ge=-100, le=100)
    confidence: float = Field(default=0.5, ge=0, le=1)
    evidence_refs: list[EvidenceRef] = Field(default_factory=list)


class DailyEvent(RelationshipEvent):
    user_a_behavior: str | None = None
    user_b_behavior: str | None = None
    inferred_traits: list[TraitUpdate] = Field(default_factory=list)


class LowFrequencyEvent(RelationshipEvent):
    severity: float = Field(ge=0, le=100)
    core_issue: str | None = None
    user_a_need: str | None = None
    user_b_need: str | None = None
    current_resolution: Literal["none", "partial", "resolved", "unknown"] = "unknown"


class TraitEventLink(BaseModel):
    event_id: str
    person: Sender
    trait: str
    intensity: float = Field(ge=0, le=1)
    evidence_refs: list[EvidenceRef] = Field(default_factory=list)


class OngoingEvent(BaseModel):
    event_id: str
    title: str
    latest_development: str
    status: Literal["open", "resolved", "stale"] = "open"
    next_watch_points: list[str] = Field(default_factory=list)
    evidence_refs: list[EvidenceRef] = Field(default_factory=list)


class RagQuery(BaseModel):
    query: str
    reason: str
    priority: Literal["low", "medium", "high"] = "medium"
    time_hint: str | None = None
    session_id_upper_bound: int | None = None


class AnalysisResult(BaseModel):
    schema_version: Literal["analysis.v1"] = "analysis.v1"
    batch_id: str | None = None
    session_ids: list[int]
    high_freq: list[SessionHighFrequency] = Field(default_factory=list)
    mid_freq: list[DailyEvent] = Field(default_factory=list)
    low_freq: list[LowFrequencyEvent] = Field(default_factory=list)
    trait_updates: list[TraitUpdate] = Field(default_factory=list)
    relationship_metrics: list[MetricPoint] = Field(default_factory=list)
    links: list[TraitEventLink] = Field(default_factory=list)
    ongoing_events: list[OngoingEvent] = Field(default_factory=list)
    rag_queries: list[RagQuery] = Field(default_factory=list)
    global_summary_update: str
    uncertainty_notes: list[str] = Field(default_factory=list)


class CompactSessionAnalysis(BaseModel):
    session_id: int
    user_a_emotion_score: float = Field(ge=0, le=100)
    user_b_emotion_score: float = Field(ge=0, le=100)
    sweetness_score: float = Field(ge=0, le=100)
    care_score: float = Field(ge=0, le=100)
    coldness_score: float = Field(ge=0, le=100)
    interaction_vibe: str
    key_observations: list[str] = Field(default_factory=list)
    evidence_refs: list[EvidenceRef] = Field(default_factory=list)


class CompactAnalysisResult(BaseModel):
    schema_version: Literal["analysis.compact.v1"] = "analysis.compact.v1"
    batch_id: str | None = None
    session_ids: list[int]
    sessions: list[CompactSessionAnalysis] = Field(default_factory=list)
    events: list[DailyEvent | LowFrequencyEvent] = Field(default_factory=list)
    trait_updates: list[TraitUpdate] = Field(default_factory=list)
    relationship_metrics: list[MetricPoint] = Field(default_factory=list)
    ongoing_events: list[OngoingEvent] = Field(default_factory=list)
    rag_queries: list[RagQuery] = Field(default_factory=list)
    global_summary_update: str
    uncertainty_notes: list[str] = Field(default_factory=list)


class FastSessionAnalysis(BaseModel):
    session_id: int
    user_a_emotion_score: float = Field(ge=0, le=100)
    user_b_emotion_score: float = Field(ge=0, le=100)
    sweetness_score: float = Field(ge=0, le=100)
    care_score: float = Field(ge=0, le=100)
    coldness_score: float = Field(ge=0, le=100)
    vibe: str
    flags: list[Literal["conflict", "cold", "repair", "commitment", "future_plan", "support", "intimacy"]] = Field(
        default_factory=list
    )
    evidence_message_ids: list[str] = Field(default_factory=list)


class FastAnalysisResult(BaseModel):
    schema_version: Literal["analysis.fast.v1"] = "analysis.fast.v1"
    batch_id: str | None = None
    session_ids: list[int]
    sessions: list[FastSessionAnalysis] = Field(default_factory=list)


class LowFrequencyFinding(BaseModel):
    session_id: int
    finding_type: Literal["conflict", "cold", "repair", "commitment", "future_plan", "boundary", "risk", "other"]
    title: str
    summary: str
    severity: float = Field(ge=0, le=100)
    user_a_need: str | None = None
    user_b_need: str | None = None
    resolution_state: Literal["none", "partial", "resolved", "unknown"] = "unknown"
    evidence_message_ids: list[str] = Field(default_factory=list)


class LowFrequencyAnalysisResult(BaseModel):
    schema_version: Literal["analysis.lowfreq.v1"] = "analysis.lowfreq.v1"
    batch_id: str | None = None
    session_ids: list[int]
    findings: list[LowFrequencyFinding] = Field(default_factory=list)


class MergedLowFrequencyEvent(BaseModel):
    event_id: str | None = None
    finding_type: Literal["conflict", "cold", "repair", "commitment", "future_plan", "boundary", "risk", "other"]
    title: str
    summary: str
    severity: float = Field(ge=0, le=100)
    user_a_need: str | None = None
    user_b_need: str | None = None
    resolution_state: Literal["none", "partial", "resolved", "unknown"] = "unknown"
    session_ids: list[int] = Field(default_factory=list)
    source_finding_ids: list[str] = Field(default_factory=list)
    evidence_message_ids: list[str] = Field(default_factory=list)
    merge_reason: str | None = None


class LowFrequencyMergeResult(BaseModel):
    schema_version: Literal["analysis.lowfreq_merge.v1"] = "analysis.lowfreq_merge.v1"
    events: list[MergedLowFrequencyEvent] = Field(default_factory=list)


class Checkpoint(BaseModel):
    last_session_id: int
    global_summary: str
    trait_state: dict[str, Any] = Field(default_factory=dict)
    ongoing_events: list[OngoingEvent] = Field(default_factory=list)
    event_index: dict[str, RelationshipEvent | DailyEvent | LowFrequencyEvent] = Field(default_factory=dict)
    metric_series: dict[str, list[MetricPoint]] = Field(default_factory=dict)


class RagChunk(BaseModel):
    chunk_id: str
    session_id: int | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None
    chunk_type: Literal["raw", "event", "metric", "summary"]
    text: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class AgentArtifactPage(BaseModel):
    model_config = ConfigDict(extra="allow")

    page_no: int
    title: str | None = None
    status: Literal["pending", "running", "completed", "failed"] = "pending"
    image_url: str | None = None
    caption: str | None = None
    error: str | None = None
    evidence_summary: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class AgentArtifact(BaseModel):
    model_config = ConfigDict(extra="allow")

    schema_version: Literal["agent_artifact.v1"] = "agent_artifact.v1"
    artifact_id: str
    artifact_type: Literal[
        "chart",
        "evidence_list",
        "image",
        "report",
        "comic_book",
        "slide_deck",
        "pptx_export",
    ]
    title: str | None = None
    status: Literal["pending", "running", "completed", "failed"] = "completed"
    run_id: str | None = None
    tool_name: str | None = None
    created_at: str | None = None
    updated_at: str | None = None
    error: str | None = None
    content: dict[str, Any] = Field(default_factory=dict)
    pages: list[AgentArtifactPage] = Field(default_factory=list)
    safety: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class FinalAgentResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    schema_version: Literal["agent_final_response.v1"] = "agent_final_response.v1"
    run_id: str
    source: str = "v2"
    answer: str
    workspace_answer: str | None = None
    messages: list[dict[str, Any]] = Field(default_factory=list)
    runtime_messages: list[dict[str, Any]] = Field(default_factory=list)
    activity: list[dict[str, Any]] = Field(default_factory=list)
    followups: list[str] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)
    artifacts: list[dict[str, Any]] = Field(default_factory=list)
    charts: list[dict[str, Any]] = Field(default_factory=list)
    images: list[dict[str, Any]] = Field(default_factory=list)
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    evidence_summary: dict[str, Any] = Field(default_factory=dict)
    tools_used: list[str] = Field(default_factory=list)
    safety: dict[str, Any] = Field(default_factory=dict)
    rag_meta: dict[str, Any] = Field(default_factory=dict)
    intermediate_outputs: list[dict[str, Any]] = Field(default_factory=list)
    status: Literal["completed", "failed"] = "completed"
    error: str | None = None
