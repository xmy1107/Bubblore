from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from wechat_relationship_ai.analysis.analysis_prompt import build_analysis_system_prompt, build_analysis_user_content
from wechat_relationship_ai.infrastructure.llm_client import DeepSeekClient
from wechat_relationship_ai.services.object_paths import object_derived_path, object_path
from wechat_relationship_ai.domain.relationship_profile import load_relationship_profile
from wechat_relationship_ai.domain.schemas import (
    AnalysisResult,
    Checkpoint,
    CompactAnalysisResult,
    FastAnalysisResult,
    LowFrequencyAnalysisResult,
)

TRAIT_CATEGORY_ALIASES = {
    "care": "support",
    "caring": "support",
    "empathy": "support",
    "planning": "initiative",
    "initiative_taking": "initiative",
    "emotion": "emotional_regulation",
    "emotional": "emotional_regulation",
    "communication_style": "communication",
    "reliability": "responsibility",
}

VALID_TRAIT_CATEGORIES = {
    "attachment",
    "communication",
    "initiative",
    "emotional_regulation",
    "responsibility",
    "dependency",
    "control",
    "avoidance",
    "support",
    "trust",
    "commitment",
    "other",
}

FAST_FLAG_ALIASES = {
    "care": "support",
    "caring": "support",
    "plan": "future_plan",
    "planning": "future_plan",
    "future": "future_plan",
    "promise": "commitment",
    "commit": "commitment",
    "warm": "support",
    "sweet": "intimacy",
}

