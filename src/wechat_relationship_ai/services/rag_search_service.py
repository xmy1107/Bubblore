from __future__ import annotations

import re
from collections.abc import Callable
from datetime import datetime
from typing import Any

from wechat_relationship_ai.rag.rag_query import run_query
from wechat_relationship_ai.rag.search_index import search_index
from wechat_relationship_ai.services.analysis_service import build_session_lookup, parse_time


QUERY_STOPWORDS = {
    "相关",
    "有关",
    "一点",
    "没有",
    "没列",
    "列出",
    "列一下",
    "看看",
    "帮我",
    "分析",
    "问题",
    "聊天",
    "记录",
    "证据",
    "事件",
    "session",
}
QUERY_SINGLE_CHAR_TERMS = {"钱"}
QUERY_TERM_EXPANSIONS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "付出",
        (
            "付出",
            "支持",
            "帮助",
            "照顾",
            "承担",
            "安排",
            "让步",
            "迁就",
            "陪伴",
            "操心",
            "关心",
            "接送",
        ),
    ),
    (
        "钱",
        (
            "钱",
            "转账",
            "红包",
            "付款",
            "收款",
            "打钱",
            "收钱",
            "花钱",
            "买单",
            "消费",
            "礼物",
            "金额",
            "账单",
            "借钱",
            "还钱",
            "欠钱",
            "aa",
            "AA",
            "房租",
            "车费",
            "饭钱",
            "请客",
            "代付",
            "报销",
            "工资",
            "赚钱",
        ),
    ),
    (
        "转账",
        (
            "转账",
            "红包",
            "付款",
            "收款",
            "打钱",
            "收钱",
            "金额",
            "账单",
            "借钱",
            "还钱",
            "代付",
        ),
    ),
)
QUERY_TOPIC_TERMS = {
    "support": {
        "付出",
        "支持",
        "帮助",
        "照顾",
        "承担",
        "安排",
        "让步",
        "迁就",
        "陪伴",
        "操心",
        "关心",
        "接送",
    },
    "money": {
        "钱",
        "转账",
        "红包",
        "付款",
        "收款",
        "打钱",
        "收钱",
        "花钱",
        "买单",
        "消费",
        "礼物",
        "金额",
        "账单",
        "借钱",
        "还钱",
        "欠钱",
        "aa",
        "AA",
        "房租",
        "车费",
        "饭钱",
        "请客",
        "代付",
        "报销",
        "工资",
        "赚钱",
    },
}


def unique_query_terms(terms: list[str], *, limit: int = 36) -> list[str]:
    unique: list[str] = []
    seen: set[str] = set()
    for term in terms:
        cleaned = str(term or "").strip()
        if not cleaned:
            continue
        folded = cleaned.lower()
        if folded in seen:
            continue
        if len(cleaned) == 1 and cleaned not in QUERY_SINGLE_CHAR_TERMS:
            continue
        if folded in QUERY_STOPWORDS or cleaned in QUERY_STOPWORDS:
            continue
        seen.add(folded)
        unique.append(cleaned)
        if len(unique) >= limit:
            break
    return unique


def extract_query_terms(query: str) -> list[str]:
    query = str(query or "").strip()
    if not query:
        return []
    lower_query = query.lower()
    priority_terms: list[str] = []
    generated_terms: list[str] = []
    for trigger, expansions in QUERY_TERM_EXPANSIONS:
        if trigger.lower() in lower_query:
            priority_terms.extend(expansions)
    for raw in re.findall(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]+", query):
        if re.fullmatch(r"[A-Za-z0-9_]+", raw):
            generated_terms.append(raw.lower())
            continue
        if len(raw) <= 8:
            generated_terms.append(raw)
        for char in raw:
            if char in QUERY_SINGLE_CHAR_TERMS:
                priority_terms.append(char)
        for size in (2, 3, 4):
            if len(raw) < size:
                continue
            generated_terms.extend(raw[index : index + size] for index in range(len(raw) - size + 1))
    generated_terms.sort(key=lambda item: (-(item in query), -len(item), item))
    return unique_query_terms([*priority_terms, *generated_terms])


