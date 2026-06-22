from __future__ import annotations

import argparse
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal

RelationshipType = Literal["friends", "romantic"]

DEFAULT_PROFILE_PATH = Path("data/derived/relationship_profile.json")
DEFAULT_RELATIONSHIP_TYPE: RelationshipType = "romantic"


def default_profile_path() -> Path:
    from wechat_relationship_ai.services.object_paths import object_path

    return object_path("relationship_profile", DEFAULT_PROFILE_PATH)


@dataclass(frozen=True)
class RelationshipProfile:
    relationship_type: RelationshipType
    relationship_label: str
    participant_a_label: str
    participant_b_label: str
    participant_a_role: str
    participant_b_role: str
    closeness_metric_label: str
    closeness_metric_description: str
    support_score_negative_label: str
    support_score_positive_label: str
    argument_label: str
    prompt_context: str

    def model_dump(self) -> dict[str, Any]:
        return asdict(self)


def normalize_relationship_type(value: str | None) -> RelationshipType:
    normalized = (value or DEFAULT_RELATIONSHIP_TYPE).strip().lower().replace("-", "_")
    aliases = {
        "friend": "friends",
        "friends": "friends",
        "friendship": "friends",
        "朋友": "friends",
        "友情": "friends",
        "romance": "romantic",
        "romantic": "romantic",
        "couple": "romantic",
        "couples": "romantic",
        "lover": "romantic",
        "lovers": "romantic",
        "情侣": "romantic",
        "恋爱": "romantic",
    }
    result = aliases.get(normalized)
    if result not in {"friends", "romantic"}:
        raise ValueError("relationship type must be friends or romantic")
    return result  # type: ignore[return-value]


def profile_for_type(relationship_type: str | None) -> RelationshipProfile:
    kind = normalize_relationship_type(relationship_type)
    if kind == "romantic":
        return RelationshipProfile(
            relationship_type="romantic",
            relationship_label="情侣关系",
            participant_a_label="自己",
            participant_b_label="对方",
            participant_a_role="参与者A",
            participant_b_role="参与者B",
            closeness_metric_label="甜度",
            closeness_metric_description="恋爱关系中的甜蜜、亲密、心动、撒娇、仪式感和互相确认。",
            support_score_negative_label="自己",
            support_score_positive_label="对方",
            argument_label="争论/吵架",
            prompt_context=(
                "当前关系设定是情侣关系。可以分析恋爱亲密、甜度、承诺、未来计划、边界和冲突，"
                "但仍必须只基于聊天证据，不要过度脑补。"
            ),
        )
    return RelationshipProfile(
        relationship_type="friends",
        relationship_label="朋友关系",
        participant_a_label="朋友A",
        participant_b_label="朋友B",
        participant_a_role="朋友A",
        participant_b_role="朋友B",
        closeness_metric_label="友情温度",
        closeness_metric_description=(
            "朋友关系中的亲近、信任、支持、分享欲、轻松感和互相在乎；不是恋爱甜度、暧昧度或情侣亲密度。"
        ),
        support_score_negative_label="朋友A",
        support_score_positive_label="朋友B",
        argument_label="争论/分歧",
        prompt_context=(
            "当前关系设定是朋友关系。默认按朋友、同学、同事或普通社交关系理解。"
            "不要默认双方是情侣、暧昧对象、恋爱对象或伴侣；只有聊天文本明确出现恋爱/暧昧/情侣证据时，"
            "才可以把相关片段标为这类信号。sweetness_score 在朋友分支中表示友情温度，"
            "即亲近、信任、支持和轻松感，不表示恋爱甜度。commitment/future_plan 表示朋友间约定、共同安排、"
            "互相支持或长期联系预期，不默认结婚、见家长、同居等恋爱议题。"
        ),
    )


def profile_from_payload(payload: dict[str, Any] | None) -> RelationshipProfile:
    if not isinstance(payload, dict):
        return profile_for_type(None)
    profile_payload = payload.get("relationship_profile")
    if isinstance(profile_payload, dict):
        relationship_type = profile_payload.get("relationship_type")
        try:
            base = profile_for_type(str(relationship_type or DEFAULT_RELATIONSHIP_TYPE))
            return RelationshipProfile(
                relationship_type=normalize_relationship_type(str(relationship_type or "")),
                relationship_label=str(profile_payload.get("relationship_label") or base.relationship_label),
                participant_a_label=str(profile_payload.get("participant_a_label") or base.participant_a_label),
                participant_b_label=str(profile_payload.get("participant_b_label") or base.participant_b_label),
                participant_a_role=str(profile_payload.get("participant_a_role") or base.participant_a_role),
                participant_b_role=str(profile_payload.get("participant_b_role") or base.participant_b_role),
                closeness_metric_label=str(profile_payload.get("closeness_metric_label") or base.closeness_metric_label),
                closeness_metric_description=str(
                    profile_payload.get("closeness_metric_description") or base.closeness_metric_description
                ),
                support_score_negative_label=str(
                    profile_payload.get("support_score_negative_label") or base.support_score_negative_label
                ),
                support_score_positive_label=str(
                    profile_payload.get("support_score_positive_label") or base.support_score_positive_label
                ),
                argument_label=str(profile_payload.get("argument_label") or base.argument_label),
                prompt_context=str(profile_payload.get("prompt_context") or base.prompt_context),
            )
        except ValueError:
            pass
    return profile_for_type(str(payload.get("relationship_type") or DEFAULT_RELATIONSHIP_TYPE))


def load_relationship_profile(path: str | Path | None = None) -> RelationshipProfile:
    env_path = os.environ.get("WECHAT_AI_RELATIONSHIP_PROFILE_PATH")
    env_type = os.environ.get("WECHAT_AI_RELATIONSHIP_TYPE")
    profile_path = Path(path or env_path or default_profile_path())
    if profile_path.exists():
        data = json.loads(profile_path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError(f"relationship profile must be a JSON object: {profile_path}")
        return profile_from_payload({"relationship_profile": data})
    return profile_for_type(env_type or DEFAULT_RELATIONSHIP_TYPE)


def write_relationship_profile(profile: RelationshipProfile, path: str | Path | None = None) -> Path:
    profile_path = Path(path or os.environ.get("WECHAT_AI_RELATIONSHIP_PROFILE_PATH") or default_profile_path())
    profile_path.parent.mkdir(parents=True, exist_ok=True)
    profile_path.write_text(json.dumps(profile.model_dump(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return profile_path


def relationship_prompt_block(profile: RelationshipProfile) -> str:
    if profile.relationship_type != "friends":
        return ""
    return (
        f"关系设定: {profile.relationship_label}\n"
        f"参与者: USER_A={profile.participant_a_label}; USER_B={profile.participant_b_label}\n"
        f"核心解释: {profile.prompt_context}\n"
        f"分数字段说明: sweetness_score 在当前设定中显示为「{profile.closeness_metric_label}」，"
        f"含义是 {profile.closeness_metric_description}\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Create the relationship profile used by analysis and UI.")
    parser.add_argument("--type", choices=["friends", "romantic"], required=True)
    parser.add_argument("--output", type=Path, default=DEFAULT_PROFILE_PATH)
    args = parser.parse_args()

    path = write_relationship_profile(profile_for_type(args.type), args.output)
    print(json.dumps({"output": str(path), "relationship_type": args.type}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
