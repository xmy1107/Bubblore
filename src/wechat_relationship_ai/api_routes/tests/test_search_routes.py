from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from wechat_relationship_ai.api_routes.search_routes import SearchRouteDeps, register_search_routes


def load_search_index() -> dict[str, Any]:
    return {"documents": [{"id": "d1"}]}


def load_vector_index() -> tuple[dict[str, Any], list[dict[str, Any]], str, Any]:
    return {"embedding_model": "hashing"}, [{"chunk_id": "c1"}], "hashing", None


def as_display(payload: Any) -> Any:
    return {"display": payload}


def as_storage_query(query: str) -> str:
    return f"storage:{query}"


class StubRagSearchService:
    def search(
        self,
        index: dict[str, Any],
        query: str,
        *,
        display_query: str | None,
        limit: int,
        doc_type: str | None,
        session_id_upper_bound: int | None,
    ) -> dict[str, Any]:
        return {
            "method": "search",
            "index": index,
            "query": query,
            "display_query": display_query,
            "limit": limit,
            "doc_type": doc_type,
            "session_id_upper_bound": session_id_upper_bound,
        }

    def rag_query(
        self,
        index: dict[str, Any],
        query: str,
        *,
        display_query: str | None,
        limit: int,
        doc_type: str | None,
        session_id_upper_bound: int | None,
    ) -> dict[str, Any]:
        return {
            "method": "rag_query",
            "index": index,
            "query": query,
            "display_query": display_query,
            "limit": limit,
            "doc_type": doc_type,
            "session_id_upper_bound": session_id_upper_bound,
        }

    def query_hybrid_vector_index(
        self,
        meta: dict[str, Any],
        chunks: list[dict[str, Any]],
        query: str,
        *,
        model_name: str,
        model: Any,
        limit: int,
        chunk_type: str | None,
        session_id_upper_bound: int | None,
    ) -> dict[str, Any]:
        return {
            "method": "query_hybrid_vector_index",
            "meta": meta,
            "chunks": chunks,
            "query": query,
            "model_name": model_name,
            "model": model,
            "limit": limit,
            "chunk_type": chunk_type,
            "session_id_upper_bound": session_id_upper_bound,
        }


def make_client() -> TestClient:
    app = FastAPI()
    register_search_routes(
        app,
        SearchRouteDeps(
            load_search_index=load_search_index,
            load_vector_index=load_vector_index,
            as_display=as_display,
            as_storage_query=as_storage_query,
            rag_search_service=StubRagSearchService,
        ),
    )
    return TestClient(app)


def test_search_route_maps_query_params_and_display_query() -> None:
    client = make_client()

    response = client.get(
        "/api/search",
        params={
            "query": "冷淡修复",
            "limit": 6,
            "doc_type": "session",
            "session_id_upper_bound": 9,
        },
    )

    assert response.json() == {
        "display": {
            "method": "search",
            "index": {"documents": [{"id": "d1"}]},
            "query": "storage:冷淡修复",
            "display_query": "冷淡修复",
            "limit": 6,
            "doc_type": "session",
            "session_id_upper_bound": 9,
        }
    }


def test_rag_query_route_maps_query_params_and_display_query() -> None:
    client = make_client()

    response = client.get(
        "/api/rag/query",
        params={
            "query": "修复",
            "limit": 4,
            "doc_type": "finding",
            "session_id_upper_bound": 8,
        },
    )

    assert response.json() == {
        "display": {
            "method": "rag_query",
            "index": {"documents": [{"id": "d1"}]},
            "query": "storage:修复",
            "display_query": "修复",
            "limit": 4,
            "doc_type": "finding",
            "session_id_upper_bound": 8,
        }
    }


def test_vector_rag_route_loads_vector_index_and_restores_display_query() -> None:
    client = make_client()

    response = client.get(
        "/api/vector-rag/query",
        params={
            "query": "红包",
            "limit": 3,
            "chunk_type": "message_window",
            "session_id_upper_bound": 7,
        },
    )

    assert response.json() == {
        "display": {
            "method": "query_hybrid_vector_index",
            "meta": {"embedding_model": "hashing"},
            "chunks": [{"chunk_id": "c1"}],
            "query": "红包",
            "model_name": "hashing",
            "model": None,
            "limit": 3,
            "chunk_type": "message_window",
            "session_id_upper_bound": 7,
        }
    }
