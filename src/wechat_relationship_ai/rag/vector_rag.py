from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
from pathlib import Path
from typing import Any

from wechat_relationship_ai.domain.relationship_profile import profile_from_payload
from wechat_relationship_ai.services.object_paths import object_path

DEFAULT_MESSAGES_PATH = object_path("messages_redacted", "data/derived/messages_redacted.jsonl")
DEFAULT_SESSIONS_PATH = object_path("sessions_redacted", "data/derived/sessions_redacted.json")
DEFAULT_SUMMARY_PATH = object_path("summary", "data/derived/analysis/analysis_summary.json")
DEFAULT_INDEX_PATH = object_path("vector_index", "data/derived/rag/vector_index.jsonl")
DEFAULT_MODEL_NAME = "hashing"
HASHING_DIMS = 512
TOKEN_RE = re.compile(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]{1,4}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build/query a lightweight vector RAG index.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    build = subparsers.add_parser("build", help="Build vector index from redacted messages and analysis summary.")
    build.add_argument("--messages", default=str(DEFAULT_MESSAGES_PATH))
    build.add_argument("--sessions", default=str(DEFAULT_SESSIONS_PATH))
    build.add_argument("--summary", default=str(DEFAULT_SUMMARY_PATH))
    build.add_argument("--output", default=str(DEFAULT_INDEX_PATH))
    build.add_argument("--model", default=os.environ.get("WECHAT_AI_EMBEDDING_MODEL", DEFAULT_MODEL_NAME))
    build.add_argument("--message-window", type=int, default=12)
    build.add_argument("--message-step", type=int, default=8)

    query = subparsers.add_parser("query", help="Query vector index.")
    query.add_argument("query")
    query.add_argument("--index", default=str(DEFAULT_INDEX_PATH))
    query.add_argument("--model", default=os.environ.get("WECHAT_AI_EMBEDDING_MODEL", DEFAULT_MODEL_NAME))
    query.add_argument("--limit", type=int, default=8)
    query.add_argument("--session-id-upper-bound", type=int, default=None)
    query.add_argument("--chunk-type", choices=["message_window", "session_analysis", "finding"], default=None)
    return parser.parse_args()


def load_embedding_model(model_name: str):
    if model_name == "hashing":
        return None
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(model_name)


def normalize_vector(vector: list[float]) -> list[float]:
    norm = math.sqrt(sum(value * value for value in vector))
    if norm <= 0:
        return vector
    return [value / norm for value in vector]


def embed_texts(model: Any, texts: list[str]) -> list[list[float]]:
    if model is None:
        return [hashing_embedding(text) for text in texts]
    vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return [list(map(float, vector)) for vector in vectors]


def tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for raw in TOKEN_RE.findall(text.lower()):
        if not raw.strip():
            continue
        tokens.append(raw)
        if re.fullmatch(r"[\u4e00-\u9fff]{3,4}", raw):
            tokens.extend(raw[index : index + 2] for index in range(len(raw) - 1))
    return tokens


def hashing_embedding(text: str, dims: int = HASHING_DIMS) -> list[float]:
    vector = [0.0] * dims
    for token in tokenize(text):
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        value = int.from_bytes(digest, "big")
        index = value % dims
        sign = 1.0 if ((value >> 1) & 1) else -1.0
        vector[index] += sign
    return normalize_vector(vector)


