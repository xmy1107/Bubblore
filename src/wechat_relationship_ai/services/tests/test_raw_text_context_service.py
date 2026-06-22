from __future__ import annotations

import json
from pathlib import Path

from wechat_relationship_ai.services.raw_text_context_service import RawTextContextService


def test_raw_text_context_enriches_results_from_matching_message_ids(tmp_path: Path) -> None:
    sessions_path = tmp_path / "sessions.json"
    sessions_path.write_text(
        json.dumps(
            [
                {
                    "session_id": 7,
                    "messages": [
                        {
                            "message_id": "m1",
                            "time": "2026-01-01T10:00:00",
                            "sender": "USER_A",
                            "text": "第一条合成原文",
                        },
                        {
                            "message_id": "m2",
                            "time": "2026-01-01T10:01:00",
                            "sender": "USER_B",
                            "text": "第二条合成原文",
                        },
                    ],
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    service = RawTextContextService(sessions_path=sessions_path)

    results, meta = service.enrich_results(
        [
            {
                "session_id": 7,
                "message_ids": ["m2"],
                "text": "[USER_B]: redacted",
                "metadata": {"source": "fixture"},
            }
        ]
    )

    assert meta["raw_text_context_authorized"] is True
    assert meta["raw_text_context_count"] == 1
    assert results[0]["raw_text_context"] == "[2026-01-01T10:01:00] USER_B: 第二条合成原文"
    assert results[0]["metadata"]["raw_text_context"] is True
    assert results[0]["text"] == "[USER_B]: redacted"


def test_raw_text_context_falls_back_to_time_range(tmp_path: Path) -> None:
    sessions_path = tmp_path / "sessions.json"
    sessions_path.write_text(
        json.dumps(
            {
                "sessions": [
                    {
                        "session_id": "s1",
                        "messages": [
                            {"message_id": "a", "time": "2026-01-01 09:59:00", "sender": "A", "text": "范围外"},
                            {"message_id": "b", "time": "2026-01-01 10:00:00", "sender": "B", "text": "范围内一"},
                            {"message_id": "c", "time": "2026-01-01 10:02:00", "sender": "A", "text": "范围内二"},
                        ],
                    }
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    service = RawTextContextService(sessions_path=sessions_path)

    results, meta = service.enrich_results(
        [
            {
                "session_id": "s1",
                "start_time": "2026-01-01 10:00:00",
                "end_time": "2026-01-01 10:02:00",
            }
        ]
    )

    assert meta["raw_text_context_count"] == 1
    assert "范围内一" in results[0]["raw_text_context"]
    assert "范围内二" in results[0]["raw_text_context"]
    assert "范围外" not in results[0]["raw_text_context"]


def test_raw_text_context_uses_original_session_id_when_rag_remaps_session(tmp_path: Path) -> None:
    sessions_path = tmp_path / "sessions.json"
    sessions_path.write_text(
        json.dumps(
            [
                {
                    "session_id": 230,
                    "messages": [
                        {"message_id": "23439", "time": "2026-01-01T10:00:00", "sender": "A", "text": "原始会话文本"},
                    ],
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    service = RawTextContextService(sessions_path=sessions_path)

    results, meta = service.enrich_results(
        [
            {
                "session_id": 999,
                "message_ids": ["23439"],
                "metadata": {"original_session_id": 230, "session_id_match_strategy": "time_match"},
            }
        ]
    )

    assert meta["raw_text_context_count"] == 1
    assert "原始会话文本" in results[0]["raw_text_context"]


def test_raw_text_context_missing_file_returns_boundary_meta(tmp_path: Path) -> None:
    service = RawTextContextService(sessions_path=tmp_path / "missing.json")

    results, meta = service.enrich_results([{"session_id": 1, "text": "redacted"}])

    assert results == [{"session_id": 1, "text": "redacted"}]
    assert meta["raw_text_context_authorized"] is True
    assert meta["raw_text_context_count"] == 0
    assert meta["raw_text_context_source"] == "missing_derived_sessions"
