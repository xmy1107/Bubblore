from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

from wechat_relationship_ai.pk.pk_session import (
    evaluate_with_llm_auto_fallback,
    heuristic_evaluation,
    normalize_pk_mode,
    normalize_perspective,
)
from wechat_relationship_ai.stores.run_stores import PkSessionStore


VectorIndexLoader = Callable[[], tuple[dict[str, Any], list[dict[str, Any]], str, Any]]
StorageQuery = Callable[[str], str]
RawOutputDir = Callable[[], Path]


def pk_session_response(record: dict[str, Any]) -> dict[str, Any]:
    rounds = record.get("rounds") if isinstance(record.get("rounds"), list) else []
    latest = rounds[-1] if rounds and isinstance(rounds[-1], dict) else {}
    heuristic = latest.get("heuristic") if isinstance(latest.get("heuristic"), dict) else record.get("heuristic") or {}
    evidence = latest.get("evidence") if isinstance(latest.get("evidence"), list) else record.get("evidence") or []
    evidence_summary = (
        latest.get("evidence_summary")
        if isinstance(latest.get("evidence_summary"), dict)
        else heuristic.get("evidence_summary", {}) if isinstance(heuristic, dict) else {}
    )
    input_count = sum(len(round_item.get("inputs") or []) or 1 for round_item in rounds if isinstance(round_item, dict))
    return {
        "session": record,
        "session_id": record.get("session_id"),
        "latest_round": latest,
        "round": latest,
        "round_count": len(rounds),
        "input_count": input_count,
        "evaluation": latest.get("evaluation", {}) if isinstance(latest, dict) else {},
        "evidence_summary": evidence_summary or {},
        "evidence": evidence[:6],
        "heuristic": heuristic if isinstance(heuristic, dict) else {},
        "source": latest.get("source") or "loaded",
        "rag_meta": latest.get("rag_meta") or {},
        "provider": record.get("provider"),
        "model": record.get("model"),
        "pk_mode": record.get("pk_mode") or "mediator",
    }


