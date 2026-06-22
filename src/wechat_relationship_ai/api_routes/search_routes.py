from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

from fastapi import Depends, FastAPI, Query


@dataclass(frozen=True)
class SearchRouteDeps:
    load_search_index: Callable[[], dict[str, Any]]
    load_vector_index: Callable[[], tuple[dict[str, Any], list[dict[str, Any]], str, Any]]
    as_display: Callable[[Any], Any]
    as_storage_query: Callable[[str], str]
    rag_search_service: Callable[[], Any]


def register_search_routes(app: FastAPI, deps: SearchRouteDeps) -> None:
    @app.get("/api/search")
    def search(
        query: str = Query(min_length=1),
        limit: int = Query(default=10, ge=1, le=50),
        doc_type: Literal["session", "finding"] | None = Query(default=None),
        session_id_upper_bound: int | None = Query(default=None, ge=1),
        index: dict[str, Any] = Depends(deps.load_search_index),
    ) -> dict[str, Any]:
        return deps.as_display(
            deps.rag_search_service().search(
                index,
                deps.as_storage_query(query),
                display_query=query,
                limit=limit,
                doc_type=doc_type,
                session_id_upper_bound=session_id_upper_bound,
            )
        )

    @app.get("/api/rag/query")
    def rag_query(
        query: str = Query(min_length=1),
        limit: int = Query(default=8, ge=1, le=50),
        doc_type: Literal["session", "finding"] | None = Query(default=None),
        session_id_upper_bound: int | None = Query(default=None, ge=1),
        index: dict[str, Any] = Depends(deps.load_search_index),
    ) -> dict[str, Any]:
        return deps.as_display(
            deps.rag_search_service().rag_query(
                index,
                deps.as_storage_query(query),
                display_query=query,
                limit=limit,
                doc_type=doc_type,
                session_id_upper_bound=session_id_upper_bound,
            )
        )

    @app.get("/api/vector-rag/query")
    def vector_rag_query(
        query: str = Query(min_length=1),
        limit: int = Query(default=8, ge=1, le=50),
        chunk_type: Literal["message_window", "session_analysis", "finding"] | None = Query(default=None),
        session_id_upper_bound: int | None = Query(default=None, ge=1),
    ) -> dict[str, Any]:
        meta, chunks, model_name, model = deps.load_vector_index()
        result = deps.rag_search_service().query_hybrid_vector_index(
            meta,
            chunks,
            deps.as_storage_query(query),
            model_name=model_name,
            model=model,
            limit=limit,
            session_id_upper_bound=session_id_upper_bound,
            chunk_type=chunk_type,
        )
        result["query"] = query
        return deps.as_display(result)
