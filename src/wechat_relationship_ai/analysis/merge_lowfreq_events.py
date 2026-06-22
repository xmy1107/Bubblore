from __future__ import annotations

import argparse
import json
import math
import os
import re
from collections import Counter
from pathlib import Path
from typing import Any

from wechat_relationship_ai.infrastructure.env import load_env_file
from wechat_relationship_ai.infrastructure.llm_client import LLMClientError, OpenAICompatibleClient
from wechat_relationship_ai.domain.relationship_profile import load_relationship_profile, relationship_prompt_block
from wechat_relationship_ai.domain.schemas import LowFrequencyMergeResult
from wechat_relationship_ai.services.object_paths import object_path


TOKEN_RE = re.compile(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]{2,4}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Merge low-frequency findings into cross-session events.")
    parser.add_argument("--summary", default=str(object_path("summary", "data/derived/analysis/analysis_summary.json")))
    parser.add_argument("--output", default=str(object_path("merged_lowfreq_events", "data/derived/analysis/merged_lowfreq_events.json")))
    parser.add_argument("--summary-output", default=str(object_path("summary", "data/derived/analysis/analysis_summary.json")))
    parser.add_argument("--raw-output-dir", default=str(object_path("llm_raw_lowfreq_merge", "data/derived/llm_raw_lowfreq_merge")))
    parser.add_argument("--provider", default=os.environ.get("MERGE_LLM_PROVIDER") or os.environ.get("LLM_PROVIDER") or "auto")
    parser.add_argument("--model", default=os.environ.get("MERGE_LLM_MODEL"))
    parser.add_argument("--max-session-gap", type=int, default=7)
    parser.add_argument("--similarity-threshold", type=float, default=0.16)
    parser.add_argument("--max-group-size", type=int, default=8)
    parser.add_argument("--max-tokens", type=int, default=5000)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--relationship-profile", default=None, help="Path to relationship_profile.json.")
    return parser.parse_args()


def finding_id(finding: dict[str, Any], index: int) -> str:
    return f"f{index:03d}_s{int(finding.get('session_id', 0)):04d}"


def normalize_finding(finding: dict[str, Any], index: int, session_lookup: dict[int, dict[str, Any]]) -> dict[str, Any]:
    session_id = int(finding.get("session_id"))
    session = session_lookup.get(session_id, {})
    payload = {
        **finding,
        "finding_id": finding_id(finding, index),
        "session_id": session_id,
        "start_time": session.get("start_time"),
        "end_time": session.get("end_time"),
    }
    payload["merge_text"] = " ".join(
        str(payload.get(key) or "")
        for key in ["finding_type", "title", "summary", "user_a_need", "user_b_need", "resolution_state"]
    )
    return payload


def compact_findings(summary: dict[str, Any]) -> list[dict[str, Any]]:
    session_lookup = {int(session["session_id"]): session for session in summary.get("sessions", [])}
    findings = []
    for index, finding in enumerate(sorted(summary.get("lowfreq_findings", []), key=lambda item: int(item["session_id"])), start=1):
        findings.append(normalize_finding(finding, index, session_lookup))
    return findings


def tokenize(text: str) -> set[str]:
    tokens: set[str] = set()
    for raw in TOKEN_RE.findall(text.lower()):
        tokens.add(raw)
        if re.fullmatch(r"[\u4e00-\u9fff]{3,4}", raw):
            tokens.update(raw[index : index + 2] for index in range(len(raw) - 1))
    return tokens


def similarity(left: dict[str, Any], right: dict[str, Any]) -> float:
    left_tokens = tokenize(str(left.get("merge_text") or ""))
    right_tokens = tokenize(str(right.get("merge_text") or ""))
    if not left_tokens or not right_tokens:
        return 0.0
    overlap = len(left_tokens & right_tokens)
    cosine_like = overlap / math.sqrt(len(left_tokens) * len(right_tokens))
    type_bonus = 0.14 if left.get("finding_type") == right.get("finding_type") else 0.0
    resolution_bonus = 0.04 if left.get("resolution_state") == right.get("resolution_state") else 0.0
    return cosine_like + type_bonus + resolution_bonus