def matching_query_terms(text: str, terms: list[str]) -> list[str]:
    folded_text = text.lower()
    matches = [term for term in terms if term.lower() in folded_text]
    return unique_query_terms(matches, limit=12)


def query_topics_for_terms(terms: list[str]) -> list[str]:
    topics: list[str] = []
    lowered_topics = {
        topic: {item.lower() for item in topic_terms}
        for topic, topic_terms in QUERY_TOPIC_TERMS.items()
    }
    for term in terms:
        folded = term.lower()
        for topic, topic_terms in lowered_topics.items():
            if folded in topic_terms:
                topics.append(topic)
    return unique_query_terms(topics, limit=6)


def message_text(message: dict[str, Any]) -> str:
    return str(message.get("text") or "")


def merge_ranked_results(primary: list[dict[str, Any]], secondary: list[dict[str, Any]], *, limit: int) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    seen: set[tuple[Any, Any]] = set()
    for item in [*primary, *secondary]:
        key = (item.get("chunk_type"), item.get("chunk_id"))
        if key in seen:
            continue
        seen.add(key)
        merged.append(item)
        if len(merged) >= limit:
            break
    return merged


def enrich_with_session_time(item: dict[str, Any], session_lookup: dict[int, dict[str, Any]]) -> dict[str, Any]:
    enriched = dict(item)
    metadata = dict(enriched.get("metadata") or {})
    try:
        session_id = int(enriched.get("session_id"))
    except (TypeError, ValueError):
        session = find_summary_session_by_time(enriched, session_lookup)
        if not session:
            return enriched
        session_id = int(session["session_id"])
        enriched["session_id"] = session_id
        metadata["session_id_match_strategy"] = "time_match"
        enriched["metadata"] = metadata
        return apply_summary_session_metadata(enriched, session)

    session = session_lookup.get(session_id)
    if not session:
        session = find_summary_session_by_time(enriched, session_lookup)
        if session:
            metadata["original_session_id"] = session_id
            metadata["session_id_match_strategy"] = "time_match"
            enriched["session_id"] = int(session["session_id"])
            enriched["metadata"] = metadata
            return apply_summary_session_metadata(enriched, session)
        return enriched

    if has_comparable_times(enriched, session) and not session_times_match(enriched, session):
        matched = find_summary_session_by_time(enriched, session_lookup)
        if matched:
            metadata["original_session_id"] = session_id
            metadata["session_id_match_strategy"] = "time_match"
            enriched["session_id"] = int(matched["session_id"])
            enriched["metadata"] = metadata
            return apply_summary_session_metadata(enriched, matched)
        metadata["session_id_match_strategy"] = "id_time_mismatch"
        enriched["metadata"] = metadata
        return enriched

    metadata["session_id_match_strategy"] = "session_id"
    enriched["metadata"] = metadata
    return apply_summary_session_metadata(enriched, session)


def apply_summary_session_metadata(item: dict[str, Any], session: dict[str, Any]) -> dict[str, Any]:
    enriched = dict(item)
    if not enriched.get("start_time"):
        enriched["start_time"] = session.get("start_time")
    if not enriched.get("end_time"):
        enriched["end_time"] = session.get("end_time")
    if not enriched.get("message_count"):
        enriched["message_count"] = session.get("message_count")
    metadata = dict(enriched.get("metadata") or {})
    metadata.setdefault("start_time", session.get("start_time"))
    metadata.setdefault("end_time", session.get("end_time"))
    metadata.setdefault("message_count", session.get("message_count"))
    enriched["metadata"] = metadata
    return enriched