class PkService:
    def __init__(
        self,
        *,
        vector_index_loader: VectorIndexLoader,
        storage_query: StorageQuery,
        raw_output_dir: RawOutputDir,
        session_store: PkSessionStore | None = None,
        pk_dir: Path | None = None,
        evaluator: Callable[..., Any] = evaluate_with_llm_auto_fallback,
    ) -> None:
        self._vector_index_loader = vector_index_loader
        self._storage_query = storage_query
        self._raw_output_dir = raw_output_dir
        self._session_store = session_store or PkSessionStore(pk_dir)
        self._evaluator = evaluator

    def preview(self, payload: dict[str, Any], summary: dict[str, Any]) -> dict[str, Any]:
        message = str(payload.get("message") or payload.get("event") or payload.get("query") or "").strip()
        if not message:
            raise ValueError("message is required")
        perspective = normalize_perspective(str(payload.get("perspective") or "joint"))
        session_id = str(payload.get("session_id") or "").strip()
        record: dict[str, Any] = {}
        if session_id:
            try:
                record = self._session_store.read(session_id)
            except FileNotFoundError:
                record = {}
        storage_message = self._storage_query(message)
        query = f"{record.get('storage_input', '')}\n{storage_message}" if record else storage_message
        evidence_result = self._query_vector_index(query, limit=self._payload_limit(payload))
        evidence = evidence_result["results"]
        heuristic = heuristic_evaluation(message, evidence, summary)
        latest_round = (record.get("rounds") or [{}])[-1] if record else {}
        preview_round = {
            "round": latest_round.get("round") or 1,
            "speaker": str(payload.get("speaker") or perspective),
            "local_message": message,
            "perspective": perspective,
            "evaluation": heuristic.get("evaluation", {}),
            "source": "local_preview",
            "inputs": [
                *list(latest_round.get("inputs") or []),
                {
                    "speaker": str(payload.get("speaker") or perspective),
                    "local_message": message,
                    "perspective": perspective,
                },
            ],
        }
        return {
            "session_id": session_id or None,
            "round": preview_round,
            "round_count": len(record.get("rounds", [])) if record else 0,
            "input_count": len(preview_round["inputs"]),
            "evaluation": heuristic.get("evaluation", {}),
            "source": "local_preview",
            "evidence_summary": heuristic.get("evidence_summary", {}),
            "evidence": evidence[:6],
            "heuristic": heuristic,
            "rag_meta": evidence_result.get("meta", {}),
        }

    def list_sessions(self, *, limit: int = 30) -> dict[str, Any]:
        return {"sessions": self._session_store.list(limit=limit)}

    def session_detail(self, session_id: str) -> dict[str, Any] | None:
        try:
            record = self._session_store.read(session_id)
        except FileNotFoundError:
            return None
        return pk_session_response(record)

    def delete_session(self, session_id: str) -> bool:
        return self._session_store.delete(session_id)

    def start(self, payload: dict[str, Any], summary: dict[str, Any]) -> dict[str, Any]:
        event = str(payload.get("event") or payload.get("query") or payload.get("message") or "").strip()
        if not event:
            raise ValueError("event is required")
        perspective = normalize_perspective(str(payload.get("perspective") or "joint"))
        pk_mode = normalize_pk_mode(str(payload.get("pk_mode") or payload.get("mode") or "mediator"))
        from wechat_relationship_ai.agent.config_files import model_selection

        config_provider, config_model = model_selection("pk")
        provider = payload.get("provider") or config_provider
        model = payload.get("model") or config_model
        storage_event = self._storage_query(event)
        evidence_result = self._query_vector_index(storage_event, limit=self._payload_limit(payload))
        evidence = evidence_result["results"]
        heuristic = heuristic_evaluation(event, evidence, summary)
        record = self._session_store.create(
            local_input=event,
            storage_input=storage_event,
            perspective=perspective,
            pk_mode=pk_mode,
            evidence=evidence,
            heuristic=heuristic,
            provider=str(provider) if provider else None,
            model=str(model) if model else None,
        )
        try:
            evaluation = self._model_dump(
                self._evaluator(
                    storage_input=storage_event,
                    perspective=perspective,  # type: ignore[arg-type]
                    pk_mode=pk_mode,
                    evidence=evidence,
                    heuristic=heuristic,
                    rounds=[],
                    provider=str(provider) if provider else None,
                    model=str(model) if model else None,
                    raw_output_dir=self._raw_output_dir(),
                    request_id=f"pk_{record['session_id']}_round_1",
                )
            )
            source = "llm"
        except Exception as exc:
            evaluation = heuristic["evaluation"]
            evaluation["fallback_error"] = str(exc)
            source = "heuristic_fallback"
        record = self._session_store.append_round(
            record,
            speaker=perspective,
            local_message=event,
            storage_message=storage_event,
            perspective=perspective,
            evaluation=evaluation,
            pk_mode=pk_mode,
            source=source,
            evidence=evidence[:6],
            heuristic=heuristic,
            evidence_summary=heuristic.get("evidence_summary", {}),
            rag_meta=evidence_result.get("meta", {}),
        )
        return {
            "session_id": record["session_id"],
            "round": record["rounds"][-1],
            "round_count": len(record.get("rounds", [])),
            "input_count": len(record["rounds"][-1].get("inputs", [])),
            "evaluation": evaluation,
            "source": source,
            "evidence_summary": heuristic.get("evidence_summary", {}),
            "evidence": evidence[:6],
            "heuristic": heuristic,
            "rag_meta": evidence_result.get("meta", {}),
            "provider": provider,
            "model": model,
            "pk_mode": pk_mode,
        }

    def add_round(self, payload: dict[str, Any], summary: dict[str, Any]) -> dict[str, Any]:
        session_id = str(payload.get("session_id") or "").strip()
        message = str(payload.get("message") or payload.get("event") or "").strip()
        if not session_id:
            raise ValueError("session_id is required")
        if not message:
            raise ValueError("message is required")
        try:
            record = self._session_store.read(session_id)
        except FileNotFoundError as exc:
            raise FileNotFoundError(f"PK session not found: {session_id}") from exc
        perspective = normalize_perspective(str(payload.get("perspective") or record.get("perspective") or "joint"))
        pk_mode = normalize_pk_mode(str(payload.get("pk_mode") or payload.get("mode") or record.get("pk_mode") or "mediator"))
        from wechat_relationship_ai.agent.config_files import model_selection

        config_provider, config_model = model_selection("pk")
        provider = payload.get("provider") or record.get("provider") or config_provider
        selected_model = payload.get("model") or record.get("model") or config_model
        storage_message = self._storage_query(message)
        query = f"{record.get('storage_input', '')}\n{storage_message}"
        evidence_result = self._query_vector_index(query, limit=self._payload_limit(payload))
        evidence = evidence_result["results"]
        heuristic = heuristic_evaluation(message, evidence, summary)
        try:
            latest_round = (record.get("rounds") or [{}])[-1]
            next_analysis_count = int(latest_round.get("analysis_count") or len(latest_round.get("inputs") or []) or 1) + 1
            evaluation = self._model_dump(
                self._evaluator(
                    storage_input=storage_message,
                    perspective=perspective,  # type: ignore[arg-type]
                    pk_mode=pk_mode,
                    evidence=evidence,
                    heuristic=heuristic,
                    rounds=record.get("rounds", []),
                    provider=str(provider) if provider else None,
                    model=str(selected_model) if selected_model else None,
                    raw_output_dir=self._raw_output_dir(),
                    request_id=f"pk_{session_id}_analysis_{next_analysis_count}",
                )
            )
            source = "llm"
        except Exception as exc:
            evaluation = heuristic["evaluation"]
            evaluation["fallback_error"] = str(exc)
            source = "heuristic_fallback"
        record = self._session_store.append_round(
            record,
            speaker=str(payload.get("speaker") or "joint"),
            local_message=message,
            storage_message=storage_message,
            perspective=perspective,
            evaluation=evaluation,
            pk_mode=pk_mode,
            source=source,
            evidence=evidence[:6],
            heuristic=heuristic,
            evidence_summary=heuristic.get("evidence_summary", {}),
            rag_meta=evidence_result.get("meta", {}),
        )
        return {
            "session_id": record["session_id"],
            "round": record["rounds"][-1],
            "round_count": len(record.get("rounds", [])),
            "input_count": len(record["rounds"][-1].get("inputs", [])),
            "evaluation": evaluation,
            "source": source,
            "evidence_summary": heuristic.get("evidence_summary", {}),
            "evidence": evidence[:6],
            "rag_meta": evidence_result.get("meta", {}),
            "provider": provider,
            "model": selected_model,
            "pk_mode": pk_mode,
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
    def _payload_limit(payload: dict[str, Any], *, default: int = 8, maximum: int = 20) -> int:
        return max(1, min(int(payload.get("limit", default)), maximum))

    @staticmethod
    def _model_dump(value: Any) -> dict[str, Any]:
        if hasattr(value, "model_dump"):
            return value.model_dump()
        if isinstance(value, dict):
            return dict(value)
        raise TypeError(f"PK evaluator returned unsupported value: {type(value).__name__}")
