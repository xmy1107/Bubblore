from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

from wechat_relationship_ai.audit.audit_analysis import collect_usage, load_valid_refs
from wechat_relationship_ai.domain.schemas import LowFrequencyAnalysisResult
from wechat_relationship_ai.services.object_paths import object_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Audit low-frequency analysis JSONL without printing chat content.")
    parser.add_argument("--sessions", default=str(object_path("sessions_redacted", "data/derived/sessions_redacted.json")))
    parser.add_argument("--analysis", default=str(object_path("lowfreq_analysis", "data/derived/analysis/lowfreq_results.jsonl")))
    parser.add_argument("--raw-output-dir", default=str(object_path("llm_raw_lowfreq", "data/derived/llm_raw_lowfreq")))
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    valid_session_ids, valid_message_ids = load_valid_refs(Path(args.sessions))
    counts = Counter()
    finding_types = Counter()
    resolution_states = Counter()
    missing_message_refs: list[str] = []
    missing_session_refs: list[int] = []
    severities: list[float] = []
    batch_ids: list[str] = []

    for line in Path(args.analysis).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        result = LowFrequencyAnalysisResult.model_validate_json(line)
        if result.batch_id:
            batch_ids.append(result.batch_id)
        counts["batches"] += 1
        counts["sessions"] += len(result.session_ids)
        counts["findings"] += len(result.findings)
        for session_id in result.session_ids:
            if session_id not in valid_session_ids:
                missing_session_refs.append(session_id)
        for finding in result.findings:
            finding_types[finding.finding_type] += 1
            resolution_states[finding.resolution_state] += 1
            severities.append(finding.severity)
            for message_id in finding.evidence_message_ids:
                if message_id not in valid_message_ids:
                    missing_message_refs.append(message_id)

    report: dict[str, Any] = {
        "counts": dict(counts),
        "finding_types": dict(finding_types),
        "resolution_states": dict(resolution_states),
        "missing_message_refs": len(missing_message_refs),
        "missing_session_refs": len(missing_session_refs),
        "severity": span(severities),
        "usage": collect_usage(Path(args.raw_output_dir), batch_ids),
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


def span(values: list[float]) -> dict[str, float] | None:
    if not values:
        return None
    return {"min": min(values), "max": max(values), "avg": round(sum(values) / len(values), 1)}


if __name__ == "__main__":
    main()
