from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from wechat_relationship_ai.analysis.analyze_sessions import (
    load_sessions,
    select_sessions,
    update_checkpoint_from_compact,
)
from wechat_relationship_ai.domain.schemas import Checkpoint, CompactAnalysisResult
from wechat_relationship_ai.analysis.select_deep_analysis import select_candidates
from wechat_relationship_ai.services.object_paths import object_derived_path, object_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run analysis in synchronized session blocks.")
    parser.add_argument("--sessions", default=str(object_path("sessions_redacted", "data/derived/sessions_redacted.json")))
    parser.add_argument("--analysis", default=str(object_derived_path("analysis/session_results.jsonl", "data/derived/analysis/session_results.jsonl")))
    parser.add_argument("--checkpoint-dir", default=str(object_derived_path("checkpoints", "data/derived/checkpoints")))
    parser.add_argument("--raw-output-dir", default=str(object_derived_path("llm_raw", "data/derived/llm_raw")))
    parser.add_argument("--candidates-output", default=str(object_derived_path("analysis/deep_analysis_candidates.json", "data/derived/analysis/deep_analysis_candidates.json")))
    parser.add_argument("--relationship-profile", default=None)
    parser.add_argument("--block-size", type=int, default=20)
    parser.add_argument("--batch-size", type=int, default=5)
    parser.add_argument("--provider", choices=["deepseek", "autocode", "auto"], default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--max-messages-per-session", type=int, default=60)
    parser.add_argument("--max-text-chars-per-message", type=int, default=100)
    parser.add_argument("--start-session", type=int, default=1)
    parser.add_argument("--end-session", type=int, default=None)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args()


def session_bounds(sessions: list[dict[str, Any]]) -> tuple[int, int]:
    ids = [int(session["session_id"]) for session in sessions]
    return min(ids), max(ids)


def iter_blocks(start: int, end: int, block_size: int) -> list[tuple[int, int]]:
    if block_size < 1:
        raise ValueError("--block-size must be >= 1")
    blocks: list[tuple[int, int]] = []
    cursor = start
    while cursor <= end:
        block_end = min(cursor + block_size - 1, end)
        blocks.append((cursor, block_end))
        cursor = block_end + 1
    return blocks


def load_compact_results(path: Path, *, start_session: int, end_session: int) -> list[CompactAnalysisResult]:
    if not path.exists():
        return []
    results: list[CompactAnalysisResult] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        payload = json.loads(line)
        if payload.get("schema_version") != "analysis.compact.v1":
            continue
        result = CompactAnalysisResult.model_validate(payload)
        if any(start_session <= session_id <= end_session for session_id in result.session_ids):
            results.append(result)
    return results


def save_sync_checkpoint(
    *,
    checkpoint_dir: Path,
    end_session: int,
    results: list[CompactAnalysisResult],
) -> None:
    checkpoint = Checkpoint(last_session_id=0, global_summary="")
    for result in results:
        checkpoint = update_checkpoint_from_compact(checkpoint, result)
    checkpoint.last_session_id = end_session
    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    path = checkpoint_dir / f"checkpoint_session_{end_session}.json"
    path.write_text(checkpoint.model_dump_json(indent=2, exclude_none=True), encoding="utf-8")


def run_high_mid_light(args: argparse.Namespace, block_start: int, block_end: int) -> None:
    command = [
        sys.executable,
        "-m",
        "wechat_relationship_ai.analysis.analyze_sessions",
        "--sessions",
        args.sessions,
        "--output",
        args.analysis,
        "--checkpoint-dir",
        args.checkpoint_dir,
        "--raw-output-dir",
        args.raw_output_dir,
        "--batch-size",
        str(args.batch_size),
        "--max-messages-per-session",
        str(args.max_messages_per_session),
        "--max-text-chars-per-message",
        str(args.max_text_chars_per_message),
        "--checkpoint-every",
        str(args.block_size),
        "--start-session",
        str(block_start),
        "--end-session",
        str(block_end),
        "--resume",
    ]
    if args.relationship_profile:
        command.extend(["--relationship-profile", args.relationship_profile])
    if args.provider:
        command.extend(["--provider", args.provider])
    if args.model:
        command.extend(["--model", args.model])
    subprocess.run(command, check=True)


def main() -> None:
    args = parse_args()
    sessions = select_sessions(
        load_sessions(Path(args.sessions)),
        start_session=args.start_session,
        end_session=args.end_session,
    )
    if not sessions:
        print(json.dumps({"blocks": 0, "reason": "no sessions selected"}, ensure_ascii=False))
        return

    first_session, last_session = session_bounds(sessions)
    blocks = iter_blocks(first_session, last_session, args.block_size)
    if args.dry_run:
        print(json.dumps({"blocks": blocks, "block_size": args.block_size}, ensure_ascii=False))
        return

    all_candidates: dict[int, set[str]] = {}
    for block_start, block_end in blocks:
        run_high_mid_light(args, block_start, block_end)
        block_results = load_compact_results(Path(args.analysis), start_session=block_start, end_session=block_end)
        block_candidates = select_candidates(block_results)
        for session_id, reasons in block_candidates.items():
            all_candidates.setdefault(session_id, set()).update(reasons)
        save_sync_checkpoint(
            checkpoint_dir=Path(args.checkpoint_dir),
            end_session=block_end,
            results=block_results,
        )
        print(
            json.dumps(
                {
                    "block": [block_start, block_end],
                    "compact_batches": len(block_results),
                    "low_candidates": len(block_candidates),
                    "checkpoint": f"checkpoint_session_{block_end}.json",
                },
                ensure_ascii=False,
            ),
            flush=True,
        )

    candidates_output = [
        {"session_id": session_id, "reasons": sorted(reasons)}
        for session_id, reasons in sorted(all_candidates.items())
    ]
    output_path = Path(args.candidates_output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(candidates_output, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"total_low_candidates": len(candidates_output), "output": str(output_path)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
