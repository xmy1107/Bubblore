from __future__ import annotations

from collections import Counter
from typing import Any

from wechat_relationship_ai.domain.relationship_profile import RelationshipProfile, profile_from_payload

RISK_BY_FINDING_TYPE = {
    "conflict": "容易触发旧冲突记忆，建议先承认情绪再讨论事实。",
    "cold": "容易被感受到冷淡或回避，建议明确表达在乎和回应时间。",
    "repair": "历史上修复有效，建议复用道歉、解释、具体行动承诺的组合。",
    "commitment": "涉及承诺和长期确定性，建议避免临时起意式表达。",
    "future_plan": "涉及未来计划，建议给出清晰选项和可执行时间。",
    "boundary": "可能碰到边界感，建议先确认对方是否愿意继续聊。",
    "risk": "存在关系风险信号，建议降低强度并保留退路。",
}


def summarize_evidence(evidence: list[dict[str, Any]]) -> dict[str, Any]:
    finding_counts = Counter()
    chunk_counts = Counter()
    severity_values: list[float] = []
    session_ids: set[int] = set()
    for item in evidence:
        chunk_counts.update([str(item.get("chunk_type", "unknown"))])
        session_id = item.get("session_id")
        if session_id is not None:
            session_ids.add(int(session_id))
        finding_type = item.get("metadata", {}).get("finding_type")
        if finding_type:
            finding_counts.update([str(finding_type)])
        severity = item.get("metadata", {}).get("severity")
        if severity is not None:
            severity_values.append(float(severity))

    average_severity = round(sum(severity_values) / len(severity_values), 1) if severity_values else None
    return {
        "matched_sessions": len(session_ids),
        "session_ids": sorted(session_ids),
        "chunk_counts": dict(chunk_counts),
        "finding_counts": dict(finding_counts),
        "average_severity": average_severity,
    }


def infer_primary_risks(
    evidence_summary: dict[str, Any],
    average_scores: dict[str, Any],
    profile: RelationshipProfile,
) -> list[str]:
    risks: list[str] = []
    for finding_type, _count in sorted(
        evidence_summary.get("finding_counts", {}).items(),
        key=lambda item: item[1],
        reverse=True,
    ):
        risk = RISK_BY_FINDING_TYPE.get(finding_type)
        if risk and risk not in risks:
            risks.append(risk)

    coldness = average_scores.get("coldness_score")
    sweetness = average_scores.get("sweetness_score")
    care = average_scores.get("care_score")
    if coldness is not None and float(coldness) >= 35:
        risks.append("整体冷淡分不低，表达时不要只讲逻辑，需要补足情绪确认。")
    if sweetness is not None and float(sweetness) < 55:
        risks.append(f"{profile.closeness_metric_label}均值一般，过度玩笑或试探可能不如直接表达稳定。")
    if care is not None and float(care) < 55:
        risks.append("关心分不算高，建议把具体行动说清楚，而不是只说态度。")
    return risks[:6]


