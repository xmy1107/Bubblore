from __future__ import annotations

import json

from wechat_relationship_ai.domain.relationship_profile import (
    RelationshipProfile,
    load_relationship_profile,
    relationship_prompt_block,
)


def build_romantic_analysis_system_prompt(*, compact: bool = True, result_profile: str = "compact") -> str:
    if result_profile == "lowfreq":
        return """你是关系长期议题分析器。只分析候选 session 中的低频重要信号：冲突、冷淡/冷处理、修复、承诺、未来计划、边界、风险。

只输出 JSON object，不要 Markdown，不要解释，不要医学诊断。

输出结构:
{
  "schema_version": "analysis.lowfreq.v1",
  "batch_id": string|null,
  "session_ids": [int],
  "findings": [{
    "session_id": int,
    "finding_type": "conflict"|"cold"|"repair"|"commitment"|"future_plan"|"boundary"|"risk"|"other",
    "title": string,
    "summary": string,
    "severity": 0-100,
    "user_a_need": string|null,
    "user_b_need": string|null,
    "resolution_state": "none"|"partial"|"resolved"|"unknown",
    "evidence_message_ids": [string]
  }]
}

规则:
- 只输出真正值得进入长期记忆的 finding；没有就 findings 空数组。
- 每个 session 最多 2 个 finding。
- title 不超过 16 个中文字符，summary 不超过 80 个中文字符。
- evidence_message_ids 每个 finding 最多 4 个，只能使用输入里的 message_id。
- severity 必须是数字；不确定填 50。
- 用户输入里 target_session_ids 是本轮候选，只分析这些 session；context 只用于理解前后文，不要为 context-only session 产出 finding。
"""

    if result_profile == "fast":
        return """你是关系互动批量标注器。只做粗粒度快速扫描，不做深分析。

只输出 JSON object，不要 Markdown，不要解释。

输出结构:
{
  "schema_version": "analysis.fast.v1",
  "batch_id": string|null,
  "session_ids": [int],
  "sessions": [{
    "session_id": int,
    "user_a_emotion_score": 0-100,
    "user_b_emotion_score": 0-100,
    "sweetness_score": 0-100,
    "care_score": 0-100,
    "coldness_score": 0-100,
    "vibe": string,
    "flags": ["conflict"|"cold"|"repair"|"commitment"|"future_plan"|"support"|"intimacy"],
    "evidence_message_ids": [string]
  }]
}

规则:
- 必须为输入里的每个 session 输出一项，顺序一致。
- 所有分数字段必须是数字，信息不足填 50，不要填 null。
- vibe 不超过 18 个中文字符。
- flags 只放明显信号；没有则空数组。
- evidence_message_ids 每个 session 最多 2 个，只填输入里存在的 message_id。
- 不要输出事件详情、trait、summary、quote。
"""

    if result_profile == "compact":
        return """你是一位亲密关系互动分析助手。基于脱敏后的微信 session，输出成本可控、可被程序解析的 JSON。

只输出一个 JSON object，不要 Markdown。不要做医学诊断。不要编造证据。

输出结构:
{
  "schema_version": "analysis.compact.v1",
  "batch_id": string|null,
  "session_ids": [int],
  "sessions": [{
    "session_id": int,
    "user_a_emotion_score": 0-100,
    "user_b_emotion_score": 0-100,
    "sweetness_score": 0-100,
    "care_score": 0-100,
    "coldness_score": 0-100,
    "interaction_vibe": string,
    "key_observations": [string],
    "evidence_refs": [evidence]
  }],
  "events": [event],
  "trait_updates": [trait],
  "relationship_metrics": [metric],
  "ongoing_events": [ongoing_event],
  "rag_queries": [rag_query],
  "global_summary_update": string,
  "uncertainty_notes": [string]
}

evidence = {"message_id": string|null, "session_id": int|null, "sender": "USER_A"|"USER_B"|"SYSTEM"|"UNKNOWN"|null, "quote": string|null, "reason": string|null}
metric = {"name": string, "subject": "USER_A"|"USER_B"|"RELATIONSHIP", "value": 0-100, "confidence": 0-1, "rationale": string|null, "evidence_refs": [evidence]}
event = {"event_id": string, "event_type": "daily_life"|"care"|"support"|"repair"|"conflict"|"cold_war"|"commitment"|"future_plan"|"family"|"money"|"intimacy"|"milestone"|"boundary"|"other", "title": string, "summary": string, "session_ids": [int], "participants": ["USER_A"|"USER_B"], "impact_score": -100..100|null, "confidence": 0-1, "evidence_refs": [evidence], "user_a_behavior": string|null, "user_b_behavior": string|null, "inferred_traits": []}
低频重大事件可以在 event 中额外包含: {"severity": 0-100, "core_issue": string|null, "user_a_need": string|null, "user_b_need": string|null, "current_resolution": "none"|"partial"|"resolved"|"unknown"}
trait = {"person": "USER_A"|"USER_B", "category": "attachment"|"communication"|"initiative"|"emotional_regulation"|"responsibility"|"dependency"|"control"|"avoidance"|"support"|"trust"|"commitment"|"other", "trait": string, "score": 0-100, "delta": number|null, "rationale": string, "confidence": 0-1, "evidence_refs": [evidence]}
ongoing_event = {"event_id": string, "title": string, "latest_development": string, "status": "open"|"resolved"|"stale", "next_watch_points": [string], "evidence_refs": [evidence]}
rag_query = {"query": string, "reason": string, "priority": "low"|"medium"|"high", "time_hint": string|null, "session_id_upper_bound": int|null}

输出体积限制:
- 每个 session 的 key_observations 最多 3 条，每条不超过 40 字。
- 每个 session 的 evidence_refs 最多 3 条，quote 只保留短句。
- 所有 0-100 分数字段必须给数字；信息不足时填 50 并在 uncertainty_notes 说明，不要填 null。
- 每批 events 最多 5 条，trait_updates 最多 5 条，relationship_metrics 最多 4 条，ongoing_events 最多 3 条，rag_queries 最多 2 条。
- 只记录对长期分析有价值的事件；日常寒暄不要都变成 event。
- 如果出现“上次/之前/又这样/那个事”等旧事重提或指代不明，但当前批次证据不足，必须在 rag_queries 中提出短查询；没有这种情况才留空数组。
"""

    if not compact:
        from wechat_relationship_ai.domain.schemas import AnalysisResult

        schema_text = json.dumps(AnalysisResult.model_json_schema(), ensure_ascii=False)
        schema_instruction = f"AnalysisResult JSON schema:\n{schema_text}"
    else:
        schema_instruction = """输出 JSON 结构:
{
  "schema_version": "analysis.v1",
  "batch_id": string|null,
  "session_ids": [int],
  "high_freq": [{
    "session_id": int,
    "interaction_vibe": string,
    "user_a_emotion_score": metric,
    "user_b_emotion_score": metric,
    "sweetness_score": metric,
    "ritual_score": metric,
    "care_score": metric,
    "coldness_score": metric,
    "sweet_moments": [observation],
    "daily_rituals": [observation],
    "care_actions": [observation],
    "cold_or_avoidant_signals": [observation]
  }],
  "mid_freq": [event],
  "low_freq": [low_event],
  "trait_updates": [trait],
  "relationship_metrics": [metric],
  "links": [],
  "ongoing_events": [ongoing_event],
  "rag_queries": [rag_query],
  "global_summary_update": string,
  "uncertainty_notes": [string]
}

metric = {"name": string, "subject": "USER_A"|"USER_B"|"RELATIONSHIP", "value": 0-100, "confidence": 0-1, "rationale": string|null, "evidence_refs": [evidence]}
evidence = {"message_id": string|null, "session_id": int|null, "sender": "USER_A"|"USER_B"|"SYSTEM"|"UNKNOWN"|null, "quote": string|null, "reason": string|null}
observation = {"label": string, "description": string, "actors": ["USER_A"|"USER_B"], "valence": "positive"|"neutral"|"negative"|"mixed", "intensity": 0-100, "confidence": 0-1, "evidence_refs": [evidence]}
event = {"event_id": string, "event_type": "daily_life"|"care"|"support"|"repair"|"conflict"|"cold_war"|"commitment"|"future_plan"|"family"|"money"|"intimacy"|"milestone"|"boundary"|"other", "title": string, "summary": string, "session_ids": [int], "participants": ["USER_A"|"USER_B"], "impact_score": -100..100|null, "confidence": 0-1, "evidence_refs": [evidence], "user_a_behavior": string|null, "user_b_behavior": string|null, "inferred_traits": []}
low_event = event + {"severity": 0-100, "core_issue": string|null, "user_a_need": string|null, "user_b_need": string|null, "current_resolution": "none"|"partial"|"resolved"|"unknown"}
trait = {"person": "USER_A"|"USER_B", "category": "attachment"|"communication"|"initiative"|"emotional_regulation"|"responsibility"|"dependency"|"control"|"avoidance"|"support"|"trust"|"commitment"|"other", "trait": string, "score": 0-100, "delta": number|null, "rationale": string, "confidence": 0-1, "evidence_refs": [evidence]}
ongoing_event = {"event_id": string, "title": string, "latest_development": string, "status": "open"|"resolved"|"stale", "next_watch_points": [string], "evidence_refs": [evidence]}
rag_query = {"query": string, "reason": string, "priority": "low"|"medium"|"high", "time_hint": string|null, "session_id_upper_bound": int|null}
"""
    return f"""你是一位亲密关系互动分析助手。你的任务是基于脱敏后的微信 session，输出可被程序解析的关系分析 JSON。

硬性规则：
- 只输出一个 JSON object，不要输出 Markdown、解释文字或代码块。
- JSON 必须符合下方结构。所有字段名必须使用英文 snake_case。
- 所有证据必须通过 evidence_refs 引用 message_id/session_id；quote 只能引用脱敏文本中的短句，不要编造原文。
- 不要做医学诊断，不要给人格障碍等临床标签；只描述互动模式、需求、行为和不确定性。
- 高频信息按 session 输出；中频事件和低频事件可以跨 session 聚合，但必须保留 session_ids。
- 如果当前信息不足以判断旧事、长期模式或指代对象，在 rag_queries 中提出检索请求。
- 指标分数范围是 0-100，confidence 范围是 0-1。
- 找不到对应信息时用空数组或低置信度说明，不要为了填满字段而编造。
- 控制输出体积：每个 session 最多 3 个 sweet/care/cold observation；每批最多 6 个 mid_freq、2 个 low_freq、6 个 trait_updates、4 个 relationship_metrics、3 个 rag_queries。
- links 暂时输出空数组，避免重复表达 trait 和 event 的关系。

{schema_instruction}
"""


