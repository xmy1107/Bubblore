from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any

from wechat_relationship_ai.services.object_paths import object_path

DEFAULT_SUMMARY_PATH = object_path("summary", "data/derived/analysis/analysis_summary.json")
DEFAULT_INDEX_PATH = object_path("search_index", "data/derived/rag/search_index.json")

TOKEN_RE = re.compile(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]{1,4}")
METRIC_KEYS = [
    "user_a_emotion_score",
    "user_b_emotion_score",
    "sweetness_score",
    "care_score",
    "coldness_score",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build a lightweight local search index from analysis summary.")
    parser.add_argument("--summary", default=str(DEFAULT_SUMMARY_PATH))
    parser.add_argument("--output", default=str(DEFAULT_INDEX_PATH))
    return parser.parse_args()


def tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for raw in TOKEN_RE.findall(text.lower()):
        if not raw.strip():
            continue
        tokens.append(raw)
        if re.fullmatch(r"[\u4e00-\u9fff]{3,4}", raw):
            tokens.extend(raw[index : index + 2] for index in range(len(raw) - 1))
    return tokens


def build_session_document(session: dict[str, Any]) -> dict[str, Any]:
    session_id = int(session["session_id"])
    parts = [
        f"session {session_id}",
        str(session.get("start_time", "")),
        str(session.get("end_time", "")),
        str(session.get("vibe", "")),
        " ".join(session.get("flags", [])),
    ]
    for key in METRIC_KEYS:
        parts.append(f"{key} {session.get(key)}")
    text = "\n".join(parts)
    return {
        "doc_id": f"session:{session_id}",
        "doc_type": "session",
        "session_id": session_id,
        "title": f"Session {session_id}",
        "text": text,
        "metadata": {
            "flags": session.get("flags", []),
            "start_time": session.get("start_time"),
            "end_time": session.get("end_time"),
            "scores": {key: session.get(key) for key in METRIC_KEYS},
            "evidence_message_ids": session.get("evidence_message_ids", []),
        },
    }


def build_finding_document(finding: dict[str, Any]) -> dict[str, Any]:
    session_id = int(finding["session_id"])
    finding_type = str(finding.get("finding_type", "other"))
    title = str(finding.get("title", ""))
    stable_key = hashlib.sha1(
        json.dumps(
            {
                "session_id": session_id,
                "finding_type": finding_type,
                "title": title,
                "summary": finding.get("summary", ""),
            },
            ensure_ascii=False,
            sort_keys=True,
        ).encode("utf-8")
    ).hexdigest()[:12]
    parts = [
        f"session {session_id}",
        finding_type,
        title,
        str(finding.get("summary", "")),
        str(finding.get("resolution_state", "")),
        str(finding.get("user_a_need", "")),
        str(finding.get("user_b_need", "")),
    ]
    return {
        "doc_id": f"finding:{session_id}:{finding_type}:{stable_key}",
        "doc_type": "finding",
        "session_id": session_id,
        "title": title or f"{finding_type} finding",
        "text": "\n".join(parts),
        "metadata": {
            "finding_type": finding_type,
            "severity": finding.get("severity"),
            "resolution_state": finding.get("resolution_state"),
            "evidence_message_ids": finding.get("evidence_message_ids", []),
        },
    }


def build_index(summary: dict[str, Any]) -> dict[str, Any]:
    documents = [
        *[build_session_document(session) for session in summary.get("sessions", [])],
        *[build_finding_document(finding) for finding in summary.get("lowfreq_findings", [])],
    ]
    document_frequencies: Counter[str] = Counter()
    for document in documents:
        tokens = tokenize(document["text"])
        document["tokens"] = tokens
        document["term_counts"] = dict(Counter(tokens))
        document_frequencies.update(set(tokens))

    return {
        "schema_version": "search_index.v1",
        "document_count": len(documents),
        "document_frequencies": dict(document_frequencies),
        "documents": documents,
    }


def search_index(
    index: dict[str, Any],
    query: str,
    *,
    limit: int = 10,
    doc_type: str | None = None,
    session_id_upper_bound: int | None = None,
) -> list[dict[str, Any]]:
    query_tokens = tokenize(query)
    if not query_tokens:
        return []

    query_counts = Counter(query_tokens)
    document_count = max(1, int(index.get("document_count") or len(index.get("documents", []))))
    document_frequencies = index.get("document_frequencies", {})
    results: list[dict[str, Any]] = []
    for document in index.get("documents", []):
        if doc_type and document.get("doc_type") != doc_type:
            continue
        if session_id_upper_bound is not None and int(document.get("session_id", 0)) > session_id_upper_bound:
            continue
        term_counts = document.get("term_counts", {})
        score = 0.0
        for token, query_count in query_counts.items():
            tf = float(term_counts.get(token, 0))
            if tf <= 0:
                continue
            df = float(document_frequencies.get(token, 0))
            idf = math.log((1 + document_count) / (1 + df)) + 1
            score += (1 + math.log(tf)) * idf * query_count
        if score <= 0:
            continue
        results.append(
            {
                "score": round(score, 4),
                "doc_id": document.get("doc_id"),
                "doc_type": document.get("doc_type"),
                "session_id": document.get("session_id"),
                "title": document.get("title"),
                "text": document.get("text"),
                "metadata": document.get("metadata", {}),
            }
        )
    results.sort(key=lambda item: item["score"], reverse=True)
    return results[:limit]


def main() -> None:
    args = parse_args()
    summary_path = Path(args.summary)
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    index = build_index(summary)
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"output": str(output_path), "documents": index["document_count"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
