from __future__ import annotations

import argparse
import json
from pathlib import Path

from wechat_relationship_ai.domain.schemas import CompactAnalysisResult
from wechat_relationship_ai.services.object_paths import object_derived_path


DEFAULT_EVENT_TYPES = {"conflict", "cold_war", "commitment", "future_plan", "milestone", "boundary", "repair"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Select sessions that need low-frequency deep analysis.")
    parser.add_argument("--analysis", default=str(object_derived_path("analysis/session_results.jsonl", "data/derived/analysis/session_results.jsonl")))
    parser.add_argument("--output", default=str(object_derived_path("analysis/deep_analysis_candidates.json", "data/derived/analysis/deep_analysis_candidates.json")))
    parser.add_argument("--coldness-threshold", type=float, default=45.0)
    parser.add_argument("--low-emotion-threshold", type=float, default=45.0)
    return parser.parse_args()


def select_candidates(
    results: list[CompactAnalysisResult],
    *,
    coldness_threshold: float = 45.0,
    low_emotion_threshold: float = 45.0,
) -> dict[int, set[str]]:
    candidates: dict[int, set[str]] = {}
    for result in results:
        for session in result.sessions:
            reasons: list[str] = []
            if session.coldness_score >= coldness_threshold:
                reasons.append("high_coldness")
            if min(session.user_a_emotion_score, session.user_b_emotion_score) <= low_emotion_threshold:
                reasons.append("low_emotion")
            if reasons:
                candidates.setdefault(session.session_id, set()).update(reasons)

        for event in result.events:
            if event.event_type.value in DEFAULT_EVENT_TYPES:
                for session_id in event.session_ids:
                    candidates.setdefault(session_id, set()).add(f"event:{event.event_type.value}")

        for query in result.rag_queries:
            if query.session_id_upper_bound is not None:
                candidates.setdefault(query.session_id_upper_bound, set()).add("rag_query")

    return candidates


def main() -> None:
    args = parse_args()
    results: list[CompactAnalysisResult] = []
    for line in Path(args.analysis).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        results.append(CompactAnalysisResult.model_validate_json(line))

    candidates = select_candidates(
        results,
        coldness_threshold=args.coldness_threshold,
        low_emotion_threshold=args.low_emotion_threshold,
    )

    output = [
        {"session_id": session_id, "reasons": sorted(reasons)}
        for session_id, reasons in sorted(candidates.items())
    ]
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"candidates": len(output), "output": str(output_path)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
