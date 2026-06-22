from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

from wechat_relationship_ai.privacy.display import display_payload, storage_text
from wechat_relationship_ai.agent.factory import build_default_tool_registry
from wechat_relationship_ai.infrastructure.env import load_env_file
from wechat_relationship_ai.domain.relationship_profile import load_relationship_profile, profile_from_payload
from wechat_relationship_ai.services.agent_service import AgentService
from wechat_relationship_ai.services.image_generation_service import ImageGenerationService
from wechat_relationship_ai.services.analysis_service import AnalysisService
from wechat_relationship_ai.services.media_service import MediaService
from wechat_relationship_ai.services.object_workspace_service import ObjectWorkspaceService, current_object_paths
from wechat_relationship_ai.services.personality_service import PersonalityService
from wechat_relationship_ai.services.pk_service import PkService
from wechat_relationship_ai.services.rag_search_service import RagSearchService
from wechat_relationship_ai.services.raw_text_context_service import RawTextContextService
from wechat_relationship_ai.services.session_service import SessionService
from wechat_relationship_ai.services.summary_service import SummaryService, path_info as service_path_info
from wechat_relationship_ai.services.trait_event_graph_service import TraitEventGraphService
from wechat_relationship_ai.stores.display_stores import DisplayMapStore, StorageMapStore
from wechat_relationship_ai.stores.index_stores import SearchIndexStore, VectorIndexStore
from wechat_relationship_ai.stores.media_stores import RawMediaStore, VoiceTranscriptStore
from wechat_relationship_ai.stores.run_stores import AgentRunStore, PkSessionStore
from wechat_relationship_ai.stores.session_store import SessionMessageStore
from wechat_relationship_ai.stores.summary_store import SummaryStore
from wechat_relationship_ai.stores.artifact_stores import AgentArtifactStore

DEFAULT_SUMMARY_PATH = Path("data/derived/analysis/analysis_summary.json")
DEFAULT_SEARCH_INDEX_PATH = Path("data/derived/rag/search_index.json")
DEFAULT_VECTOR_INDEX_PATH = Path("data/derived/rag/vector_index.jsonl")
DEFAULT_SESSIONS_PATH = Path("data/derived/sessions_redacted.json")
DEFAULT_RAW_DATA_PATH = Path("data/data.json")
DEFAULT_TRANSCRIPTS_PATH = Path("data/voice_transcriptions.jsonl")
DEFAULT_PK_RAW_OUTPUT_DIR = Path("data/derived/llm_raw_pk")
DEFAULT_AGENT_RAW_OUTPUT_DIR = Path("data/derived/llm_raw_agent")
DEFAULT_PERSONALITY_AGENT_RAW_OUTPUT_DIR = Path("data/derived/llm_raw_personality_agent")
DEFAULT_AGENT_RUN_DIR = Path("data/derived/agent_runs")
DEFAULT_AGENT_ARTIFACT_DIR = Path("data/derived/agent_artifacts")
DEFAULT_PK_SESSION_DIR = Path("data/derived/pk_sessions")
DEFAULT_GENERATED_IMAGE_DIR = Path("tmp/generated_images")
PROJECT_ROOT = Path(__file__).resolve().parents[3]
WEB_DIR = PROJECT_ROOT / "web"
load_env_file()


def get_summary_path() -> Path:
    if "WECHAT_AI_SUMMARY_PATH" in os.environ:
        return Path(os.environ["WECHAT_AI_SUMMARY_PATH"])
    paths = current_object_paths()
    return paths.summary if paths else DEFAULT_SUMMARY_PATH


def get_search_index_path() -> Path:
    if "WECHAT_AI_SEARCH_INDEX_PATH" in os.environ:
        return Path(os.environ["WECHAT_AI_SEARCH_INDEX_PATH"])
    paths = current_object_paths()
    return paths.search_index if paths else DEFAULT_SEARCH_INDEX_PATH


def get_vector_index_path() -> Path:
    if "WECHAT_AI_VECTOR_INDEX_PATH" in os.environ:
        return Path(os.environ["WECHAT_AI_VECTOR_INDEX_PATH"])
    paths = current_object_paths()
    return paths.vector_index if paths else DEFAULT_VECTOR_INDEX_PATH


