from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

from wechat_relationship_ai.rag.search_index import DEFAULT_INDEX_PATH, search_index


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run a local lightweight RAG query over the search index.")
    parser.add_argument("query")
    parser.add_argument("--index", default=str(DEFAULT_INDEX_PATH))
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--doc-type", choices=["session", "finding"], default=None)
    parser.add_argument("--session-id-upper-bound", type=int, default=None)
    return parser.parse_args()


def answer_from_results(query: str, results: list[dict[str, Any]]) -> dict[str, Any]:
    session_ids = sorted({int(result["session_id"]) for result in results if result.get("session_id") is not None})
    doc_type_counts = Counter(str(result.get("doc_type", "unknown")) for result in results)
    finding_type_counts = Counter(
        str(result.get("metadata", {}).get("finding_type"))
        for result in results
        if result.get("metadata", {}).get("finding_type")
    )
    flag_counts = Counter()
    for result in results:
        flag_counts.update(result.get("metadata", {}).get("flags", []))

    top_evidence = [
        {
            "doc_id": result.get("doc_id"),
            "doc_type": result.get("doc_type"),
            "session_id": result.get("session_id"),
            "title": result.get("title"),
            "score": result.get("score"),
            "metadata": result.get("metadata", {}),
            "snippet": str(result.get("text", "")).replace("\n", " ")[:240],
        }
        for result in results[:5]
    ]
    return {
        "query": query,
        "summary": {
            "matched_documents": len(results),
            "matched_sessions": len(session_ids),
            "session_ids": session_ids[:30],
            "doc_type_counts": dict(doc_type_counts),
            "finding_type_counts": dict(finding_type_counts),
            "flag_counts": dict(flag_counts),
        },
        "top_evidence": top_evidence,
    }


def run_query(
    index: dict[str, Any],
    query: str,
    *,
    limit: int = 8,
    doc_type: str | None = None,
    session_id_upper_bound: int | None = None,
) -> dict[str, Any]:
    results = search_index(
        index,
        query,
        limit=limit,
        doc_type=doc_type,
        session_id_upper_bound=session_id_upper_bound,
    )
    return answer_from_results(query, results)


def main() -> None:
    args = parse_args()
    index = json.loads(Path(args.index).read_text(encoding="utf-8"))
    print(
        json.dumps(
            run_query(
                index,
                args.query,
                limit=args.limit,
                doc_type=args.doc_type,
                session_id_upper_bound=args.session_id_upper_bound,
            ),
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
