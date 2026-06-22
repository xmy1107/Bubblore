from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from wechat_relationship_ai.domain.schemas import CompactAnalysisResult, FastAnalysisResult
from wechat_relationship_ai.services.object_paths import object_derived_path, object_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit compact analysis JSONL without printing chat content.")
    parser.add_argument("--sessions", default=str(object_path("sessions_redacted", "data/derived/sessions_redacted.json")))
    parser.add_argument("--analysis", default=str(object_derived_path("analysis/session_results.jsonl", "data/derived/analysis/session_results.jsonl")))
    parser.add_argument("--raw-output-dir", default=str(object_derived_path("llm_raw", "data/derived/llm_raw")))
    return parser.parse_args()


def load_valid_refs(path: Path) -> tuple[set[int], set[str]]:
    sessions = json.loads(path.read_text(encoding="utf-8"))
    session_ids: set[int] = set()
    message_ids: set[str] = set()
    for session in sessions:
        session_ids.add(int(session["session_id"]))
        for message in session.get("messages", []):
            message_ids.add(str(message["message_id"]))
    return session_ids, message_ids


def iter_compact_results(path: Path) -> list[CompactAnalysisResult]:
    results: list[CompactAnalysisResult] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        payload = json.loads(line)
        if payload.get("schema_version") == "analysis.compact.v1":
            results.append(CompactAnalysisResult.model_validate(payload))
    return results


def iter_fast_results(path: Path) -> list[FastAnalysisResult]:
    results: list[FastAnalysisResult] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        payload = json.loads(line)
        if payload.get("schema_version") == "analysis.fast.v1":
            results.append(FastAnalysisResult.model_validate(payload))
    return results


def collect_usage(raw_output_dir: Path, batch_ids: list[str]) -> dict[str, Any]:
    total = Counter()
    by_batch: list[dict[str, Any]] = []
    for batch_id in batch_ids:
        path = raw_output_dir / f"{batch_id}.attempt_1.json"
        if not path.exists():
            continue
        usage = json.loads(path.read_text(encoding="utf-8")).get("usage") or {}
        by_batch.append({"batch_id": batch_id, "usage": usage})
        for key in ["prompt_tokens", "completion_tokens", "total_tokens"]:
            total[key] += int(usage.get(key) or 0)
    return {"total": dict(total), "by_batch": by_batch}


def audit(results: list[CompactAnalysisResult], valid_session_ids: set[int], valid_message_ids: set[str]) -> dict[str, Any]:
    counts = Counter()
    score_values: dict[str, list[float]] = defaultdict(list)
    event_types = Counter()
    trait_categories = Counter()
    missing_message_refs: list[str] = []
    missing_session_refs: list[int] = []
    quote_lengths: list[int] = []
    observation_lengths: list[int] = []
    batch_ids: list[str] = []

    for result in results:
        if result.batch_id:
            batch_ids.append(result.batch_id)
        counts["batches"] += 1
        counts["sessions"] += len(result.sessions)
        counts["events"] += len(result.events)
        counts["traits"] += len(result.trait_updates)
        counts["metrics"] += len(result.relationship_metrics)
        counts["ongoing"] += len(result.ongoing_events)
        counts["rag_queries"] += len(result.rag_queries)
        counts["observations"] += sum(len(session.key_observations) for session in result.sessions)

        for session in result.sessions:
            score_values["user_a_emotion"].append(session.user_a_emotion_score)
            score_values["user_b_emotion"].append(session.user_b_emotion_score)
            score_values["sweetness"].append(session.sweetness_score)
            score_values["care"].append(session.care_score)
            score_values["coldness"].append(session.coldness_score)
            observation_lengths.extend(len(observation) for observation in session.key_observations)
            check_refs(session.evidence_refs, valid_session_ids, valid_message_ids, missing_session_refs, missing_message_refs, quote_lengths)

        for event in result.events:
            event_types[event.event_type.value] += 1
            check_refs(event.evidence_refs, valid_session_ids, valid_message_ids, missing_session_refs, missing_message_refs, quote_lengths)

        for trait in result.trait_updates:
            trait_categories[trait.category.value] += 1
            check_refs(trait.evidence_refs, valid_session_ids, valid_message_ids, missing_session_refs, missing_message_refs, quote_lengths)

    return {
        "counts": dict(counts),
        "batch_ids": batch_ids,
        "missing_message_refs": len(missing_message_refs),
        "missing_session_refs": len(missing_session_refs),
        "score_spans": {key: span(values) for key, values in score_values.items()},
        "event_types": dict(event_types),
        "trait_categories": dict(trait_categories),
        "max_quote_len": max(quote_lengths) if quote_lengths else 0,
        "max_observation_len": max(observation_lengths) if observation_lengths else 0,
    }


def check_refs(
    refs: list,
    valid_session_ids: set[int],
    valid_message_ids: set[str],
    missing_session_refs: list[int],
    missing_message_refs: list[str],
    quote_lengths: list[int],
) -> None:
    for ref in refs:
        if ref.message_id and ref.message_id not in valid_message_ids:
            missing_message_refs.append(ref.message_id)
        if ref.session_id and ref.session_id not in valid_session_ids:
            missing_session_refs.append(ref.session_id)
        if ref.quote:
            quote_lengths.append(len(ref.quote))


def span(values: list[float]) -> dict[str, float] | None:
    if not values:
        return None
    return {"min": min(values), "max": max(values), "avg": round(sum(values) / len(values), 1)}


def main() -> None:
    args = parse_args()
    valid_session_ids, valid_message_ids = load_valid_refs(Path(args.sessions))
    results = iter_compact_results(Path(args.analysis))
    report = audit(results, valid_session_ids, valid_message_ids)
    report["usage"] = collect_usage(Path(args.raw_output_dir), report["batch_ids"])
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
