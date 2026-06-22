from __future__ import annotations

from wechat_relationship_ai.domain.relationship_profile import profile_for_type
from wechat_relationship_ai.services.trait_event_graph_service import (
    ROMANTIC_ONLY_TRAITS,
    TraitEventGraphService,
    trait_lexicon_for_profile,
)


def summary_fixture(relationship_type: str = "romantic") -> dict:
    return {
        "relationship_profile": profile_for_type(relationship_type).model_dump(),
        "sessions": [
            {
                "session_id": 1,
                "start_time": "2025-01-01T10:00:00",
                "end_time": "2025-01-01T11:00:00",
                "message_count": 4,
            },
            {
                "session_id": 2,
                "start_time": "2025-01-02T10:00:00",
                "end_time": "2025-01-02T12:00:00",
                "message_count": 6,
            },
        ],
        "merged_lowfreq_events": [
            {
                "event_id": "e_repair",
                "session_ids": [2],
                "source_finding_ids": ["f2", "f3"],
                "finding_type": "repair",
                "title": "冷淡后的主动修复",
                "summary": "冷淡和不回应之后出现道歉、解释、沟通和修复。",
                "resolution_state": "resolved",
                "severity": 82,
                "user_a_need": "安全感、确认和被重视",
                "user_b_need": "空间、冷静和边界",
                "evidence_message_ids": ["m2"],
            },
            {
                "event_id": "e_share",
                "session_ids": [1],
                "source_finding_ids": ["f1"],
                "finding_type": "support",
                "title": "一次分享和支持",
                "summary": "双方一起分享日常，也提供支持和帮忙。",
                "resolution_state": "resolved",
                "severity": 35,
                "user_a_need": "分享欲和默契",
                "user_b_need": "支持、靠谱和照顾",
                "evidence_message_ids": ["m1"],
            },
        ],
    }


def test_build_graph_enriches_events_and_links_traits() -> None:
    result = TraitEventGraphService().build_graph(summary_fixture())

    assert result["relationship_profile"]["relationship_type"] == "romantic"
    assert [event["event_id"] for event in result["events"]] == ["e_share", "e_repair"]
    assert result["events"][0]["start_time"] == "2025-01-01T10:00:00"
    assert result["events"][1]["start_session_id"] == 2
    assert result["participant_a_traits"]
    assert result["participant_b_traits"]
    assert result["male_traits"] == result["participant_a_traits"]
    assert result["female_traits"] == result["participant_b_traits"]
    assert result["links"]
    assert {link["event_id"] for link in result["links"]} <= {"e_share", "e_repair"}
    assert {link["side"] for link in result["links"]} <= {"participant_a", "participant_b"}
    assert result["meta"]["participant_a_label"] == "自己"
    assert result["meta"]["max_traits_per_event_side"] == 12


def test_build_graph_filters_events_by_min_severity() -> None:
    result = TraitEventGraphService().build_graph(summary_fixture(), min_severity=60)

    assert [event["event_id"] for event in result["events"]] == ["e_repair"]
    assert {link["event_id"] for link in result["links"]} == {"e_repair"}
    assert result["meta"]["min_event_severity"] == 60


def test_friends_profile_uses_friend_traits_and_removes_romantic_only_traits() -> None:
    profile = profile_for_type("friends")
    trait_labels = {label for label, _keywords in trait_lexicon_for_profile(profile)}

    assert {"友情边界", "分享默契", "互相支持", "社交距离", "共同兴趣"} <= trait_labels
    assert not ROMANTIC_ONLY_TRAITS & trait_labels

    result = TraitEventGraphService().build_graph(summary_fixture("friends"))

    assert result["relationship_profile"]["relationship_type"] == "friends"
    assert result["meta"]["participant_a_label"] == "朋友A"
    assert result["meta"]["participant_b_label"] == "朋友B"
