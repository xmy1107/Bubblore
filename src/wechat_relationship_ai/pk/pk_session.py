from __future__ import annotations

import json
import os
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

import fcntl

from pydantic import BaseModel, Field, field_validator, model_validator

from wechat_relationship_ai.infrastructure.llm_client import OpenAICompatibleClient
from wechat_relationship_ai.pk.pk_simulator import simulate_pk
from wechat_relationship_ai.domain.relationship_profile import load_relationship_profile, profile_from_payload

DEFAULT_PK_DIR = Path("data/derived/pk_sessions")


def default_pk_dir() -> Path:
    from wechat_relationship_ai.services.object_paths import object_path

    return object_path("pk_sessions", DEFAULT_PK_DIR)

Perspective = Literal["participant_a", "participant_b", "male", "female", "joint"]
PKMode = Literal["mediator"]


class PKEvaluation(BaseModel):
    support_score: float = Field(ge=-100, le=100)
    stance: Literal["participant_a", "participant_b", "male", "female", "neutral"]
    summary: str
    participant_a_case: str = ""
    participant_b_case: str = ""
    male_case: str | None = None
    female_case: str | None = None
    common_ground: str
    emotional_bias_notes: list[str] = Field(default_factory=list)
    recommended_argument_topics: list[str] = Field(default_factory=list)
    next_questions: list[str] = Field(default_factory=list)
    suggested_next_step: str

    @field_validator("stance", mode="before")
    @classmethod
    def normalize_stance(cls, value: Any) -> str:
        if not isinstance(value, str):
            return "neutral"
        normalized = value.strip().lower()
        if normalized in {"male", "female"}:
            profile = load_relationship_profile()
            if profile.relationship_type == "friends":
                return "participant_a" if normalized == "male" else "participant_b"
            return normalized
        if normalized in {"participant_a", "participant_b", "neutral"}:
            return normalized
        if normalized in {"participant_a", "a", "user_a", "usera", "male", "man", "boy", "男", "男方", "朋友a"}:
            return "participant_a"
        if normalized in {"participant_b", "b", "user_b", "userb", "female", "woman", "girl", "女", "女方", "朋友b"}:
            return "participant_b"
        if normalized == "neutral":
            return normalized
        if any(token in normalized for token in ["female", "woman", "girl", "女"]):
            return "participant_b"
        if any(token in normalized for token in ["male", "man", "boy", "男"]):
            return "participant_a"
        return "neutral"

    @model_validator(mode="before")
    @classmethod
    def normalize_case_fields(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        if not data.get("participant_a_case") and data.get("male_case"):
            data["participant_a_case"] = data.get("male_case")
        if not data.get("participant_b_case") and data.get("female_case"):
            data["participant_b_case"] = data.get("female_case")
        return data

    @model_validator(mode="after")
    def align_stance_with_score(self) -> "PKEvaluation":
        if self.stance == "neutral":
            profile = load_relationship_profile()
            negative_stance = "participant_a" if profile.relationship_type == "friends" else "male"
            positive_stance = "participant_b" if profile.relationship_type == "friends" else "female"
            if self.support_score >= 12:
                self.stance = positive_stance
            elif self.support_score <= -12:
                self.stance = negative_stance
        if self.male_case is None:
            self.male_case = self.participant_a_case
        if self.female_case is None:
            self.female_case = self.participant_b_case
        return self


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_pk_dir() -> Path:
    return Path(os.environ.get("WECHAT_AI_PK_DIR") or default_pk_dir())


def session_path(session_id: str, directory: Path | None = None) -> Path:
    return (directory or get_pk_dir()) / f"{session_id}.json"


def safe_session_id(session_id: str) -> str:
    return "".join(char for char in session_id if char.isalnum() or char in {"_", "-"})


@contextmanager
def file_lock(path: Path):
    lock_path = path.with_suffix(path.suffix + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    temp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temp_path.replace(path)


def write_session(record: dict[str, Any], directory: Path | None = None) -> None:
    path = session_path(str(record["session_id"]), directory)
    with file_lock(path):
        atomic_write_json(path, record)


def read_session(session_id: str, directory: Path | None = None) -> dict[str, Any]:
    safe_id = safe_session_id(session_id)
    if not safe_id or safe_id != session_id:
        raise FileNotFoundError(session_id)
    path = session_path(safe_id, directory)
    if not path.exists():
        raise FileNotFoundError(str(path))
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"PK session must be an object: {path}")
    return payload


def delete_session(session_id: str, directory: Path | None = None) -> bool:
    safe_id = safe_session_id(session_id)
    if not safe_id or safe_id != session_id:
        return False
    path = session_path(safe_id, directory)
    with file_lock(path):
        if not path.exists():
            return False
        path.unlink()
    return True


def list_sessions(directory: Path | None = None, *, limit: int = 50) -> list[dict[str, Any]]:
    root = directory or get_pk_dir()
    if not root.exists():
        return []
    items: list[dict[str, Any]] = []
    for path in sorted(root.glob("*.json"), key=lambda item: item.stat().st_mtime_ns, reverse=True)[:limit]:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        if not isinstance(payload, dict):
            continue
        rounds = payload.get("rounds") or []
        latest_round = rounds[-1] if rounds else {}
        input_count = sum(len(round_item.get("inputs") or []) or 1 for round_item in rounds)
        first_input = str(payload.get("local_input") or latest_round.get("local_message") or "")
        items.append(
            {
                "session_id": payload.get("session_id") or path.stem,
                "created_at": payload.get("created_at"),
                "updated_at": payload.get("updated_at"),
                "perspective": payload.get("perspective"),
                "round_count": len(rounds),
                "input_count": input_count,
                "first_input": first_input[:120],
                "title": first_input[:80],
                "latest_evaluation": latest_round.get("evaluation"),
            }
        )
    return items


def new_session(
    *,
    local_input: str,
    storage_input: str,
    perspective: Perspective,
    pk_mode: PKMode = "mediator",
    evidence: list[dict[str, Any]],
    heuristic: dict[str, Any],
    provider: str | None,
    model: str | None,
    directory: Path | None = None,
) -> dict[str, Any]:
    record = {
        "session_id": uuid.uuid4().hex[:12],
        "created_at": now_iso(),
        "updated_at": now_iso(),
        "local_input": local_input,
        "storage_input": storage_input,
        "perspective": perspective,
        "pk_mode": pk_mode,
        "provider": provider,
        "model": model,
        "relationship_profile": load_relationship_profile().model_dump(),
        "evidence": evidence[:10],
        "heuristic": heuristic,
        "rounds": [],
    }
    write_session(record, directory)
    return record


def append_round(
    record: dict[str, Any],
    *,
    speaker: str,
    local_message: str,
    storage_message: str,
    perspective: Perspective,
    evaluation: dict[str, Any],
    pk_mode: PKMode = "mediator",
    source: str | None = None,
    evidence: list[dict[str, Any]] | None = None,
    heuristic: dict[str, Any] | None = None,
    evidence_summary: dict[str, Any] | None = None,
    rag_meta: dict[str, Any] | None = None,
    directory: Path | None = None,
) -> dict[str, Any]:
    path = session_path(str(record["session_id"]), directory)
    with file_lock(path):
        if path.exists():
            latest = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(latest, dict):
                record = latest
        rounds = list(record.get("rounds", []))
        input_item = {
            "created_at": now_iso(),
            "speaker": speaker,
            "local_message": local_message,
            "storage_message": storage_message,
            "perspective": perspective,
        }
        if rounds:
            # A PK session is one debate thread. Continued analysis updates the same
            # round instead of creating fake new rounds for each submitted message.
            round_item = dict(rounds[-1])
            inputs = list(round_item.get("inputs") or [])
            if not inputs and round_item.get("local_message"):
                inputs.append(
                    {
                        "created_at": round_item.get("created_at"),
                        "speaker": round_item.get("speaker"),
                        "local_message": round_item.get("local_message"),
                        "storage_message": round_item.get("storage_message"),
                        "perspective": round_item.get("perspective"),
                    }
                )
            inputs.append(input_item)
            round_item["inputs"] = inputs
            round_item["updated_at"] = now_iso()
            round_item["speaker"] = speaker
            round_item["local_message"] = local_message
            round_item["storage_message"] = storage_message
            round_item["perspective"] = perspective
            round_item["pk_mode"] = pk_mode
            round_item["evaluation"] = evaluation
            if source is not None:
                round_item["source"] = source
            if evidence is not None:
                round_item["evidence"] = evidence[:10]
            if heuristic is not None:
                round_item["heuristic"] = heuristic
            if evidence_summary is not None:
                round_item["evidence_summary"] = evidence_summary
            if rag_meta is not None:
                round_item["rag_meta"] = rag_meta
            round_item["analysis_count"] = int(round_item.get("analysis_count") or 1) + 1
            rounds[-1] = round_item
        else:
            rounds.append(
                {
                    "round": 1,
                    "created_at": now_iso(),
                    "updated_at": now_iso(),
                    "speaker": speaker,
                    "local_message": local_message,
                    "storage_message": storage_message,
                    "perspective": perspective,
                    "pk_mode": pk_mode,
                    "inputs": [input_item],
                    "evaluation": evaluation,
                    "source": source,
                    "evidence": evidence[:10] if evidence is not None else [],
                    "heuristic": heuristic or {},
                    "evidence_summary": evidence_summary or {},
                    "rag_meta": rag_meta or {},
                    "analysis_count": 1,
                }
            )
        record["rounds"] = rounds
        record["updated_at"] = now_iso()
        record["perspective"] = perspective
        record["pk_mode"] = pk_mode
        atomic_write_json(path, record)
    return record


def normalize_pk_mode(value: str | None) -> PKMode:
    normalized = (value or "mediator").strip().lower()
    aliases = {
        "mediator": "mediator",
        "调解师": "mediator",
        "调节师": "mediator",
        "客观": "mediator",
        "neutral": "mediator",
    }
    return aliases.get(normalized, "mediator")  # type: ignore[return-value]


def pk_mode_prompt(pk_mode: PKMode) -> str:
    return (
        "当前角色模式：调解师模式。你要冷静、客观、克制，平衡双方合理性，"
        "优先提炼可验证事实、共同点、边界和下一步修复动作。"
    )


def build_pk_system_prompt(pk_mode: PKMode = "mediator") -> str:
    profile = load_relationship_profile()
    mode_prompt = pk_mode_prompt(pk_mode)
    if profile.relationship_type != "friends":
        return (
            mode_prompt +
            "你是一个关系冲突复盘评估器。你必须保持中立，降低双方情绪化表达的影响，"
            "只基于给定的本轮输入、历史证据、启发式风险摘要和已有 PK 记录来判断。"
            "输出必须是 JSON，字段为 support_score, stance, summary, male_case, female_case, "
            "common_ground, emotional_bias_notes, recommended_argument_topics, next_questions, suggested_next_step。"
            "support_score 范围 -100 到 100，-100 表示明显支持男方，100 表示明显支持女方，0 表示无明显偏向。"
            "stance 只能输出 male、female 或 neutral，不允许输出其它枚举或解释性短语。"
            "recommended_argument_topics 是推荐争论/吵架也应该围绕的具体议题，必须是可解决的事实、需求或边界，不要推荐人身攻击。"
        )
    return (
        mode_prompt +
        f"当前关系设定是{profile.relationship_label}。USER_A={profile.participant_a_label}，USER_B={profile.participant_b_label}。"
        "你是一个关系分歧复盘评估器。你必须保持中立，降低双方情绪化表达的影响，"
        "只基于给定的本轮输入、历史证据、启发式风险摘要和已有 PK 记录来判断。"
        "输出必须是 JSON，字段为 support_score, stance, summary, participant_a_case, participant_b_case, "
        "common_ground, emotional_bias_notes, recommended_argument_topics, next_questions, suggested_next_step。"
        f"support_score 范围 -100 到 100，-100 表示明显支持{profile.support_score_negative_label}，"
        f"100 表示明显支持{profile.support_score_positive_label}，0 表示无明显偏向。"
        "stance 只能输出 participant_a、participant_b 或 neutral，不允许输出其它枚举或解释性短语。"
        f"recommended_argument_topics 是推荐{profile.argument_label}也应该围绕的具体议题，必须是可解决的事实、需求或边界，不要推荐人身攻击。"
        "如果当前是朋友关系，不要把分歧默认解释成恋爱占有、情侣承诺或暧昧拉扯，除非输入证据明确出现。"
    )


def normalize_perspective(value: str) -> Perspective:
    normalized = (value or "joint").strip().lower()
    aliases = {
        "male": "participant_a",
        "man": "participant_a",
        "boy": "participant_a",
        "男": "participant_a",
        "男方": "participant_a",
        "user_a": "participant_a",
        "a": "participant_a",
        "female": "participant_b",
        "woman": "participant_b",
        "girl": "participant_b",
        "女": "participant_b",
        "女方": "participant_b",
        "user_b": "participant_b",
        "b": "participant_b",
        "participant_a": "participant_a",
        "participant_b": "participant_b",
        "joint": "joint",
        "共同": "joint",
    }
    return aliases.get(normalized, "joint")  # type: ignore[return-value]


def build_pk_user_content(
    *,
    storage_input: str,
    perspective: Perspective,
    pk_mode: PKMode = "mediator",
    evidence: list[dict[str, Any]],
    heuristic: dict[str, Any],
    rounds: list[dict[str, Any]],
) -> str:
    profile = load_relationship_profile()
    if profile.relationship_type != "friends":
        perspective_note = {
            "participant_a": "这轮主要评估男方视角，但仍需指出男方可能的盲点。",
            "participant_b": "这轮主要评估女方视角，但仍需指出女方可能的盲点。",
            "male": "这轮主要评估男方视角，但仍需指出男方可能的盲点。",
            "female": "这轮主要评估女方视角，但仍需指出女方可能的盲点。",
            "joint": "这轮按共同认为的中立视角评估，优先找共识和可执行下一步。",
        }[perspective]
        compact_evidence = [
            {
                "score": item.get("score"),
                "chunk_type": item.get("chunk_type"),
                "session_id": item.get("session_id"),
                "text": str(item.get("text", ""))[:700],
                "metadata": item.get("metadata", {}),
            }
            for item in evidence[:8]
        ]
        compact_rounds = [
            {
                "round": item.get("round"),
                "speaker": item.get("speaker"),
                "message": item.get("storage_message"),
                "inputs": item.get("inputs", []),
                "previous_evaluation": item.get("evaluation"),
            }
            for item in rounds[-4:]
        ]
        return json.dumps(
            {
                "task": "pk_evaluation",
                "pk_mode": pk_mode,
                "perspective": perspective,
                "perspective_note": perspective_note,
                "new_event_or_latest_message": storage_input,
                "history_rounds": compact_rounds,
                "heuristic_summary": heuristic,
                "retrieved_evidence": compact_evidence,
                "requirements": [
                    "同时呈现男方和女方的合理性，不要只替一方辩护。",
                    "指出情绪化、读心、扩大化、翻旧账等可能偏差。",
                    "给出 3-5 个 recommended_argument_topics：如果双方要吵，也建议只围绕这些具体议题吵。",
                    "给出下一轮最适合说的一句话或动作。",
                    "support_score 必须体现当前证据下的相对支持度。",
                ],
            },
            ensure_ascii=False,
        )
    perspective_note = {
        "participant_a": f"这轮主要评估{profile.participant_a_label}视角，但仍需指出{profile.participant_a_label}可能的盲点。",
        "participant_b": f"这轮主要评估{profile.participant_b_label}视角，但仍需指出{profile.participant_b_label}可能的盲点。",
        "male": f"这轮主要评估{profile.participant_a_label}视角，但仍需指出{profile.participant_a_label}可能的盲点。",
        "female": f"这轮主要评估{profile.participant_b_label}视角，但仍需指出{profile.participant_b_label}可能的盲点。",
        "joint": "这轮按共同认为的中立视角评估，优先找共识和可执行下一步。",
    }[perspective]
    compact_evidence = [
        {
            "score": item.get("score"),
            "chunk_type": item.get("chunk_type"),
            "session_id": item.get("session_id"),
            "text": str(item.get("text", ""))[:700],
            "metadata": item.get("metadata", {}),
        }
        for item in evidence[:8]
    ]
    compact_rounds = [
        {
            "round": item.get("round"),
            "speaker": item.get("speaker"),
            "message": item.get("storage_message"),
            "inputs": item.get("inputs", []),
            "previous_evaluation": item.get("evaluation"),
        }
        for item in rounds[-4:]
    ]
    return json.dumps(
        {
            "task": "pk_evaluation",
            "relationship_profile": profile.model_dump(),
            "pk_mode": pk_mode,
            "perspective": perspective,
            "perspective_note": perspective_note,
            "new_event_or_latest_message": storage_input,
            "history_rounds": compact_rounds,
            "heuristic_summary": heuristic,
            "retrieved_evidence": compact_evidence,
            "requirements": [
                f"同时呈现{profile.participant_a_label}和{profile.participant_b_label}的合理性，不要只替一方辩护。",
                "指出情绪化、读心、扩大化、翻旧账等可能偏差。",
                f"给出 3-5 个 recommended_argument_topics：如果双方要{profile.argument_label}，也建议只围绕这些具体议题。",
                "给出下一轮最适合说的一句话或动作。",
                "support_score 必须体现当前证据下的相对支持度。",
            ],
        },
        ensure_ascii=False,
    )


def evaluate_with_llm(
    *,
    storage_input: str,
    perspective: Perspective,
    pk_mode: PKMode = "mediator",
    evidence: list[dict[str, Any]],
    heuristic: dict[str, Any],
    rounds: list[dict[str, Any]],
    provider: str | None,
    model: str | None,
    raw_output_dir: Path,
    request_id: str,
) -> PKEvaluation:
    client = OpenAICompatibleClient(
        provider=provider,
        model=model,
        raw_output_dir=raw_output_dir,
        temperature=0.15,
        max_retries=2,
        timeout_seconds=45,
    )
    return client.complete_json(
        system_prompt=build_pk_system_prompt(pk_mode),
        user_content=build_pk_user_content(
            storage_input=storage_input,
            perspective=perspective,
            pk_mode=pk_mode,
            evidence=evidence,
            heuristic=heuristic,
            rounds=rounds,
        ),
        response_model=PKEvaluation,
        request_id=request_id,
        max_tokens=1600,
    )


def evaluate_with_llm_auto_fallback(
    *,
    storage_input: str,
    perspective: Perspective,
    pk_mode: PKMode = "mediator",
    evidence: list[dict[str, Any]],
    heuristic: dict[str, Any],
    rounds: list[dict[str, Any]],
    provider: str | None,
    model: str | None,
    raw_output_dir: Path,
    request_id: str,
) -> PKEvaluation:
    errors: list[str] = []
    providers: list[tuple[str | None, str | None]] = [(provider, model)]
    if (provider or "").lower() in {"auto", "autocode"}:
        providers.append(("deepseek", None))
    for attempt_provider, attempt_model in providers:
        try:
            return evaluate_with_llm(
                storage_input=storage_input,
                perspective=perspective,
                pk_mode=pk_mode,
                evidence=evidence,
                heuristic=heuristic,
                rounds=rounds,
                provider=attempt_provider,
                model=attempt_model,
                raw_output_dir=raw_output_dir,
                request_id=f"{request_id}_{attempt_provider or 'default'}",
            )
        except Exception as exc:
            errors.append(f"{attempt_provider or 'default'}: {exc}")
    raise RuntimeError("PK LLM evaluation failed; " + " | ".join(errors))


def heuristic_evaluation(event: str, evidence: list[dict[str, Any]], summary: dict[str, Any]) -> dict[str, Any]:
    result = simulate_pk(event, evidence, summary)
    profile = profile_from_payload(summary)
    finding_counts = result.get("evidence_summary", {}).get("finding_counts", {})
    support_score = 0.0
    support_score += float(finding_counts.get("cold", 0)) * 8
    support_score += float(finding_counts.get("boundary", 0)) * 8
    support_score -= float(finding_counts.get("repair", 0)) * 6
    support_score -= float(finding_counts.get("commitment", 0)) * 4
    support_score = max(-30.0, min(30.0, support_score))
    if profile.relationship_type != "friends":
        result["evaluation"] = {
            "support_score": support_score,
            "stance": "female" if support_score > 10 else "male" if support_score < -10 else "neutral",
            "summary": "本地启发式备用评估，云 API 不可用时使用。",
            "male_case": "参考历史证据中男方对确定性、回应和修复的需求。",
            "female_case": "参考历史证据中女方对边界、节奏和低压沟通的需求。",
            "common_ground": "先降低对抗，再讨论具体行为和下一步。",
            "emotional_bias_notes": result.get("risk_points", [])[:3],
            "recommended_argument_topics": [
                "这次具体行为哪里让对方感到受伤或被忽视",
                "下一次冷淡/失联时双方各自能接受的处理时限",
                "需要被安抚的一方到底需要语言回应还是行动安排",
            ],
            "next_questions": ["这轮最想解决的是事实、情绪还是下一步安排？"],
            "suggested_next_step": (result.get("suggested_strategy") or ["先确认感受，再给具体下一步。"])[0],
        }
        return result
    result["evaluation"] = {
        "support_score": support_score,
        "stance": "participant_b" if support_score > 10 else "participant_a" if support_score < -10 else "neutral",
        "summary": "本地启发式备用评估，云 API 不可用时使用。",
        "participant_a_case": f"参考历史证据中{profile.participant_a_label}对确定性、回应和修复的需求。",
        "participant_b_case": f"参考历史证据中{profile.participant_b_label}对边界、节奏和低压沟通的需求。",
        "male_case": f"参考历史证据中{profile.participant_a_label}对确定性、回应和修复的需求。",
        "female_case": f"参考历史证据中{profile.participant_b_label}对边界、节奏和低压沟通的需求。",
        "common_ground": "先降低对抗，再讨论具体行为和下一步。",
        "emotional_bias_notes": result.get("risk_points", [])[:3],
        "recommended_argument_topics": [
            "这次具体行为哪里让对方感到受伤或被忽视",
            "下一次冷淡/失联时双方各自能接受的处理时限",
            "需要被安抚的一方到底需要语言回应还是行动安排",
        ],
        "next_questions": ["这轮最想解决的是事实、情绪还是下一步安排？"],
        "suggested_next_step": (result.get("suggested_strategy") or ["先确认感受，再给具体下一步。"])[0],
    }
    return result
