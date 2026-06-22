from __future__ import annotations

import argparse
import json
from pathlib import Path

from wechat_relationship_ai.domain.schemas import FastAnalysisResult
from wechat_relationship_ai.services.object_paths import object_path


DEEP_FLAGS = {"conflict", "cold", "repair", "commitment", "future_plan"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Select deep-analysis candidates from fast analysis output.")
    parser.add_argument("--analysis", default=str(object_path("fast_analysis", "data/derived/analysis/fast_session_results.jsonl")))
    parser.add_argument("--output", default=str(object_path("lowfreq_candidates", "data/derived/analysis/fast_deep_candidates.json")))
    parser.add_argument("--coldness-threshold", type=float, default=55.0)
    parser.add_argument("--low-emotion-threshold", type=float, default=40.0)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    candidates: dict[int, set[str]] = {}
    for line in Path(args.analysis).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        result = FastAnalysisResult.model_validate_json(line)
        for session in result.sessions:
            reasons: set[str] = set()
            if session.coldness_score >= args.coldness_threshold:
                reasons.add("high_coldness")
            if min(session.user_a_emotion_score, session.user_b_emotion_score) <= args.low_emotion_threshold:
                reasons.add("low_emotion")
            for flag in session.flags:
                if flag in DEEP_FLAGS:
                    reasons.add(f"flag:{flag}")
            if reasons:
                candidates.setdefault(session.session_id, set()).update(reasons)

    output = [{"session_id": session_id, "reasons": sorted(reasons)} for session_id, reasons in sorted(candidates.items())]
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"candidates": len(output), "output": str(output_path)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