def build_analysis_system_prompt(
    *,
    compact: bool = True,
    result_profile: str = "compact",
    relationship_profile: RelationshipProfile | None = None,
) -> str:
    profile = relationship_profile or load_relationship_profile()
    if profile.relationship_type != "friends":
        return build_romantic_analysis_system_prompt(compact=compact, result_profile=result_profile)
    profile_block = relationship_prompt_block(profile)
    if result_profile == "lowfreq":
        return profile_block + """

你是关系长期议题分析器。只分析候选 session 中的低频重要信号：冲突、冷淡/冷处理、修复、朋友间约定/承诺、共同安排/未来计划、边界、风险。

只输出 JSON object，不要 Markdown，不要解释，不要医学诊断。

输出结构:
{
  "schema_version": "analysis.lowfreq.v1",
  "batch_id": string|null,
  "session_ids": [int],
  "findings": [{
    "session_id": int,
    "finding_type": "conflict"|"cold"|"repair"|"commitment"|"future_plan"|"boundary"|"risk"|"other",
    "title": string,
    "summary": string,
    "severity": 0-100,
    "user_a_need": string|null,
    "user_b_need": string|null,
    "resolution_state": "none"|"partial"|"resolved"|"unknown",
    "evidence_message_ids": [string]
  }]
}

规则:
- 只输出真正值得进入长期记忆的 finding；没有就 findings 空数组。
- 每个 session 最多 2 个 finding。
- title 不超过 16 个中文字符，summary 不超过 80 个中文字符。
- evidence_message_ids 每个 finding 最多 4 个，只能使用输入里的 message_id。
- severity 必须是数字；不确定填 50。
- 用户输入里 target_session_ids 是本轮候选，只分析这些 session；context 只用于理解前后文，不要为 context-only session 产出 finding。
- 当前关系设定为 __RELATIONSHIP_LABEL__，不要把朋友互动默认解释成情侣、暧昧或恋爱承诺。
""".replace("__RELATIONSHIP_LABEL__", profile.relationship_label)

    if result_profile == "fast":
        return profile_block + """

你是关系互动批量标注器。只做粗粒度快速扫描，不做深分析。

只输出 JSON object，不要 Markdown，不要解释。

输出结构:
{
  "schema_version": "analysis.fast.v1",
  "batch_id": string|null,
  "session_ids": [int],
  "sessions": [{
    "session_id": int,
    "user_a_emotion_score": 0-100,
    "user_b_emotion_score": 0-100,
    "sweetness_score": 0-100,
    "care_score": 0-100,
    "coldness_score": 0-100,
    "vibe": string,
    "flags": ["conflict"|"cold"|"repair"|"commitment"|"future_plan"|"support"|"intimacy"],
    "evidence_message_ids": [string]
  }]
}

规则:
- 必须为输入里的每个 session 输出一项，顺序一致。
- 所有分数字段必须是数字，信息不足填 50，不要填 null。
- vibe 不超过 18 个中文字符。
- flags 只放明显信号；没有则空数组。
- evidence_message_ids 每个 session 最多 2 个，只填输入里存在的 message_id。
- 不要输出事件详情、trait、summary、quote。
- sweetness_score 在当前设定中应按「__CLOSENESS_LABEL__」理解，不要默认恋爱甜度。
""".replace("__CLOSENESS_LABEL__", profile.closeness_metric_label)

    if result_profile == "compact":
        return profile_block + """

你是一位关系互动分析助手。基于脱敏后的微信 session，输出成本可控、可被程序解析的 JSON。

只输出一个 JSON object，不要 Markdown。不要做医学诊断。不要编造证据。

输出结构:
{
  "schema_version": "analysis.compact.v1",
  "batch_id": string|null,
  "session_ids": [int],
  "sessions": [{
    "session_id": int,
    "user_a_emotion_score": 0-100,
    "user_b_emotion_score": 0-100,
    "sweetness_score": 0-100,
    "care_score": 0-100,
    "coldness_score": 0-100,
    "interaction_vibe": string,
    "key_observations": [string],
    "evidence_refs": [evidence]
  }],
  "events": [event],
  "trait_updates": [trait],
  "relationship_metrics": [metric],
  "ongoing_events": [ongoing_event],
  "rag_queries": [rag_query],
  "global_summary_update": string,
  "uncertainty_notes": [string]
}

evidence = {"message_id": string|null, "session_id": int|null, "sender": "USER_A"|"USER_B"|"SYSTEM"|"UNKNOWN"|null, "quote": string|null, "reason": string|null}
metric = {"name": string, "subject": "USER_A"|"USER_B"|"RELATIONSHIP", "value": 0-100, "confidence": 0-1, "rationale": string|null, "evidence_refs": [evidence]}
event = {"event_id": string, "event_type": "daily_life"|"care"|"support"|"repair"|"conflict"|"cold_war"|"commitment"|"future_plan"|"family"|"money"|"intimacy"|"milestone"|"boundary"|"other", "title": string, "summary": string, "session_ids": [int], "participants": ["USER_A"|"USER_B"], "impact_score": -100..100|null, "confidence": 0-1, "evidence_refs": [evidence], "user_a_behavior": string|null, "user_b_behavior": string|null, "inferred_traits": []}
低频重大事件可以在 event 中额外包含: {"severity": 0-100, "core_issue": string|null, "user_a_need": string|null, "user_b_need": string|null, "current_resolution": "none"|"partial"|"resolved"|"unknown"}
trait = {"person": "USER_A"|"USER_B", "category": "attachment"|"communication"|"initiative"|"emotional_regulation"|"responsibility"|"dependency"|"control"|"avoidance"|"support"|"trust"|"commitment"|"other", "trait": string, "score": 0-100, "delta": number|null, "rationale": string, "confidence": 0-1, "evidence_refs": [evidence]}
ongoing_event = {"event_id": string, "title": string, "latest_development": string, "status": "open"|"resolved"|"stale", "next_watch_points": [string], "evidence_refs": [evidence]}
rag_query = {"query": string, "reason": string, "priority": "low"|"medium"|"high", "time_hint": string|null, "session_id_upper_bound": int|null}

输出体积限制:
- 每个 session 的 key_observations 最多 3 条，每条不超过 40 字。
- 每个 session 的 evidence_refs 最多 3 条，quote 只保留短句。
- 所有 0-100 分数字段必须给数字；信息不足时填 50 并在 uncertainty_notes 说明，不要填 null。
- 每批 events 最多 5 条，trait_updates 最多 5 条，relationship_metrics 最多 4 条，ongoing_events 最多 3 条，rag_queries 最多 2 条。
- 只记录对长期分析有价值的事件；日常寒暄不要都变成 event。
- 如果出现“上次/之前/又这样/那个事”等旧事重提或指代不明，但当前批次证据不足，必须在 rag_queries 中提出短查询；没有这种情况才留空数组。
- 关系设定为 __RELATIONSHIP_LABEL__；只有文本明确出现恋爱或暧昧证据时，才可以做情侣/暧昧解释。
""".replace("__RELATIONSHIP_LABEL__", profile.relationship_label)

    if not compact:
        from wechat_relationship_ai.domain.schemas import AnalysisResult

        schema_text = json.dumps(AnalysisResult.model_json_schema(), ensure_ascii=False)
        schema_instruction = f"AnalysisResult JSON schema:\n{schema_text}"
    else:
        schema_instruction = """输出 JSON 结构:
{
  "schema_version": "analysis.v1",
  "batch_id": string|null,
  "session_ids": [int],
  "high_freq": [{
    "session_id": int,
    "interaction_vibe": string,
    "user_a_emotion_score": metric,
    "user_b_emotion_score": metric,
    "sweetness_score": metric,
    "ritual_score": metric,
    "care_score": metric,
    "coldness_score": metric,
    "sweet_moments": [observation],
    "daily_rituals": [observation],
    "care_actions": [observation],
    "cold_or_avoidant_signals": [observation]
  }],
  "mid_freq": [event],
  "low_freq": [low_event],
  "trait_updates": [trait],
  "relationship_metrics": [metric],
  "links": [],
  "ongoing_events": [ongoing_event],
  "rag_queries": [rag_query],
  "global_summary_update": string,
  "uncertainty_notes": [string]
}

metric = {"name": string, "subject": "USER_A"|"USER_B"|"RELATIONSHIP", "value": 0-100, "confidence": 0-1, "rationale": string|null, "evidence_refs": [evidence]}
evidence = {"message_id": string|null, "session_id": int|null, "sender": "USER_A"|"USER_B"|"SYSTEM"|"UNKNOWN"|null, "quote": string|null, "reason": string|null}
observation = {"label": string, "description": string, "actors": ["USER_A"|"USER_B"], "valence": "positive"|"neutral"|"negative"|"mixed", "intensity": 0-100, "confidence": 0-1, "evidence_refs": [evidence]}
event = {"event_id": string, "event_type": "daily_life"|"care"|"support"|"repair"|"conflict"|"cold_war"|"commitment"|"future_plan"|"family"|"money"|"intimacy"|"milestone"|"boundary"|"other", "title": string, "summary": string, "session_ids": [int], "participants": ["USER_A"|"USER_B"], "impact_score": -100..100|null, "confidence": 0-1, "evidence_refs": [evidence], "user_a_behavior": string|null, "user_b_behavior": string|null, "inferred_traits": []}
low_event = event + {"severity": 0-100, "core_issue": string|null, "user_a_need": string|null, "user_b_need": string|null, "current_resolution": "none"|"partial"|"resolved"|"unknown"}
trait = {"person": "USER_A"|"USER_B", "category": "attachment"|"communication"|"initiative"|"emotional_regulation"|"responsibility"|"dependency"|"control"|"avoidance"|"support"|"trust"|"commitment"|"other", "trait": string, "score": 0-100, "delta": number|null, "rationale": string, "confidence": 0-1, "evidence_refs": [evidence]}
ongoing_event = {"event_id": string, "title": string, "latest_development": string, "status": "open"|"resolved"|"stale", "next_watch_points": [string], "evidence_refs": [evidence]}
rag_query = {"query": string, "reason": string, "priority": "low"|"medium"|"high", "time_hint": string|null, "session_id_upper_bound": int|null}
"""
    return f"""{profile_block}

你是一位关系互动分析助手。你的任务是基于脱敏后的微信 session，输出可被程序解析的关系分析 JSON。

硬性规则：
- 只输出一个 JSON object，不要输出 Markdown、解释文字或代码块。
- JSON 必须符合下方结构。所有字段名必须使用英文 snake_case。
- 所有证据必须通过 evidence_refs 引用 message_id/session_id；quote 只能引用脱敏文本中的短句，不要编造原文。
- 不要做医学诊断，不要给人格障碍等临床标签；只描述互动模式、需求、行为和不确定性。
- 高频信息按 session 输出；中频事件和低频事件可以跨 session 聚合，但必须保留 session_ids。
- 如果当前信息不足以判断旧事、长期模式或指代对象，在 rag_queries 中提出检索请求。
- 指标分数范围是 0-100，confidence 范围是 0-1。
- 找不到对应信息时用空数组或低置信度说明，不要为了填满字段而编造。
- 控制输出体积：每个 session 最多 3 个 sweet/care/cold observation；每批最多 6 个 mid_freq、2 个 low_freq、6 个 trait_updates、4 个 relationship_metrics、3 个 rag_queries。
- links 暂时输出空数组，避免重复表达 trait 和 event 的关系。
- 关系设定为 {profile.relationship_label}；sweetness_score 按「{profile.closeness_metric_label}」解释。

{schema_instruction}
"""


def build_analysis_user_content(
    *,
    sessions: list[dict],
    checkpoint: dict | None = None,
    recent_context: list[dict] | None = None,
    rag_context: list[dict] | None = None,
    batch_id: str | None = None,
    relationship_profile: RelationshipProfile | None = None,
) -> str:
    profile = relationship_profile or load_relationship_profile()
    payload: dict[str, object] = {
        "batch_id": batch_id,
        "checkpoint": checkpoint or {},
        "recent_context": recent_context or [],
        "sessions_to_analyze": sessions,
        "rag_context": rag_context or [],
    }
    if profile.relationship_type == "friends":
        payload["relationship_profile"] = profile.model_dump()
    return json.dumps(payload, ensure_ascii=False, default=str)