def candidate_groups(
    findings: list[dict[str, Any]],
    *,
    max_session_gap: int,
    similarity_threshold: float,
    max_group_size: int,
) -> list[list[dict[str, Any]]]:
    groups: list[list[dict[str, Any]]] = []
    visited: set[str] = set()
    for finding in findings:
        finding_key = finding["finding_id"]
        if finding_key in visited:
            continue
        group = [finding]
        visited.add(finding_key)
        for other in findings:
            other_key = other["finding_id"]
            if other_key in visited:
                continue
            if abs(int(other["session_id"]) - int(finding["session_id"])) > max_session_gap:
                continue
            if similarity(finding, other) < similarity_threshold:
                continue
            group.append(other)
            visited.add(other_key)
            if len(group) >= max_group_size:
                break
        groups.append(sorted(group, key=lambda item: int(item["session_id"])))
    return groups


def trim_finding(finding: dict[str, Any]) -> dict[str, Any]:
    return {
        "finding_id": finding["finding_id"],
        "session_id": finding["session_id"],
        "finding_type": finding.get("finding_type"),
        "title": finding.get("title"),
        "summary": finding.get("summary"),
        "severity": finding.get("severity"),
        "user_a_need": finding.get("user_a_need"),
        "user_b_need": finding.get("user_b_need"),
        "resolution_state": finding.get("resolution_state"),
        "evidence_message_ids": finding.get("evidence_message_ids", []),
    }


def build_system_prompt(max_session_gap: int, profile: Any) -> str:
    if getattr(profile, "relationship_type", "romantic") != "friends":
        return (
            "你是关系分析低频事件合并器。输入是一小组 session 间隔较近、文本可能相关的 findings。\n"
            "请判断它们是否属于同一段关系事件、同一轮争执/修复/承诺/冷淡延续，或应拆成多个事件。\n"
            f"一般只合并 session_id 间隔不超过 {max_session_gap} 的 finding，但不要求完全连续。\n"
            "不要为了减少数量而硬合并；同一 session 的多个 finding 如果主题不同也必须拆开。\n"
            "只输出 JSON，格式为 schema_version 和 events。每个 event 必须包含 finding_type,title,summary,severity,"
            "user_a_need,user_b_need,resolution_state,session_ids,source_finding_ids,evidence_message_ids,merge_reason。"
        )
    return (
        relationship_prompt_block(profile)
        + "\n"
        "你是关系分析低频事件合并器。输入是一小组 session 间隔较近、文本可能相关的 findings。\n"
        "请判断它们是否属于同一段关系事件、同一轮争执/修复/朋友间约定/冷淡延续，或应拆成多个事件。\n"
        f"一般只合并 session_id 间隔不超过 {max_session_gap} 的 finding，但不要求完全连续。\n"
        "不要为了减少数量而硬合并；同一 session 的多个 finding 如果主题不同也必须拆开。\n"
        "只输出 JSON，格式为 schema_version 和 events。每个 event 必须包含 finding_type,title,summary,severity,"
        "user_a_need,user_b_need,resolution_state,session_ids,source_finding_ids,evidence_message_ids,merge_reason。"
    )


def build_user_content(group: list[dict[str, Any]]) -> str:
    return json.dumps({"findings": [trim_finding(item) for item in group]}, ensure_ascii=False, separators=(",", ":"))


def adapt_payload(payload: Any) -> Any:
    if isinstance(payload, list):
        payload = {"events": payload}
    if not isinstance(payload, dict):
        payload = {"events": []}
    payload["schema_version"] = "analysis.lowfreq_merge.v1"
    if not isinstance(payload.get("events"), list):
        payload["events"] = []
    valid_types = {"conflict", "cold", "repair", "commitment", "future_plan", "boundary", "risk", "other"}
    valid_resolution = {"none", "partial", "resolved", "unknown"}
    for event in payload["events"]:
        if not isinstance(event, dict):
            continue
        if event.get("finding_type") not in valid_types:
            event["finding_type"] = "other"
        if event.get("resolution_state") not in valid_resolution:
            event["resolution_state"] = "unknown"
        try:
            event["severity"] = max(0, min(100, float(event.get("severity", 50))))
        except (TypeError, ValueError):
            event["severity"] = 50
        for key in ["session_ids", "source_finding_ids", "evidence_message_ids"]:
            if not isinstance(event.get(key), list):
                event[key] = []
    return payload