def get_sessions_path() -> Path:
    if "WECHAT_AI_SESSIONS_PATH" in os.environ:
        return Path(os.environ["WECHAT_AI_SESSIONS_PATH"])
    paths = current_object_paths()
    return paths.sessions_redacted if paths else DEFAULT_SESSIONS_PATH


def get_raw_sessions_path() -> Path:
    paths = current_object_paths()
    return paths.sessions if paths else Path("data/derived/sessions.json")


def get_raw_data_path() -> Path:
    if "WECHAT_AI_RAW_DATA_PATH" in os.environ:
        return Path(os.environ["WECHAT_AI_RAW_DATA_PATH"])
    paths = current_object_paths()
    return paths.data_json if paths else DEFAULT_RAW_DATA_PATH


def get_transcripts_path() -> Path:
    if "WECHAT_AI_TRANSCRIPTS_PATH" in os.environ:
        return Path(os.environ["WECHAT_AI_TRANSCRIPTS_PATH"])
    paths = current_object_paths()
    return paths.transcripts_jsonl if paths else DEFAULT_TRANSCRIPTS_PATH


def get_redaction_map_path() -> Path:
    if "WECHAT_AI_REDACTION_MAP_PATH" in os.environ:
        return Path(os.environ["WECHAT_AI_REDACTION_MAP_PATH"])
    paths = current_object_paths()
    return paths.redaction_map if paths else Path("data/private/redaction_map.json")


def get_pk_raw_output_dir() -> Path:
    if "WECHAT_AI_PK_RAW_OUTPUT_DIR" in os.environ:
        return Path(os.environ["WECHAT_AI_PK_RAW_OUTPUT_DIR"])
    paths = current_object_paths()
    return paths.llm_raw_pk if paths else DEFAULT_PK_RAW_OUTPUT_DIR


def get_agent_raw_output_dir() -> Path:
    if "WECHAT_AI_AGENT_RAW_OUTPUT_DIR" in os.environ:
        return Path(os.environ["WECHAT_AI_AGENT_RAW_OUTPUT_DIR"])
    paths = current_object_paths()
    return paths.llm_raw_agent if paths else DEFAULT_AGENT_RAW_OUTPUT_DIR


def get_personality_agent_raw_output_dir() -> Path:
    if "WECHAT_AI_PERSONALITY_AGENT_RAW_OUTPUT_DIR" in os.environ:
        return Path(os.environ["WECHAT_AI_PERSONALITY_AGENT_RAW_OUTPUT_DIR"])
    paths = current_object_paths()
    return paths.llm_raw_personality_agent if paths else DEFAULT_PERSONALITY_AGENT_RAW_OUTPUT_DIR


def get_agent_run_dir() -> Path:
    if "WECHAT_AI_AGENT_RUN_DIR" in os.environ:
        return Path(os.environ["WECHAT_AI_AGENT_RUN_DIR"])
    paths = current_object_paths()
    return paths.agent_runs if paths else DEFAULT_AGENT_RUN_DIR


def get_agent_artifact_dir() -> Path:
    if "WECHAT_AI_AGENT_ARTIFACT_DIR" in os.environ:
        return Path(os.environ["WECHAT_AI_AGENT_ARTIFACT_DIR"])
    paths = current_object_paths()
    return paths.agent_artifacts if paths else DEFAULT_AGENT_ARTIFACT_DIR


def get_pk_session_dir() -> Path:
    if "WECHAT_AI_PK_DIR" in os.environ:
        return Path(os.environ["WECHAT_AI_PK_DIR"])
    paths = current_object_paths()
    return paths.pk_sessions if paths else DEFAULT_PK_SESSION_DIR


def get_generated_image_dir() -> Path:
    if "WECHAT_AI_GENERATED_IMAGE_DIR" in os.environ:
        return Path(os.environ["WECHAT_AI_GENERATED_IMAGE_DIR"])
    paths = current_object_paths()
    return paths.generated_images if paths else DEFAULT_GENERATED_IMAGE_DIR