VALID_FAST_FLAGS = {"conflict", "cold", "repair", "commitment", "future_plan", "support", "intimacy"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Analyze redacted WeChat sessions with cloud JSON output.")
    parser.add_argument("--sessions", default=str(object_path("sessions_redacted", "data/derived/sessions_redacted.json")))
    parser.add_argument("--output", default=str(object_derived_path("analysis/session_results.jsonl", "data/derived/analysis/session_results.jsonl")))
    parser.add_argument("--checkpoint-dir", default=str(object_derived_path("checkpoints", "data/derived/checkpoints")))
    parser.add_argument("--raw-output-dir", default=str(object_derived_path("llm_raw", "data/derived/llm_raw")))
    parser.add_argument("--start-session", type=int, default=None)
    parser.add_argument("--end-session", type=int, default=None)
    parser.add_argument("--batch-size", type=int, default=3)
    parser.add_argument("--checkpoint-every", type=int, default=20)
    parser.add_argument("--max-batches", type=int, default=None)
    parser.add_argument("--provider", choices=["deepseek", "autocode", "auto"], default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--max-messages-per-session", type=int, default=80)
    parser.add_argument("--max-text-chars-per-message", type=int, default=120)
    parser.add_argument("--result-profile", choices=["fast", "compact", "lowfreq", "full"], default="compact")
    parser.add_argument("--relationship-profile", default=None, help="Path to relationship_profile.json.")
    parser.add_argument("--full-schema-prompt", action="store_true", help="Include full Pydantic JSON schema in prompt.")
    parser.add_argument("--overwrite-output", action="store_true", help="Delete existing output JSONL before writing.")
    parser.add_argument("--resume", action="store_true", help="Skip sessions already present in the output JSONL.")
    parser.add_argument("--dry-run", action="store_true", help="Load and batch sessions without calling the cloud model.")
    return parser.parse_args()


def load_sessions(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError(f"Expected list of sessions in {path}")
    return data


def select_sessions(
    sessions: list[dict[str, Any]],
    *,
    start_session: int | None,
    end_session: int | None,
) -> list[dict[str, Any]]:
    selected: list[dict[str, Any]] = []
    for session in sessions:
        session_id = int(session["session_id"])
        if start_session is not None and session_id < start_session:
            continue
        if end_session is not None and session_id > end_session:
            continue
        selected.append(session)
    return selected


def batched(items: list[dict[str, Any]], batch_size: int) -> list[list[dict[str, Any]]]:
    if batch_size < 1:
        raise ValueError("--batch-size must be >= 1")
    return [items[index : index + batch_size] for index in range(0, len(items), batch_size)]


def load_completed_session_ids(path: Path) -> set[int]:
    if not path.exists():
        return set()
    completed: set[int] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError:
            continue
        for session_id in payload.get("session_ids", []):
            completed.add(int(session_id))
    return completed


def filter_completed_sessions(sessions: list[dict[str, Any]], completed_ids: set[int]) -> list[dict[str, Any]]:
    return [session for session in sessions if int(session["session_id"]) not in completed_ids]


def compact_message(message: dict[str, Any], *, max_text_chars: int) -> dict[str, Any]:
    text = str(message.get("text", ""))
    if len(text) > max_text_chars:
        text = f"{text[:max_text_chars]}...[TRUNCATED]"
    return {
        "message_id": message.get("message_id"),
        "time": message.get("time"),
        "sender": message.get("sender"),
        "kind": message.get("kind"),
        "text": text,
    }


def compact_session(
    session: dict[str, Any],
    *,
    max_messages: int,
    max_text_chars: int,
) -> dict[str, Any]:
    messages = session.get("messages") or []
    compacted_messages: list[dict[str, Any]]
    omitted_middle = 0
    if len(messages) > max_messages:
        head_count = max_messages // 2
        tail_count = max_messages - head_count
        compacted_messages = [
            *[compact_message(message, max_text_chars=max_text_chars) for message in messages[:head_count]],
            *[compact_message(message, max_text_chars=max_text_chars) for message in messages[-tail_count:]],
        ]
        omitted_middle = len(messages) - len(compacted_messages)
    else:
        compacted_messages = [compact_message(message, max_text_chars=max_text_chars) for message in messages]

    return {
        "session_id": session.get("session_id"),
        "start_time": session.get("start_time"),
        "end_time": session.get("end_time"),
        "message_count": session.get("message_count", len(messages)),
        "omitted_middle_messages": omitted_middle,
        "messages": compacted_messages,
    }


def compact_sessions(
    sessions: list[dict[str, Any]],
    *,
    max_messages_per_session: int,
    max_text_chars_per_message: int,
) -> list[dict[str, Any]]:
    return [
        compact_session(
            session,
            max_messages=max_messages_per_session,
            max_text_chars=max_text_chars_per_message,
        )
        for session in sessions
    ]


def write_jsonl(
    path: Path,
    result: AnalysisResult | CompactAnalysisResult | FastAnalysisResult | LowFrequencyAnalysisResult,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(result.model_dump_json(exclude_none=True))
        handle.write("\n")


def save_checkpoint(path: Path, checkpoint: Checkpoint) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(checkpoint.model_dump_json(indent=2, exclude_none=True), encoding="utf-8")


def update_checkpoint(checkpoint: Checkpoint, result: AnalysisResult) -> Checkpoint:
    last_session_id = max(result.session_ids) if result.session_ids else checkpoint.last_session_id
    metric_series = dict(checkpoint.metric_series)
    for metric in result.relationship_metrics:
        metric_series.setdefault(metric.name, []).append(metric)

    trait_state = dict(checkpoint.trait_state)
    for trait in result.trait_updates:
        person_state = trait_state.setdefault(trait.person.value, {})
        person_state[trait.trait] = trait.model_dump(mode="json", exclude_none=True)

    event_index = dict(checkpoint.event_index)
    for event in [*result.mid_freq, *result.low_freq]:
        event_index[event.event_id] = event

    return Checkpoint(
        last_session_id=last_session_id,
        global_summary=result.global_summary_update or checkpoint.global_summary,
        trait_state=trait_state,
        ongoing_events=result.ongoing_events,
        event_index=event_index,
        metric_series=metric_series,
    )


def update_checkpoint_from_compact(checkpoint: Checkpoint, result: CompactAnalysisResult) -> Checkpoint:
    last_session_id = max(result.session_ids) if result.session_ids else checkpoint.last_session_id
    metric_series = dict(checkpoint.metric_series)
    for metric in result.relationship_metrics:
        metric_series.setdefault(metric.name, []).append(metric)

    trait_state = dict(checkpoint.trait_state)
    for trait in result.trait_updates:
        person_state = trait_state.setdefault(trait.person.value, {})
        person_state[trait.trait] = trait.model_dump(mode="json", exclude_none=True)

    event_index = dict(checkpoint.event_index)
    for event in result.events:
        event_index[event.event_id] = event

    return Checkpoint(
        last_session_id=last_session_id,
        global_summary=result.global_summary_update or checkpoint.global_summary,
        trait_state=trait_state,
        ongoing_events=result.ongoing_events,
        event_index=event_index,
        metric_series=metric_series,
    )


def adapt_compact_payload(payload: Any) -> Any:
    if not isinstance(payload, dict):
        return payload
    relationship_traits: list[dict[str, Any]] = []
    for session in payload.get("sessions", []):
        if not isinstance(session, dict):
            continue
        for key in [
            "user_a_emotion_score",
            "user_b_emotion_score",
            "sweetness_score",
            "care_score",
            "coldness_score",
        ]:
            if session.get(key) is None:
                session[key] = 50

    filtered_traits: list[dict[str, Any]] = []
    for trait in payload.get("trait_updates", []):
        if not isinstance(trait, dict):
            continue
        if trait.get("person") == "RELATIONSHIP":
            relationship_traits.append(trait)
            continue
        category = trait.get("category")
        if isinstance(category, str):
            normalized_category = TRAIT_CATEGORY_ALIASES.get(category, category)
            trait["category"] = normalized_category if normalized_category in VALID_TRAIT_CATEGORIES else "other"
        filtered_traits.append(trait)
    payload["trait_updates"] = filtered_traits

    metrics = payload.setdefault("relationship_metrics", [])
    if isinstance(metrics, list):
        for trait in relationship_traits:
            metrics.append(
                {
                    "name": trait.get("trait") or "relationship_trait",
                    "subject": "RELATIONSHIP",
                    "value": trait.get("score", 50),
                    "confidence": trait.get("confidence", 0.5),
                    "rationale": trait.get("rationale"),
                    "evidence_refs": trait.get("evidence_refs", []),
                }
            )
    return payload


def adapt_fast_payload(payload: Any) -> Any:
    if not isinstance(payload, dict):
        return payload
    for session in payload.get("sessions", []):
        if not isinstance(session, dict):
            continue
        for key in [
            "user_a_emotion_score",
            "user_b_emotion_score",
            "sweetness_score",
            "care_score",
            "coldness_score",
        ]:
            if session.get(key) is None:
                session[key] = 50
        flags = session.get("flags")
        if not isinstance(flags, list):
            session["flags"] = []
        else:
            normalized_flags: list[str] = []
            for flag in flags:
                if not isinstance(flag, str):
                    continue
                normalized_flag = FAST_FLAG_ALIASES.get(flag, flag)
                if normalized_flag in VALID_FAST_FLAGS and normalized_flag not in normalized_flags:
                    normalized_flags.append(normalized_flag)
            session["flags"] = normalized_flags
        evidence_message_ids = session.get("evidence_message_ids")
        if not isinstance(evidence_message_ids, list):
            session["evidence_message_ids"] = []
    return payload


def adapt_lowfreq_payload(payload: Any) -> Any:
    if not isinstance(payload, dict):
        return payload
    for finding in payload.get("findings", []):
        if not isinstance(finding, dict):
            continue
        if finding.get("severity") is None:
            finding["severity"] = 50
        evidence_message_ids = finding.get("evidence_message_ids")
        if not isinstance(evidence_message_ids, list):
            finding["evidence_message_ids"] = []
    return payload


def main() -> None:
    args = parse_args()
    output_path = Path(args.output)
    sessions = select_sessions(
        load_sessions(Path(args.sessions)),
        start_session=args.start_session,
        end_session=args.end_session,
    )
    if args.resume and not args.overwrite_output:
        sessions = filter_completed_sessions(sessions, load_completed_session_ids(output_path))
    batches = batched(sessions, args.batch_size)
    if args.max_batches is not None:
        batches = batches[: args.max_batches]

    if args.dry_run:
        print(json.dumps({"selected_sessions": len(sessions), "batches": len(batches)}, ensure_ascii=False))
        return

    if args.overwrite_output and output_path.exists():
        output_path.unlink()

    client = DeepSeekClient(
        provider=args.provider,
        model=args.model,
        raw_output_dir=args.raw_output_dir,
        max_retries=1,
    )
    relationship_profile = load_relationship_profile(args.relationship_profile)
    system_prompt = build_analysis_system_prompt(
        compact=not args.full_schema_prompt,
        result_profile=args.result_profile,
        relationship_profile=relationship_profile,
    )
    response_model = {
        "fast": FastAnalysisResult,
        "compact": CompactAnalysisResult,
        "lowfreq": LowFrequencyAnalysisResult,
        "full": AnalysisResult,
    }[args.result_profile]
    checkpoint = Checkpoint(last_session_id=0, global_summary="")

    for index, batch in enumerate(batches, start=1):
        session_ids = [int(session["session_id"]) for session in batch]
        batch_id = f"sessions_{session_ids[0]}_{session_ids[-1]}"
        result = client.complete_json(
            system_prompt=system_prompt,
            user_content=build_analysis_user_content(
                sessions=compact_sessions(
                    batch,
                    max_messages_per_session=args.max_messages_per_session,
                    max_text_chars_per_message=args.max_text_chars_per_message,
                ),
                checkpoint=checkpoint.model_dump(mode="json", exclude_none=True),
                batch_id=batch_id,
                relationship_profile=relationship_profile,
            ),
            response_model=response_model,
            request_id=batch_id,
            response_adapter={
                "fast": adapt_fast_payload,
                "compact": adapt_compact_payload,
                "lowfreq": adapt_lowfreq_payload,
                "full": None,
            }[args.result_profile],
        )
        write_jsonl(output_path, result)
        if isinstance(result, FastAnalysisResult):
            checkpoint.last_session_id = max(result.session_ids) if result.session_ids else checkpoint.last_session_id
        elif isinstance(result, LowFrequencyAnalysisResult):
            checkpoint.last_session_id = max(result.session_ids) if result.session_ids else checkpoint.last_session_id
        elif isinstance(result, CompactAnalysisResult):
            checkpoint = update_checkpoint_from_compact(checkpoint, result)
        else:
            checkpoint = update_checkpoint(checkpoint, result)

        if checkpoint.last_session_id and checkpoint.last_session_id % args.checkpoint_every == 0:
            save_checkpoint(
                Path(args.checkpoint_dir) / f"checkpoint_session_{checkpoint.last_session_id}.json",
                checkpoint,
            )

        print(json.dumps({"batch": index, "session_ids": session_ids, "last_session_id": checkpoint.last_session_id}), flush=True)

    if checkpoint.last_session_id:
        save_checkpoint(Path(args.checkpoint_dir) / f"checkpoint_session_{checkpoint.last_session_id}.json", checkpoint)


if __name__ == "__main__":
    main()
