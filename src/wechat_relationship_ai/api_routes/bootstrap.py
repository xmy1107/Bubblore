from __future__ import annotations

from fastapi import FastAPI

from wechat_relationship_ai.agent.factory import build_default_tool_registry
from wechat_relationship_ai.webapi.api_deps import (
    WEB_DIR,
    as_display,
    as_storage_query,
    get_agent_raw_output_dir,
    get_agent_artifact_store,
    get_agent_service,
    get_analysis_service,
    get_image_generation_service,
    get_media_service,
    get_object_workspace_service,
    get_personality_service,
    get_pk_service,
    get_rag_search_service,
    get_session_service,
    get_summary_service,
    get_trait_event_graph_service,
    clear_artifact_caches,
    load_authorized_raw_text_context,
    load_search_index,
    load_summary,
    load_vector_index,
)
from wechat_relationship_ai.api_routes.agent_routes import AgentRouteDeps, register_agent_routes
from wechat_relationship_ai.api_routes.agent_v2_routes import AgentV2RouteDeps, register_agent_v2_routes
from wechat_relationship_ai.api_routes.analysis_routes import AnalysisRouteDeps, register_analysis_routes
from wechat_relationship_ai.api_routes.pk_routes import PkRouteDeps, register_pk_routes
from wechat_relationship_ai.api_routes.object_routes import ObjectRouteDeps, register_object_routes
from wechat_relationship_ai.api_routes.search_routes import SearchRouteDeps, register_search_routes
from wechat_relationship_ai.api_routes.session_routes import SessionRouteDeps, register_session_routes
from wechat_relationship_ai.api_routes.static_routes import StaticRouteDeps, register_static_routes
from wechat_relationship_ai.api_routes.summary_routes import SummaryRouteDeps, register_summary_routes


def register_api_routes(app: FastAPI) -> None:
    register_static_routes(app, StaticRouteDeps(web_dir=WEB_DIR))

    register_object_routes(
        app,
        ObjectRouteDeps(
            object_service=get_object_workspace_service,
            clear_artifact_caches=clear_artifact_caches,
        ),
    )

    register_summary_routes(
        app,
        SummaryRouteDeps(
            load_summary=load_summary,
            as_display=as_display,
            summary_service=get_summary_service,
        ),
    )

    register_session_routes(
        app,
        SessionRouteDeps(
            load_summary=load_summary,
            as_display=as_display,
            session_service=get_session_service,
            media_service=get_media_service,
        ),
    )

    register_analysis_routes(
        app,
        AnalysisRouteDeps(
            load_summary=load_summary,
            as_display=as_display,
            analysis_service=get_analysis_service,
            trait_event_graph_service=get_trait_event_graph_service,
        ),
    )

    register_search_routes(
        app,
        SearchRouteDeps(
            load_search_index=load_search_index,
            load_vector_index=load_vector_index,
            as_display=as_display,
            as_storage_query=as_storage_query,
            rag_search_service=get_rag_search_service,
        ),
    )

    register_pk_routes(
        app,
        PkRouteDeps(
            load_summary=load_summary,
            as_display=as_display,
            pk_service=get_pk_service,
            event_bus=lambda: app.state.runtime.events,
        ),
    )

    register_agent_routes(
        app,
        AgentRouteDeps(
            load_summary=load_summary,
            as_display=as_display,
            agent_service=get_agent_service,
            personality_service=get_personality_service,
            image_generation_service=get_image_generation_service,
        ),
    )

    register_agent_v2_routes(
        app,
        AgentV2RouteDeps(
            load_summary=load_summary,
            agent_raw_output_dir=get_agent_raw_output_dir,
            tool_registry_builder=lambda summary: build_default_tool_registry(
                summary,
                vector_index_loader=load_vector_index,
                rag_search_service=get_rag_search_service(),
                storage_query=as_storage_query,
                raw_text_context_loader=load_authorized_raw_text_context,
                image_generation_service=get_image_generation_service(),
            ),
            agent_artifact_store=get_agent_artifact_store,
            event_bus=lambda: app.state.runtime.events,
        ),
    )
