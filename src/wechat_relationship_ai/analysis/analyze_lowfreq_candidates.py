from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from wechat_relationship_ai.analysis.analysis_prompt import build_analysis_system_prompt, build_analysis_user_content
from wechat_relationship_ai.analysis.analyze_sessions import (
    adapt_lowfreq_payload,
    compact_session,
    load_completed_session_ids,
    load_sessions,
    write_jsonl,
)
from wechat_relationship_ai.infrastructure.llm_client import DeepSeekClient
from wechat_relationship_ai.domain.relationship_profile import load_relationship_profile
from wechat_relationship_ai.domain.schemas import LowFrequencyAnalysisResult
from wechat_relationship_ai.services.object_paths import object_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Analyze low-frequency findings for selected candidate sessions.")
    parser.add_argument("--sessions", default=str(object_path("sessions_redacted", "data/derived/sessions_redacted.json")))
    parser.add_argument("--candidates", default=str(object_path("lowfreq_candidates", "data/derived/analysis/fast_deep_candidates.json")))
    parser.add_argument("--output", default=str(object_path("lowfreq_analysis", "data/derived/analysis/lowfreq_results.jsonl")))
    parser.add_argument("--raw-output-dir", default=str(object_path("llm_raw_lowfreq", "data/derived/llm_raw_lowfreq")))
    parser.add_argument("--batch-size", type=int, default=5)
    parser.add_argument("--provider", choices=["deepseek", "autocode", "auto"], default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--context-radius", type=int, default=0)
    parser.add_argument("--max-messages-per-session", type=int, default=60)
    parser.add_argument("--max-text-chars-per-message", type=int, default=100)
    parser.add_argument("--max-candidates", type=int, default=None)
    parser.add_argument("--relationship-profile", default=None, help="Path to relationship_profile.json.")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--overwrite-output", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def load_candidate_ids(path: Path) -> list[int]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [int(item["session_id"]) for item in data]


def batched(items: list[int], batch_size: int) -> list[list[int]]:
    if batch_size < 1:
        raise ValueError("--batch-size must be >= 1")
    return [items[index : index + batch_size] for index in range(0, len(items), batch_size)]


def build_session_index(sessions: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    return {int(session["session_id"]): session for session in sessions}


def build_lowfreq_sessions(
    *,
    candidate_ids: list[int],
    session_index: dict[int, dict[str, Any]],
    context_radius: int,
    max_messages_per_session: int,
    max_text_chars_per_message: int,
) -> list[dict[str, Any]]:
    selected_ids: list[int] = []
    candidate_set = set(candidate_ids)
    for session_id in candidate_ids:
        for context_id in range(session_id - context_radius, session_id + context_radius + 1):
            if context_id in session_index and context_id not in selected_ids:
                selected_ids.append(context_id)

    sessions: list[dict[str, Any]] = []
    for session_id in selected_ids:
        session = compact_session(
            session_index[session_id],
            max_messages=max_messages_per_session,
            max_text_chars=max_text_chars_per_message,
        )
        session["is_target_candidate"] = session_id in candidate_set
        sessions.append(session)
    return sessions


def main() -> None:
    args = parse_args()
    output_path = Path(args.output)
    candidate_ids = load_candidate_ids(Path(args.candidates))
    if args.max_candidates is not None:
        candidate_ids = candidate_ids[: args.max_candidates]
    if args.resume and not args.overwrite_output:
        candidate_ids = [session_id for session_id in candidate_ids if session_id not in load_completed_session_ids(output_path)]
    batches = batched(candidate_ids, args.batch_size)

    if args.dry_run:
        print(json.dumps({"candidates": len(candidate_ids), "batches": len(batches)}, ensure_ascii=False))
        return

    if args.overwrite_output and output_path.exists():
        output_path.unlink()

    session_index = build_session_index(load_sessions(Path(args.sessions)))
    client = DeepSeekClient(
        provider=args.provider,
        model=args.model,
        raw_output_dir=args.raw_output_dir,
        max_retries=1,
    )
    relationship_profile = load_relationship_profile(args.relationship_profile)
    system_prompt = build_analysis_system_prompt(result_profile="lowfreq", relationship_profile=relationship_profile)

    for index, batch in enumerate(batches, start=1):
        batch_sessions = build_lowfreq_sessions(
            candidate_ids=batch,
            session_index=session_index,
            context_radius=args.context_radius,
            max_messages_per_session=args.max_messages_per_session,
            max_text_chars_per_message=args.max_text_chars_per_message,
        )
        batch_id = f"lowfreq_{batch[0]}_{batch[-1]}"
        user_content = build_analysis_user_content(
            sessions=batch_sessions,
            batch_id=batch_id,
            checkpoint={"target_session_ids": batch},
            relationship_profile=relationship_profile,
        )
        result = client.complete_json(
            system_prompt=system_prompt,
            user_content=user_content,
            response_model=LowFrequencyAnalysisResult,
            request_id=batch_id,
            response_adapter=adapt_lowfreq_payload,
        )
        write_jsonl(output_path, result)
        print(json.dumps({"batch": index, "candidate_ids": batch, "findings": len(result.findings)}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