def find_summary_session_by_time(item: dict[str, Any], session_lookup: dict[int, dict[str, Any]]) -> dict[str, Any] | None:
    for session in session_lookup.values():
        if session_times_match(item, session):
            return session
    for session in session_lookup.values():
        if result_time_within_session(item, session):
            return session
    return None


def has_comparable_times(left: dict[str, Any], right: dict[str, Any]) -> bool:
    return all(
        [
            parse_time(left.get("start_time")),
            parse_time(left.get("end_time")),
            parse_time(right.get("start_time")),
            parse_time(right.get("end_time")),
        ]
    )


def session_times_match(left: dict[str, Any], right: dict[str, Any]) -> bool:
    left_start = parse_time(left.get("start_time"))
    left_end = parse_time(left.get("end_time"))
    right_start = parse_time(right.get("start_time"))
    right_end = parse_time(right.get("end_time"))
    if not all([left_start, left_end, right_start, right_end]):
        return False
    return seconds_apart(left_start, right_start) <= 1 and seconds_apart(left_end, right_end) <= 1


def result_time_within_session(item: dict[str, Any], session: dict[str, Any]) -> bool:
    item_start = parse_time(item.get("start_time"))
    item_end = parse_time(item.get("end_time"))
    session_start = parse_time(session.get("start_time"))
    session_end = parse_time(session.get("end_time"))
    if not all([item_start, item_end, session_start, session_end]):
        return False
    return compare_datetimes(session_start, item_start) <= 0 and compare_datetimes(item_end, session_end) <= 0


def compare_datetimes(left: datetime, right: datetime) -> int:
    try:
        if left < right:
            return -1
        if left > right:
            return 1
        return 0
    except TypeError:
        left_naive = left.replace(tzinfo=None)
        right_naive = right.replace(tzinfo=None)
        if left_naive < right_naive:
            return -1
        if left_naive > right_naive:
            return 1
        return 0


def seconds_apart(left: datetime, right: datetime) -> float:
    try:
        return abs((left - right).total_seconds())
    except TypeError:
        return abs((left.replace(tzinfo=None) - right.replace(tzinfo=None)).total_seconds())


