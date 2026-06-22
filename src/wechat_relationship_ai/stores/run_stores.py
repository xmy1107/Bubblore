from __future__ import annotations

from pathlib import Path
from typing import Any


class AgentRunStore:
    """Persist and retrieve local Agent chat runs."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path

    def create(
        self,
        *,
        messages: list[dict[str, Any]],
        local_result: dict[str, Any],
        llm_brief: dict[str, Any] | None,
        run_id: str | None = None,
        source: str | None = None,
        runtime_messages: list[dict[str, Any]] | None = None,
        activity: list[dict[str, Any]] | None = None,
        final_response: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        from wechat_relationship_ai.agent.local_agent import create_agent_run

        return create_agent_run(
            messages=messages,
            local_result=local_result,
            llm_brief=llm_brief,
            run_dir=self.path,
            run_id=run_id,
            source=source,
            runtime_messages=runtime_messages,
            activity=activity,
            final_response=final_response,
        )

    def list(self, *, limit: int = 30) -> list[dict[str, Any]]:
        from wechat_relationship_ai.agent.local_agent import list_agent_runs

        return list_agent_runs(self.path, limit=limit)

    def read(self, run_id: str) -> dict[str, Any]:
        from wechat_relationship_ai.agent.local_agent import read_agent_run

        return read_agent_run(run_id, self.path)

    def delete(self, run_id: str) -> bool:
        from wechat_relationship_ai.agent.local_agent import delete_agent_run

        return delete_agent_run(run_id, self.path)


class PkSessionStore:
    """Persist and retrieve PK debate sessions."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path

    def create(
        self,
        *,
        local_input: str,
        storage_input: str,
        perspective: str,
        pk_mode: str,
        evidence: list[dict[str, Any]],
        heuristic: dict[str, Any],
        provider: str | None,
        model: str | None,
    ) -> dict[str, Any]:
        from wechat_relationship_ai.pk.pk_session import new_session

        return new_session(
            local_input=local_input,
            storage_input=storage_input,
            perspective=perspective,  # type: ignore[arg-type]
            pk_mode=pk_mode,  # type: ignore[arg-type]
            evidence=evidence,
            heuristic=heuristic,
            provider=provider,
            model=model,
            directory=self.path,
        )

    def append_round(
        self,
        record: dict[str, Any],
        *,
        speaker: str,
        local_message: str,
        storage_message: str,
        perspective: str,
        evaluation: dict[str, Any],
        pk_mode: str,
        source: str | None = None,
        evidence: list[dict[str, Any]] | None = None,
        heuristic: dict[str, Any] | None = None,
        evidence_summary: dict[str, Any] | None = None,
        rag_meta: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        from wechat_relationship_ai.pk.pk_session import append_round

        return append_round(
            record,
            speaker=speaker,
            local_message=local_message,
            storage_message=storage_message,
            perspective=perspective,  # type: ignore[arg-type]
            evaluation=evaluation,
            pk_mode=pk_mode,  # type: ignore[arg-type]
            source=source,
            evidence=evidence,
            heuristic=heuristic,
            evidence_summary=evidence_summary,
            rag_meta=rag_meta,
            directory=self.path,
        )

    def list(self, *, limit: int = 30) -> list[dict[str, Any]]:
        from wechat_relationship_ai.pk.pk_session import list_sessions

        return list_sessions(self.path, limit=limit)

    def read(self, session_id: str) -> dict[str, Any]:
        from wechat_relationship_ai.pk.pk_session import read_session

        return read_session(session_id, self.path)

    def delete(self, session_id: str) -> bool:
        from wechat_relationship_ai.pk.pk_session import delete_session

        return delete_session(session_id, self.path)
