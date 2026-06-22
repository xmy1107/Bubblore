from __future__ import annotations

from wechat_relationship_ai.rag.search_index import build_index
from wechat_relationship_ai.services.rag_search_service import RagSearchService, extract_query_terms
from wechat_relationship_ai.rag.vector_rag import hashing_embedding


def search_summary_fixture() -> dict:
    return {
        "sessions": [
            {
                "session_id": 1,
                "start_time": "2025-01-01T10:00:00",
                "end_time": "2025-01-01T11:00:00",
                "message_count": 3,
                "vibe": "冷淡之后重新沟通",
                "flags": ["cold", "repair"],
            }
        ],
        "lowfreq_findings": [
            {
                "session_id": 1,
                "finding_type": "repair",
                "title": "冷淡后的修复",
                "summary": "双方解释误会并完成修复。",
                "resolution_state": "resolved",
                "severity": 60,
            }
        ],
    }


def session_loader_fixture() -> dict[int, dict]:
    return {
        1: {
            "session_id": 1,
            "start_time": "2025-01-01T10:00:00",
            "end_time": "2025-01-01T11:00:00",
            "message_count": 2,
            "messages": [
                {
                    "message_id": "m1",
                    "time": "2025-01-01T10:10:00",
                    "sender": "USER_A",
                    "text": "我给你转账了，也发了红包。",
                },
                {
                    "message_id": "m2",
                    "time": "2025-01-01T10:20:00",
                    "sender": "USER_B",
                    "text": "谢谢你帮忙代付。",
                },
            ],
        }
    }


def test_extract_query_terms_expands_money_and_support_terms() -> None:
    terms = extract_query_terms("钱和付出")

    assert "钱" in terms
    assert "转账" in terms
    assert "红包" in terms
    assert "支持" in terms
    assert "帮助" in terms


def test_search_and_rag_query_keep_display_query() -> None:
    service = RagSearchService()
    index = build_index(search_summary_fixture())

    search_result = service.search(index, "冷淡", display_query="冷淡", limit=5)
    rag_result = service.rag_query(index, "冷淡", display_query="冷淡", limit=5)

    assert search_result["query"] == "冷淡"
    assert search_result["results"][0]["session_id"] == 1
    assert rag_result["query"] == "冷淡"
    assert rag_result["summary"]["matched_documents"] >= 1
    assert 1 in rag_result["summary"]["session_ids"]


def test_keyword_message_matches_score_money_topic() -> None:
    service = RagSearchService(session_loader=session_loader_fixture)

    matches = service.build_keyword_message_matches("钱", chunk_type=None, session_id_upper_bound=None)

    assert len(matches) == 1
    assert matches[0]["chunk_id"] == "keyword_message:1"
    assert matches[0]["metadata"]["matched_topics"] == ["money"]
    assert matches[0]["metadata"]["hit_count"] == 2
    assert matches[0]["message_ids"] == ["m1", "m2"]


def test_hybrid_vector_query_prefers_keyword_matches_and_enriches_vector_results() -> None:
    summary = {
        "sessions": [
            {
                "session_id": 1,
                "start_time": "2025-01-01T10:00:00",
                "end_time": "2025-01-01T11:00:00",
                "message_count": 2,
            },
            {
                "session_id": 2,
                "start_time": "2025-01-02T10:00:00",
                "end_time": "2025-01-02T11:00:00",
                "message_count": 5,
            },
        ]
    }
    service = RagSearchService(session_loader=session_loader_fixture)
    chunks = [
        {
            "chunk_id": "vector:2",
            "chunk_type": "session_analysis",
            "session_id": 2,
            "text": "一次关于冷淡和修复的分析",
            "metadata": {},
            "embedding": hashing_embedding("一次关于冷淡和修复的分析"),
        }
    ]

    result = service.query_hybrid_vector_index(
        {"embedding_model": "hashing"},
        chunks,
        "钱",
        model_name="hashing",
        model=None,
        limit=2,
        summary=summary,
    )

    assert [item["chunk_id"] for item in result["results"]] == ["keyword_message:1", "vector:2"]
    assert result["results"][1]["start_time"] == "2025-01-02T10:00:00"
    assert result["results"][1]["metadata"]["message_count"] == 5
    assert result["meta"]["retrieval_mode"] == "hybrid_vector_keyword"
    assert result["meta"]["keyword_match_count"] == 1
    assert "转账" in result["meta"]["query_terms"]


def test_hybrid_vector_query_maps_archive_session_id_to_summary_time() -> None:
    summary = {
        "sessions": [
            {
                "session_id": 2,
                "start_time": "2025-01-01T10:00:00",
                "end_time": "2025-01-01T11:00:00",
                "message_count": 2,
            }
        ]
    }

    def shifted_session_loader() -> dict[int, dict]:
        return {
            20: {
                "session_id": 20,
                "start_time": "2025-01-01T10:00:00",
                "end_time": "2025-01-01T11:00:00",
                "message_count": 2,
                "messages": [
                    {
                        "message_id": "m1",
                        "time": "2025-01-01T10:10:00",
                        "sender": "USER_A",
                        "text": "我给你转账了，也发了红包。",
                    }
                ],
            }
        }

    service = RagSearchService(session_loader=shifted_session_loader)
    result = service.query_hybrid_vector_index(
        {"embedding_model": "hashing"},
        [],
        "钱",
        model_name="hashing",
        model=None,
        limit=1,
        summary=summary,
    )

    assert result["results"][0]["session_id"] == 2
    assert result["results"][0]["metadata"]["original_session_id"] == 20
    assert result["results"][0]["metadata"]["session_id_match_strategy"] == "time_match"