class RagSearchService:
    def __init__(
        self,
        *,
        session_loader: Callable[[], dict[int, dict[str, Any]]] | None = None,
        summary_loader: Callable[[], dict[str, Any]] | None = None,
    ) -> None:
        self._session_loader = session_loader or (lambda: {})
        self._summary_loader = summary_loader or (lambda: {})

    def search(
        self,
        index: dict[str, Any],
        query: str,
        *,
        display_query: str | None = None,
        limit: int = 10,
        doc_type: str | None = None,
        session_id_upper_bound: int | None = None,
    ) -> dict[str, Any]:
        return {
            "query": display_query or query,
            "results": search_index(
                index,
                query,
                limit=limit,
                doc_type=doc_type,
                session_id_upper_bound=session_id_upper_bound,
            ),
        }

    def rag_query(
        self,
        index: dict[str, Any],
        query: str,
        *,
        display_query: str | None = None,
        limit: int = 8,
        doc_type: str | None = None,
        session_id_upper_bound: int | None = None,
    ) -> dict[str, Any]:
        result = run_query(
            index,
            query,
            limit=limit,
            doc_type=doc_type,
            session_id_upper_bound=session_id_upper_bound,
        )
        result["query"] = display_query or query
        return result

    def build_keyword_message_matches(
        self,
        query: str,
        *,
        chunk_type: str | None,
        session_id_upper_bound: int | None,
    ) -> list[dict[str, Any]]:
        if chunk_type and chunk_type != "message_window":
            return []
        needle = query.strip()
        terms = extract_query_terms(needle)
        if len(needle) < 2 and not terms:
            return []
        results: list[dict[str, Any]] = []
        folded_needle = needle.lower()
        query_topics = set(query_topics_for_terms(terms))
        for session_id, session in self._session_loader().items():
            if session_id_upper_bound is not None and session_id > session_id_upper_bound:
                continue
            hits: list[dict[str, Any]] = []
            matched_terms: list[str] = []
            matched_topics: list[str] = []
            exact_hit = False
            for message in session.get("messages", []):
                if not isinstance(message, dict):
                    continue
                text = message_text(message)
                term_hits = matching_query_terms(text, terms)
                message_exact_hit = len(needle) >= 2 and folded_needle in text.lower()
                if not term_hits and not message_exact_hit:
                    continue
                if message_exact_hit:
                    exact_hit = True
                matched_terms.extend(term_hits)
                matched_topics.extend(query_topics_for_terms(term_hits))
                hits.append(message)
            if not hits:
                continue
            distinct_terms = unique_query_terms(matched_terms, limit=12)
            distinct_topics = unique_query_terms(matched_topics, limit=6)
            topic_priority = len(distinct_topics) + (1 if "money" in query_topics and "money" in distinct_topics else 0)
            score = round(
                1.0
                + min(len(hits), 25) * 0.015
                + min(len(distinct_terms), 8) * 0.035
                + len(distinct_topics) * 0.18
                + (0.12 if "money" in query_topics and "money" in distinct_topics else 0)
                + (0.08 if exact_hit else 0),
                5,
            )
            first = hits[0]
            last = hits[-1]
            text = "\n".join(f"{message.get('sender')}: {message.get('text')}" for message in hits[:8])
            if len(hits) > 8:
                text += f"\n... 本 session 另有 {len(hits) - 8} 条命中"
            results.append(
                {
                    "score": score,
                    "chunk_id": f"keyword_message:{session_id}",
                    "chunk_type": "message_window",
                    "session_id": session_id,
                    "start_time": first.get("time") or session.get("start_time"),
                    "end_time": last.get("time") or session.get("end_time"),
                    "message_ids": [message.get("message_id") for message in hits],
                    "text": text,
                    "metadata": {
                        "match_type": "keyword" if not exact_hit else "exact_or_keyword",
                        "hit_count": len(hits),
                        "matched_terms": distinct_terms,
                        "matched_topics": distinct_topics,
                        "topic_priority": topic_priority,
                        "start_time": session.get("start_time"),
                        "end_time": session.get("end_time"),
                        "message_count": session.get("message_count"),
                    },
                }
            )
        results.sort(
            key=lambda item: (
                -(item.get("metadata", {}).get("topic_priority") or 0),
                -float(item.get("score") or 0),
                -(item.get("metadata", {}).get("hit_count") or 0),
                parse_time(item.get("start_time")) or datetime.max,
                item.get("session_id") or 0,
            )
        )
        return results

    def query_hybrid_vector_index(
        self,
        meta: dict[str, Any],
        chunks: list[dict[str, Any]],
        query: str,
        *,
        model_name: str,
        model: Any,
        limit: int,
        chunk_type: str | None = None,
        session_id_upper_bound: int | None = None,
        summary: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        from wechat_relationship_ai.rag.vector_rag import query_loaded_index

        vector_result = query_loaded_index(
            meta,
            chunks,
            query,
            model_name=model_name,
            model=model,
            limit=max(limit, 30),
            session_id_upper_bound=session_id_upper_bound,
            chunk_type=chunk_type,
        )
        keyword_matches = self.build_keyword_message_matches(
            query,
            chunk_type=chunk_type,
            session_id_upper_bound=session_id_upper_bound,
        )
        session_lookup = build_session_lookup(summary or self._summary_loader())
        merged_results = merge_ranked_results(keyword_matches, vector_result.get("results", []), limit=limit)
        return {
            **vector_result,
            "results": [enrich_with_session_time(item, session_lookup) for item in merged_results],
            "meta": {
                **vector_result.get("meta", {}),
                "retrieval_mode": "hybrid_vector_keyword",
                "keyword_match_count": len(keyword_matches),
                "query_terms": extract_query_terms(query),
            },
        }