def iter_messages(path: Path) -> list[dict[str, Any]]:
    messages = []
    with path.open("r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                messages.append(json.loads(line))
    return messages


def iter_sessions(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, list):
        raise ValueError(f"sessions file must contain a list: {path}")
    return [item for item in payload if isinstance(item, dict)]


def build_message_chunks(messages: list[dict[str, Any]], *, window: int, step: int) -> list[dict[str, Any]]:
    by_session: dict[int | None, list[dict[str, Any]]] = {}
    current_bucket: list[dict[str, Any]] = []
    for message in messages:
        # messages.jsonl does not carry session_id, so keep chronological windows as evidence chunks.
        current_bucket.append(message)
    by_session[None] = current_bucket

    chunks: list[dict[str, Any]] = []
    chunk_index = 0
    for session_id, bucket in by_session.items():
        for start in range(0, len(bucket), step):
            window_messages = bucket[start : start + window]
            if not window_messages:
                break
            text = "\n".join(
                f"[{message.get('time')}] {message.get('sender')}: {message.get('text')}"
                for message in window_messages
                if message.get("text")
            ).strip()
            if not text:
                continue
            chunks.append(
                {
                    "chunk_id": f"message_window:{chunk_index}",
                    "chunk_type": "message_window",
                    "session_id": session_id,
                    "start_time": window_messages[0].get("time"),
                    "end_time": window_messages[-1].get("time"),
                    "message_ids": [message.get("message_id") for message in window_messages],
                    "text": text,
                    "metadata": {},
                }
            )
            chunk_index += 1
            if start + window >= len(bucket):
                break
    return chunks


def build_session_message_chunks(sessions: list[dict[str, Any]], *, window: int, step: int) -> list[dict[str, Any]]:
    chunks: list[dict[str, Any]] = []
    chunk_index = 0
    for session in sessions:
        try:
            session_id = int(session.get("session_id"))
        except (TypeError, ValueError):
            continue
        messages = [message for message in session.get("messages", []) if isinstance(message, dict)]
        for start in range(0, len(messages), step):
            window_messages = messages[start : start + window]
            if not window_messages:
                break
            text = "\n".join(
                f"[{message.get('time')}] {message.get('sender')}: {message.get('text')}"
                for message in window_messages
                if message.get("text")
            ).strip()
            if not text:
                continue
            chunks.append(
                {
                    "chunk_id": f"message_window:{session_id}:{chunk_index}",
                    "chunk_type": "message_window",
                    "session_id": session_id,
                    "start_time": window_messages[0].get("time"),
                    "end_time": window_messages[-1].get("time"),
                    "message_ids": [message.get("message_id") for message in window_messages],
                    "text": text,
                    "metadata": {"session_id": session_id},
                }
            )
            chunk_index += 1
            if start + window >= len(messages):
                break
    return chunks


def build_summary_chunks(summary: dict[str, Any]) -> list[dict[str, Any]]:
    chunks: list[dict[str, Any]] = []
    profile = profile_from_payload(summary)
    for session in summary.get("sessions", []):
        session_id = int(session["session_id"])
        text = "\n".join(
            [
                f"Session {session_id}",
                f"time: {session.get('start_time')} - {session.get('end_time')}",
                f"vibe: {session.get('vibe')}",
                f"flags: {' '.join(session.get('flags', []))}",
                f"{profile.participant_a_label}情绪: {session.get('user_a_emotion_score')}",
                f"{profile.participant_b_label}情绪: {session.get('user_b_emotion_score')}",
                f"{profile.closeness_metric_label}: {session.get('sweetness_score')}",
                f"关心: {session.get('care_score')}",
                f"冷淡: {session.get('coldness_score')}",
            ]
        )
        chunks.append(
            {
                "chunk_id": f"session_analysis:{session_id}",
                "chunk_type": "session_analysis",
                "session_id": session_id,
                "start_time": session.get("start_time"),
                "end_time": session.get("end_time"),
                "message_ids": session.get("evidence_message_ids", []),
                "text": text,
                "metadata": {"flags": session.get("flags", [])},
            }
        )

    for index, finding in enumerate(summary.get("lowfreq_findings", []), start=1):
        session_id = int(finding["session_id"])
        text = "\n".join(
            [
                f"Session {session_id}",
                str(finding.get("finding_type", "")),
                str(finding.get("title", "")),
                str(finding.get("summary", "")),
                f"severity: {finding.get('severity')}",
                f"resolution: {finding.get('resolution_state')}",
                f"{profile.participant_a_label}需要: {finding.get('user_a_need')}",
                f"{profile.participant_b_label}需要: {finding.get('user_b_need')}",
            ]
        )
        chunks.append(
            {
                "chunk_id": f"finding:{session_id}:{index}",
                "chunk_type": "finding",
                "session_id": session_id,
                "start_time": None,
                "end_time": None,
                "message_ids": finding.get("evidence_message_ids", []),
                "text": text,
                "metadata": {
                    "finding_type": finding.get("finding_type"),
                    "severity": finding.get("severity"),
                    "resolution_state": finding.get("resolution_state"),
                },
            }
        )
    return chunks


def write_index(path: Path, chunks: list[dict[str, Any]], vectors: list[list[float]], *, model_name: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        meta = {"schema_version": "vector_index.v1", "embedding_model": model_name, "chunk_count": len(chunks)}
        file.write(json.dumps({"meta": meta}, ensure_ascii=False) + "\n")
        for chunk, vector in zip(chunks, vectors):
            file.write(json.dumps({**chunk, "embedding": normalize_vector(vector)}, ensure_ascii=False) + "\n")


def load_index(path: Path) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    meta: dict[str, Any] = {}
    chunks: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as file:
        for line_number, line in enumerate(file, start=1):
            if not line.strip():
                continue
            payload = json.loads(line)
            if line_number == 1 and "meta" in payload:
                meta = payload["meta"]
                continue
            chunks.append(payload)
    return meta, chunks


def cosine(left: list[float], right: list[float]) -> float:
    return sum(a * b for a, b in zip(left, right))


def query_index(
    index_path: Path,
    query: str,
    *,
    model_name: str | None = None,
    limit: int = 8,
    session_id_upper_bound: int | None = None,
    chunk_type: str | None = None,
) -> dict[str, Any]:
    meta, chunks = load_index(index_path)
    selected_model = model_name or meta.get("embedding_model") or DEFAULT_MODEL_NAME
    model = load_embedding_model(selected_model)
    return query_loaded_index(
        meta,
        chunks,
        query,
        model_name=selected_model,
        model=model,
        limit=limit,
        session_id_upper_bound=session_id_upper_bound,
        chunk_type=chunk_type,
    )


def query_loaded_index(
    meta: dict[str, Any],
    chunks: list[dict[str, Any]],
    query: str,
    *,
    model_name: str | None = None,
    model: Any = None,
    limit: int = 8,
    session_id_upper_bound: int | None = None,
    chunk_type: str | None = None,
) -> dict[str, Any]:
    selected_model = model_name or meta.get("embedding_model") or DEFAULT_MODEL_NAME
    embedding_model = None if selected_model == "hashing" else model or load_embedding_model(selected_model)
    query_input = query if selected_model == "hashing" else f"为这个句子生成表示以用于检索相关文章：{query}"
    query_vector = normalize_vector(embed_texts(embedding_model, [query_input])[0])
    results: list[dict[str, Any]] = []
    for chunk in chunks:
        if chunk_type and chunk.get("chunk_type") != chunk_type:
            continue
        if session_id_upper_bound is not None:
            session_id = chunk.get("session_id")
            if session_id is not None and int(session_id) > session_id_upper_bound:
                continue
        score = cosine(query_vector, chunk.get("embedding", []))
        results.append(
            {
                "score": round(score, 5),
                "chunk_id": chunk.get("chunk_id"),
                "chunk_type": chunk.get("chunk_type"),
                "session_id": chunk.get("session_id"),
                "start_time": chunk.get("start_time"),
                "end_time": chunk.get("end_time"),
                "message_ids": chunk.get("message_ids", []),
                "text": chunk.get("text"),
                "metadata": chunk.get("metadata", {}),
            }
        )
    results.sort(key=lambda item: item["score"], reverse=True)
    return {"query": query, "meta": meta, "results": results[:limit]}


def build_index(
    *,
    messages_path: Path,
    sessions_path: Path | None,
    summary_path: Path,
    output_path: Path,
    model_name: str,
    message_window: int,
    message_step: int,
) -> dict[str, Any]:
    sessions = iter_sessions(sessions_path) if sessions_path else []
    messages = [] if sessions else iter_messages(messages_path)
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    chunks = [
        *(
            build_session_message_chunks(sessions, window=message_window, step=message_step)
            if sessions
            else build_message_chunks(messages, window=message_window, step=message_step)
        ),
        *build_summary_chunks(summary),
    ]
    model = load_embedding_model(model_name)
    vectors = embed_texts(model, [chunk["text"] for chunk in chunks])
    write_index(output_path, chunks, vectors, model_name=model_name)
    return {"output": str(output_path), "chunks": len(chunks), "embedding_model": model_name}


def main() -> None:
    args = parse_args()
    if args.command == "build":
        print(
            json.dumps(
                build_index(
                    messages_path=Path(args.messages),
                    sessions_path=Path(args.sessions) if args.sessions else None,
                    summary_path=Path(args.summary),
                    output_path=Path(args.output),
                    model_name=args.model,
                    message_window=args.message_window,
                    message_step=args.message_step,
                ),
                ensure_ascii=False,
            )
        )
        return
    if args.command == "query":
        print(
            json.dumps(
                query_index(
                    Path(args.index),
                    args.query,
                    model_name=args.model,
                    limit=args.limit,
                    session_id_upper_bound=args.session_id_upper_bound,
                    chunk_type=args.chunk_type,
                ),
                ensure_ascii=False,
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
