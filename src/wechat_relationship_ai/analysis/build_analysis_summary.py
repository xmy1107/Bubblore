from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

from wechat_relationship_ai.domain.schemas import FastAnalysisResult, LowFrequencyAnalysisResult
from wechat_relationship_ai.domain.relationship_profile import load_relationship_profile
from wechat_relationship_ai.services.object_paths import object_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build merged local summary from fast and low-frequency outputs.")
    parser.add_argument("--fast-analysis", default=str(object_path("fast_analysis", "data/derived/analysis/fast_session_results.jsonl")))
    parser.add_argument("--lowfreq-analysis", default=str(object_path("lowfreq_analysis", "data/derived/analysis/lowfreq_results.jsonl")))
    parser.add_argument("--sessions", default=str(object_path("sessions_redacted", "data/derived/sessions_redacted.json")))
    parser.add_argument("--output", default=str(object_path("summary", "data/derived/analysis/analysis_summary.json")))
    parser.add_argument("--relationship-profile", default=None, help="Path to relationship_profile.json.")
    return parser.parse_args()


def load_session_times(path: Path) -> dict[int, dict[str, Any]]:
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        return {}
    times: dict[int, dict[str, Any]] = {}
    for session in data:
        if not isinstance(session, dict):
            continue
        session_id = session.get("session_id")
        if session_id is None:
            continue
        times[int(session_id)] = {
            "start_time": session.get("start_time"),
            "end_time": session.get("end_time"),
            "message_count": session.get("message_count"),
        }
    return times


def main() -> None:
    args = parse_args()
    relationship_profile = load_relationship_profile(args.relationship_profile)
    session_times = load_session_times(Path(args.sessions))
    fast_sessions: list[dict[str, Any]] = []
    flag_counts = Counter()
    score_totals = Counter()

    for line in Path(args.fast_analysis).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        result = FastAnalysisResult.model_validate_json(line)
        for session in result.sessions:
            payload = session.model_dump(mode="json")
            payload.update(session_times.get(int(session.session_id), {}))
            fast_sessions.append(payload)
            flag_counts.update(payload["flags"])
            for key in [
                "user_a_emotion_score",
                "user_b_emotion_score",
                "sweetness_score",
                "care_score",
                "coldness_score",
            ]:
                score_totals[key] += payload[key]

    lowfreq_findings: list[dict[str, Any]] = []
    finding_counts = Counter()
    resolution_counts = Counter()
    for line in Path(args.lowfreq_analysis).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        result = LowFrequencyAnalysisResult.model_validate_json(line)
        for finding in result.findings:
            payload = finding.model_dump(mode="json")
            lowfreq_findings.append(payload)
            finding_counts.update([payload["finding_type"]])
            resolution_counts.update([payload["resolution_state"]])

    session_count = len(fast_sessions)
    average_scores = {
        key: round(score_totals[key] / session_count, 1) if session_count else None
        for key in [
            "user_a_emotion_score",
            "user_b_emotion_score",
            "sweetness_score",
            "care_score",
            "coldness_score",
        ]
    }

    output = {
        "relationship_profile": relationship_profile.model_dump(),
        "session_count": session_count,
        "fast_batches": sum(1 for line in Path(args.fast_analysis).read_text(encoding="utf-8").splitlines() if line.strip()),
        "lowfreq_findings_count": len(lowfreq_findings),
        "average_scores": average_scores,
        "flag_counts": dict(flag_counts),
        "finding_counts": dict(finding_counts),
        "resolution_counts": dict(resolution_counts),
        "sessions": sorted(fast_sessions, key=lambda item: item["session_id"]),
        "lowfreq_findings": sorted(lowfreq_findings, key=lambda item: item["session_id"]),
    }
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"output": str(output_path), "sessions": session_count, "lowfreq_findings": len(lowfreq_findings)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