def infer_reactions(event: str, evidence_summary: dict[str, Any], profile: RelationshipProfile) -> dict[str, list[str]]:
    lowered = event.lower()
    finding_counts = evidence_summary.get("finding_counts", {})
    if profile.relationship_type != "friends":
        user_a: list[str] = []
        user_b: list[str] = []
        label_a = profile.participant_a_label
        label_b = profile.participant_b_label

        if "道歉" in event or "错" in event or "sorry" in lowered:
            user_a.append(f"{label_a}可能更倾向于快速解释、补偿和推进修复。")
            user_b.append(f"{label_b}可能会先观察诚意是否具体，短期回应未必立刻变热。")
        if "未来" in event or "计划" in event or "见面" in event or "旅行" in event:
            user_a.append(f"{label_a}可能希望通过计划感获得确定性。")
            user_b.append(f"{label_b}可能更关注计划是否尊重她当下状态和选择空间。")
        if "冷淡" in event or "不回" in event or "消息" in event:
            user_a.append(f"{label_a}可能对回应速度和语气敏感，容易追问。")
            user_b.append(f"{label_b}可能在压力下减少表达，需要先降低对抗感。")

        if finding_counts.get("conflict"):
            user_a.append(f"历史相似证据里有冲突，{label_a}可能会担心关系被否定。")
            user_b.append(f"历史相似证据里有冲突，{label_b}可能会更在意边界和事实准确性。")
        if finding_counts.get("repair"):
            user_a.append(f"历史上修复线索有效，{label_a}适合给出具体改变。")
            user_b.append(f"历史上修复并非无效，{label_b}可能接受低压、具体的缓和。")
        if finding_counts.get("cold"):
            user_a.append(f"冷淡类证据较多时，{label_a}容易把沉默理解为疏远。")
            user_b.append(f"冷淡类证据较多时，{label_b}可能需要空间而不是被连续追问。")

        if not user_a:
            user_a.append(f"{label_a}大概率会关注事件是否影响亲密感和确定性。")
        if not user_b:
            user_b.append(f"{label_b}大概率会关注表达是否尊重她的状态、边界和节奏。")
        return {label_a: user_a[:5], label_b: user_b[:5], "USER_A": user_a[:5], "USER_B": user_b[:5]}

    user_a: list[str] = []
    user_b: list[str] = []
    label_a = profile.participant_a_label
    label_b = profile.participant_b_label

    if "道歉" in event or "错" in event or "sorry" in lowered:
        user_a.append(f"{label_a}可能更倾向于快速解释、补偿和推进修复。")
        user_b.append(f"{label_b}可能会先观察诚意是否具体，短期回应未必立刻变热。")
    if "未来" in event or "计划" in event or "见面" in event or "旅行" in event:
        user_a.append(f"{label_a}可能希望通过计划感获得确定性。")
        user_b.append(f"{label_b}可能更关注计划是否尊重当下状态和选择空间。")
    if "冷淡" in event or "不回" in event or "消息" in event:
        user_a.append(f"{label_a}可能对回应速度和语气敏感，容易追问。")
        user_b.append(f"{label_b}可能在压力下减少表达，需要先降低对抗感。")

    if finding_counts.get("conflict"):
        user_a.append(f"历史相似证据里有冲突，{label_a}可能会担心关系被否定。")
        user_b.append(f"历史相似证据里有冲突，{label_b}可能会更在意边界和事实准确性。")
    if finding_counts.get("repair"):
        user_a.append(f"历史上修复线索有效，{label_a}适合给出具体改变。")
        user_b.append(f"历史上修复并非无效，{label_b}可能接受低压、具体的缓和。")
    if finding_counts.get("cold"):
        user_a.append(f"冷淡类证据较多时，{label_a}容易把沉默理解为疏远。")
        user_b.append(f"冷淡类证据较多时，{label_b}可能需要空间而不是被连续追问。")

    if not user_a:
        user_a.append(f"{label_a}大概率会关注事件是否影响亲近感和确定性。")
    if not user_b:
        user_b.append(f"{label_b}大概率会关注表达是否尊重当下状态、边界和节奏。")
    return {label_a: user_a[:5], label_b: user_b[:5]}


def build_suggestions(risks: list[str]) -> list[str]:
    suggestions = [
        "先用一句话确认对方感受，再说明自己的意图。",
        "把请求拆成可拒绝、可调整的选项，避免让对方感觉被逼表态。",
        "如果涉及道歉，必须包含具体行为和下一次怎么做，而不是只说我错了。",
    ]
    if any("冷淡" in risk or "回应" in risk for risk in risks):
        suggestions.append("不要连续追问为什么不回，改成约定一个稍后再聊的时间点。")
    if any("承诺" in risk or "未来" in risk for risk in risks):
        suggestions.append("未来计划用小步确认，不要一次性抛长期压力。")
    return suggestions[:6]


def simulate_pk(event: str, evidence: list[dict[str, Any]], summary: dict[str, Any]) -> dict[str, Any]:
    profile = profile_from_payload(summary)
    evidence_summary = summarize_evidence(evidence)
    average_scores = summary.get("average_scores", {})
    risks = infer_primary_risks(evidence_summary, average_scores, profile)
    reactions = infer_reactions(event, evidence_summary, profile)
    suggestions = build_suggestions(risks)
    return {
        "event": event,
        "evidence_summary": evidence_summary,
        "likely_reactions": reactions,
        "risk_points": risks,
        "suggested_strategy": suggestions,
        "evidence": evidence[:8],
    }