def fallback_event(findings: list[dict[str, Any]], *, reason: str) -> dict[str, Any]:
    session_ids = sorted({int(item["session_id"]) for item in findings})
    evidence_ids: list[str] = []
    for finding in findings:
        for message_id in finding.get("evidence_message_ids", []) or []:
            if message_id not in evidence_ids:
                evidence_ids.append(str(message_id))
    primary = max(findings, key=lambda item: float(item.get("severity") or 0))
    return {
        "event_id": f"event_s{session_ids[0]}_{session_ids[-1]}_{primary['finding_id']}",
        "finding_type": primary.get("finding_type") or "other",
        "title": primary.get("title") or "低频事件",
        "summary": primary.get("summary") or "",
        "severity": max(float(item.get("severity") or 0) for item in findings),
        "user_a_need": primary.get("user_a_need"),
        "user_b_need": primary.get("user_b_need"),
        "resolution_state": primary.get("resolution_state") or "unknown",
        "session_ids": session_ids,
        "source_finding_ids": [item["finding_id"] for item in findings],
        "evidence_message_ids": evidence_ids,
        "merge_reason": reason,
    }


def fallback_split_events(findings: list[dict[str, Any]], *, reason: str) -> list[dict[str, Any]]:
    return [fallback_event([finding], reason=reason) for finding in findings]


def merge_group_with_llm(
    client: OpenAICompatibleClient | None,
    group: list[dict[str, Any]],
    *,
    group_index: int,
    max_session_gap: int,
    max_tokens: int,
    dry_run: bool,
    profile: Any,
) -> list[dict[str, Any]]:
    if len(group) == 1:
        return fallback_split_events(group, reason="single finding")
    if dry_run or client is None:
        return [fallback_event(group, reason="local candidate group")]
    try:
        result = client.complete_json(
            system_prompt=build_system_prompt(max_session_gap, profile),
            user_content=build_user_content(group),
            response_model=LowFrequencyMergeResult,
            response_adapter=adapt_payload,
            request_id=f"lowfreq_merge_group_{group_index:03d}_s{group[0]['session_id']}_{group[-1]['session_id']}",
            max_tokens=max_tokens,
        )
    except Exception as exc:
        return [fallback_event(group, reason=f"llm fallback: {exc}")]
    events = [event.model_dump(mode="json") for event in result.events]
    return events or [fallback_event(group, reason="llm empty fallback")]


def make_client(
    *,
    provider: str | None,
    model: str | None,
    raw_output_dir: Path,
    dry_run: bool,
) -> OpenAICompatibleClient | None:
    if dry_run:
        return None
    try:
        return OpenAICompatibleClient(
            provider=provider,
            model=model,
            raw_output_dir=raw_output_dir,
            timeout_seconds=120,
            max_retries=1,
            temperature=0.1,
        )
    except LLMClientError:
        return None