def clear_artifact_caches() -> None:
    for cached in (
        get_store,
        get_search_store,
        get_vector_store,
        get_display_map_store,
        get_storage_map_store,
        get_session_message_store,
        get_raw_media_store,
        get_voice_transcript_store,
        get_agent_run_store,
        get_agent_artifact_store,
        get_pk_session_store,
        get_media_service,
        get_session_service,
        get_rag_search_service,
        get_pk_service,
        get_agent_service,
        get_personality_service,
        get_image_generation_service,
        get_raw_text_context_service,
    ):
        cached.cache_clear()


def media_roots_for_kind(kind: str) -> list[Path]:
    return get_media_service().media_roots_for_kind(kind)


def media_extensions_for_kind(kind: str) -> set[str]:
    return get_media_service().media_extensions_for_kind(kind)


def find_in_kind_roots(kind: str, relative_path: Path, extensions: set[str]) -> Path | None:
    return get_media_service().find_in_kind_roots(kind, relative_path, extensions)


def enrich_message_with_raw_media(message: dict[str, Any]) -> dict[str, Any]:
    return get_media_service().enrich_message_with_raw_media(message)


def current_relationship_profile(summary: dict[str, Any] | None = None) -> dict[str, Any]:
    if summary:
        return profile_from_payload(summary).model_dump()
    paths = current_object_paths()
    if paths and "WECHAT_AI_RELATIONSHIP_PROFILE_PATH" not in os.environ:
        return load_relationship_profile(paths.relationship_profile).model_dump()
    return load_relationship_profile().model_dump()


def path_info(path: Path) -> dict[str, Any]:
    return service_path_info(path)


@lru_cache(maxsize=1)
def get_store() -> SummaryStore:
    return SummaryStore(get_summary_path())


@lru_cache(maxsize=1)
def get_search_store() -> SearchIndexStore:
    return SearchIndexStore(get_search_index_path())


@lru_cache(maxsize=1)
def get_vector_store() -> VectorIndexStore:
    return VectorIndexStore(get_vector_index_path())


@lru_cache(maxsize=1)
def get_display_map_store() -> DisplayMapStore:
    return DisplayMapStore(get_redaction_map_path())


@lru_cache(maxsize=1)
def get_storage_map_store() -> StorageMapStore:
    return StorageMapStore(get_redaction_map_path())


@lru_cache(maxsize=1)
def get_session_message_store() -> SessionMessageStore:
    return SessionMessageStore(get_sessions_path())


@lru_cache(maxsize=1)
def get_raw_media_store() -> RawMediaStore:
    return RawMediaStore(get_raw_data_path())


@lru_cache(maxsize=1)
def get_voice_transcript_store() -> VoiceTranscriptStore:
    return VoiceTranscriptStore(get_transcripts_path())


@lru_cache(maxsize=1)
def get_agent_run_store() -> AgentRunStore:
    return AgentRunStore(get_agent_run_dir())


@lru_cache(maxsize=1)
def get_agent_artifact_store() -> AgentArtifactStore:
    return AgentArtifactStore(get_agent_artifact_dir())


@lru_cache(maxsize=1)
def get_pk_session_store() -> PkSessionStore:
    return PkSessionStore(get_pk_session_dir())


@lru_cache(maxsize=1)
def get_media_service() -> MediaService:
    return MediaService(
        project_root=PROJECT_ROOT,
        raw_media_loader=load_raw_media_messages,
        voice_transcript_loader=load_voice_transcript_messages,
        session_loader=load_session_messages,
    )


@lru_cache(maxsize=1)
def get_session_service() -> SessionService:
    return SessionService(
        session_loader=load_session_messages,
        media_service=get_media_service(),
    )


@lru_cache(maxsize=1)
def get_summary_service() -> SummaryService:
    return SummaryService(
        summary_path=get_summary_path,
        search_index_path=get_search_index_path,
        vector_index_path=get_vector_index_path,
        sessions_path=get_sessions_path,
        transcripts_path=get_transcripts_path,
        redaction_map_path=get_redaction_map_path,
        agent_run_dir=get_agent_run_dir,
        relationship_profile=current_relationship_profile,
        pk_dir=get_pk_session_dir,
    )


@lru_cache(maxsize=1)
def get_analysis_service() -> AnalysisService:
    return AnalysisService()


