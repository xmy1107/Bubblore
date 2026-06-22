from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from typing import Any


VectorIndexLoader = Callable[[], tuple[dict[str, Any], list[dict[str, Any]], str, Any]]
StorageQuery = Callable[[str], str]
PathProvider = Callable[[], Path]


class PersonalityService:
    def __init__(
        self,
        *,
        vector_index_loader: VectorIndexLoader,
        storage_query: StorageQuery,
        raw_output_dir: PathProvider,
    ) -> None:
        self._vector_index_loader = vector_index_loader
        self._storage_query = storage_query
        self._raw_output_dir = raw_output_dir

    def chat(self, payload: dict[str, Any], summary: dict[str, Any]) -> dict[str, Any]:
        from wechat_relationship_ai.agent.personality_agent import (
            build_local_fallback,
            build_personality_agent_answer,
            latest_user_message,
            mode_label,
            normalize_personality_mode,
        )

        messages = payload.get("messages") or []
        if not isinstance(messages, list):
            raise ValueError("messages must be a list")
        direct_message = str(payload.get("message") or payload.get("query") or "").strip()
        if direct_message:
            messages = [*messages, {"role": "user", "content": direct_message}]
        task = str(payload.get("task") or latest_user_message(messages)).strip()
        if not task:
            raise ValueError("message or user message is required")

        mode = normalize_personality_mode(str(payload.get("mode") or "incendiary"))
        evidence_result = self._query_vector_index(self._storage_query(task), limit=self._payload_limit(payload))
        evidence = evidence_result["results"]
        from wechat_relationship_ai.agent.config_files import model_selection

        config_provider, config_model = model_selection("personality")
        provider = payload.get("provider") or config_provider
        selected_model = payload.get("model") or config_model
        storage_messages = [
            {
                "role": str(message.get("role") or "user"),
                "content": self._storage_query(str(message.get("content") or "")),
            }
            for message in messages
            if isinstance(message, dict)
        ]
        source = "local_fallback"
        try:
            if payload.get("use_llm", True):
                brief = build_personality_agent_answer(
                    mode=mode,
                    task=self._storage_query(task),
                    messages=storage_messages,
                    summary=summary,
                    evidence=evidence,
                    provider=str(provider) if provider else None,
                    model=str(selected_model) if selected_model else None,
                    raw_output_dir=self._raw_output_dir(),
                    request_id=f"personality_{mode}_{os.urandom(4).hex()}",
                )
                source = "llm"
            else:
                brief = build_local_fallback(mode=mode, task=task, evidence=evidence)
        except Exception as exc:
            brief = build_local_fallback(mode=mode, task=task, evidence=evidence, llm_error=str(exc))

        answer = brief.answer
        return {
            "mode": mode,
            "mode_label": mode_label(mode),
            "source": source,
            "answer": answer,
            "suggested_reply": brief.suggested_reply,
            "observations": brief.observations,
            "repair_moves": brief.repair_moves,
            "caveats": brief.caveats,
            "messages": [*messages, {"role": "assistant", "content": answer}],
            "evidence": evidence[:6],
            "evidence_summary": {"matched_sessions": len({item.get("session_id") for item in evidence if item.get("session_id") is not None})},
            "safety": {"raw_data_access": False, "cloud_api_used": source == "llm"},
            "provider": provider,
            "model": selected_model,
            "rag_meta": evidence_result.get("meta", {}),
        }

    def _query_vector_index(self, query: str, *, limit: int) -> dict[str, Any]:
        from wechat_relationship_ai.rag.vector_rag import query_loaded_index

        meta, chunks, model_name, model = self._vector_index_loader()
        return query_loaded_index(
            meta,
            chunks,
            query,
            model_name=model_name,
            model=model,
            limit=limit,
        )

    @staticmethod
    def _payload_limit(payload: dict[str, Any], *, default: int = 6, maximum: int = 12) -> int:
        return max(1, min(int(payload.get("limit", default)), maximum))