def normalize_events(events: list[dict[str, Any]], findings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    finding_by_id = {finding["finding_id"]: finding for finding in findings}
    normalized: list[dict[str, Any]] = []
    used: set[str] = set()
    for index, event in enumerate(events, start=1):
        source_ids = [str(item) for item in event.get("source_finding_ids", []) if str(item) in finding_by_id]
        if not source_ids:
            continue
        unused_source_ids = [source_id for source_id in source_ids if source_id not in used]
        if not unused_source_ids:
            continue
        source_ids = unused_source_ids
        used.update(source_ids)
        source_findings = [finding_by_id[source_id] for source_id in source_ids]
        session_ids = sorted({int(item["session_id"]) for item in source_findings})
        evidence_ids: list[str] = []
        for finding in source_findings:
            for message_id in finding.get("evidence_message_ids", []) or []:
                if message_id not in evidence_ids:
                    evidence_ids.append(str(message_id))
        event_id = event.get("event_id") or f"event_{index:03d}_s{session_ids[0]}_{session_ids[-1]}"
        normalized.append(
            {
                **event,
                "event_id": str(event_id),
                "session_ids": session_ids,
                "source_finding_ids": source_ids,
                "evidence_message_ids": evidence_ids,
                "start_session_id": session_ids[0],
                "end_session_id": session_ids[-1],
            }
        )

    for finding in findings:
        if finding["finding_id"] not in used:
            normalized.extend(fallback_split_events([finding], reason="unmatched fallback"))

    normalized.sort(key=lambda item: (item.get("start_session_id", 0), item.get("event_id", "")))
    return normalized


def add_event_times(events: list[dict[str, Any]], summary: dict[str, Any]) -> list[dict[str, Any]]:
    session_lookup = {int(session["session_id"]): session for session in summary.get("sessions", [])}
    for event in events:
        sessions = [session_lookup.get(int(session_id)) for session_id in event.get("session_ids", [])]
        sessions = [session for session in sessions if session]
        if not sessions:
            continue
        event["start_time"] = sessions[0].get("start_time")
        event["end_time"] = sessions[-1].get("end_time")
        event["message_count"] = sum(int(session.get("message_count") or 0) for session in sessions)
    return events


def build_counts(events: list[dict[str, Any]]) -> tuple[dict[str, int], dict[str, int]]:
    finding_counts = Counter(str(event.get("finding_type") or "other") for event in events)
    resolution_counts = Counter(str(event.get("resolution_state") or "unknown") for event in events)
    return dict(finding_counts), dict(resolution_counts)


def write_outputs(summary: dict[str, Any], events: list[dict[str, Any]], output_path: Path, summary_output_path: Path) -> None:
    event_counts, resolution_counts = build_counts(events)
    payload = {
        "schema_version": "analysis.lowfreq_merge.v1",
        "event_count": len(events),
        "finding_counts": event_counts,
        "resolution_counts": resolution_counts,
        "events": events,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    updated_summary = dict(summary)
    updated_summary["merged_lowfreq_events_count"] = len(events)
    updated_summary["merged_finding_counts"] = event_counts
    updated_summary["merged_resolution_counts"] = resolution_counts
    updated_summary["merged_lowfreq_events"] = events
    summary_output_path.write_text(json.dumps(updated_summary, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    load_env_file()
    args = parse_args()
    summary_path = Path(args.summary)
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    profile = load_relationship_profile(args.relationship_profile)
    findings = compact_findings(summary)
    groups = candidate_groups(
        findings,
        max_session_gap=args.max_session_gap,
        similarity_threshold=args.similarity_threshold,
        max_group_size=args.max_group_size,
    )
    client = make_client(
        provider=args.provider,
        model=args.model,
        raw_output_dir=Path(args.raw_output_dir),
        dry_run=args.dry_run,
    )
    raw_events: list[dict[str, Any]] = []
    for index, group in enumerate(groups, start=1):
        if len(group) > 1:
            print(
                json.dumps(
                    {
                        "group": index,
                        "size": len(group),
                        "sessions": [item["session_id"] for item in group],
                    },
                    ensure_ascii=False,
                ),
                flush=True,
            )
        raw_events.extend(
            merge_group_with_llm(
                client,
                group,
                group_index=index,
                max_session_gap=args.max_session_gap,
                max_tokens=args.max_tokens,
                dry_run=args.dry_run,
                profile=profile,
            )
        )
    events = add_event_times(normalize_events(raw_events, findings), summary)
    write_outputs(summary, events, Path(args.output), Path(args.summary_output))
    print(
        json.dumps(
            {
                "output": args.output,
                "summary_output": args.summary_output,
                "input_findings": len(findings),
                "candidate_groups": len(groups),
                "multi_finding_groups": sum(1 for group in groups if len(group) > 1),
                "merged_events": len(events),
                "multi_finding_events": sum(1 for event in events if len(event.get("source_finding_ids", [])) > 1),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