@lru_cache(maxsize=1)
def get_agent_service() -> AgentService:
    return AgentService(
        vector_index_loader=load_vector_index,
        storage_query=as_storage_query,
        raw_output_dir=get_agent_raw_output_dir,
        rag_search_service=get_rag_search_service(),
        image_generation_service=get_image_generation_service(),
        raw_text_context_loader=load_authorized_raw_text_context,
        run_store=get_agent_run_store(),
        artifact_store=get_agent_artifact_store(),
        tool_registry_builder=lambda summary: build_default_tool_registry(
            summary,
            vector_index_loader=load_vector_index,
            rag_search_service=get_rag_search_service(),
            storage_query=as_storage_query,
            raw_text_context_loader=load_authorized_raw_text_context,
            image_generation_service=get_image_generation_service(),
        ),
    )


@lru_cache(maxsize=1)
def get_personality_service() -> PersonalityService:
    return PersonalityService(
        vector_index_loader=load_vector_index,
        storage_query=as_storage_query,
        raw_output_dir=get_personality_agent_raw_output_dir,
    )


@lru_cache(maxsize=1)
def get_pk_service() -> PkService:
    return PkService(
        vector_index_loader=load_vector_index,
        storage_query=as_storage_query,
        raw_output_dir=get_pk_raw_output_dir,
        session_store=get_pk_session_store(),
    )


@lru_cache(maxsize=1)
def get_image_generation_service() -> ImageGenerationService:
    return ImageGenerationService(
        output_dir=get_generated_image_dir(),
        raw_output_dir=get_generated_image_dir() / "_raw",
    )


@lru_cache(maxsize=1)
def get_raw_text_context_service() -> RawTextContextService:
    return RawTextContextService(sessions_path=get_raw_sessions_path)


def load_authorized_raw_text_context(results: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    from wechat_relationship_ai.agent.config_files import raw_text_context_enabled

    if not raw_text_context_enabled():
        return list(results), {
            "raw_text_context_authorized": False,
            "raw_text_context_count": 0,
        }
    return get_raw_text_context_service().enrich_results(results)


@lru_cache(maxsize=1)
def get_object_workspace_service() -> ObjectWorkspaceService:
    return ObjectWorkspaceService()


@lru_cache(maxsize=1)
def get_rag_search_service() -> RagSearchService:
    return RagSearchService(
        session_loader=load_session_messages,
        summary_loader=load_summary,
    )


@lru_cache(maxsize=1)
def get_trait_event_graph_service() -> TraitEventGraphService:
    return TraitEventGraphService()


def load_summary() -> dict[str, Any]:
    return get_store().load()


def load_search_index() -> dict[str, Any]:
    return get_search_store().load()


def load_vector_index() -> tuple[dict[str, Any], list[dict[str, Any]], str, Any]:
    return get_vector_store().load()


def load_session_messages() -> dict[int, dict[str, Any]]:
    return get_session_message_store().load()


def load_raw_media_messages() -> dict[str, dict[str, Any]]:
    return get_raw_media_store().load()


def load_voice_transcript_messages() -> dict[str, dict[str, str]]:
    return get_voice_transcript_store().load()


def as_display(payload: Any) -> Any:
    return display_payload(payload, get_display_map_store().load())


def as_storage_query(query: str) -> str:
    return storage_text(query, get_storage_map_store().load())


def build_session_messages(session_id: int, *, limit: int | None = None) -> list[dict[str, Any]]:
    return get_session_service().build_session_messages(session_id, limit=limit)


def media_file_candidate(message: dict[str, Any], *, prefer_thumb: bool = False) -> Path | None:
    return get_media_service().media_file_candidate(message, prefer_thumb=prefer_thumb)


def media_url_for_message(message: dict[str, Any], *, prefer_thumb: bool = False) -> str | None:
    return get_media_service().media_url_for_message(message, prefer_thumb=prefer_thumb)


def prepare_message_for_display(message: dict[str, Any]) -> dict[str, Any]:
    return get_media_service().prepare_message_for_display(message)


def find_message_by_id(message_id: str) -> dict[str, Any] | None:
    return get_media_service().find_message_by_id(message_id)
