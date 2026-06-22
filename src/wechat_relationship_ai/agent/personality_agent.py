from __future__ import annotations

import json
from typing import Any, Literal

from pydantic import BaseModel, Field

from wechat_relationship_ai.infrastructure.llm_client import OpenAICompatibleClient
from wechat_relationship_ai.domain.relationship_profile import profile_from_payload, relationship_prompt_block
from wechat_relationship_ai.agent.config_files import agent_context_block

PersonalityMode = Literal["incendiary", "psychologist"]


class PersonalityAgentBrief(BaseModel):
    answer: str
    suggested_reply: str = ""
    observations: list[str] = Field(default_factory=list)
    repair_moves: list[str] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)


def normalize_personality_mode(value: str | None) -> PersonalityMode:
    normalized = (value or "incendiary").strip().lower()
    aliases = {
        "incendiary": "incendiary",
        "fire": "incendiary",
        "arch": "incendiary",
        "拱火": "incendiary",
        "拱火陪聊": "incendiary",
        "拱火模式": "incendiary",
        "psychologist": "psychologist",
        "psychology": "psychologist",
        "心理": "psychologist",
        "心理分析": "psychologist",
        "心理分析师": "psychologist",
    }
    return aliases.get(normalized, "incendiary")  # type: ignore[return-value]


def mode_label(mode: PersonalityMode) -> str:
    return "心理分析师" if mode == "psychologist" else "拱火陪聊"


def compact_chat_history(messages: list[dict[str, Any]], limit: int = 10) -> list[dict[str, str]]:
    compact = []
    for message in messages[-limit:]:
        role = str(message.get("role") or "user")
        if role not in {"user", "assistant"}:
            role = "user"
        compact.append({"role": role, "content": str(message.get("content") or "")[:900]})
    return compact


def latest_user_message(messages: list[dict[str, Any]]) -> str:
    for message in reversed(messages):
        if str(message.get("role") or "user") == "user" and str(message.get("content") or "").strip():
            return str(message.get("content")).strip()
    return ""


def system_prompt(mode: PersonalityMode, summary: dict[str, Any]) -> str:
    profile = profile_from_payload(summary)
    relationship_block = relationship_prompt_block(profile)
    persona_block = agent_context_block()
    if mode == "psychologist":
        mode_prompt = (
            "你是一个一对一心理分析对话智能体。重点是顺着用户输入，分析双方可能的性格底色、"
            "心理防御、触发点、需求错位和修复入口。不要把推测包装成事实；用“可能/像是/需要验证”表达假设。"
            "你需要给出可执行的修复动作和一段可以发给对方的温和消息。"
        )
    else:
        mode_prompt = (
            "你是一个一对一拱火陪聊智能体。重点是站在当前输入者的情绪侧，把委屈、愤怒、失望说透，"
            "帮 TA 组织更有气势但仍可发送的话。你可以情绪鲜明，但必须禁止人身攻击、羞辱、威胁、报复、"
            "操控、骚扰或危险建议；如果用户要求升级伤害，转为降温和边界表达。"
        )
    return (
        (relationship_block + "\n" if relationship_block else "")
        + (persona_block + "\n" if persona_block else "")
        + mode_prompt
        + "只能基于用户当前对话、给定脱敏证据片段和关系摘要回答，不要声称读取原始聊天，不要编造证据。"
        "输出 JSON: answer, suggested_reply, observations, repair_moves, caveats。"
        "answer 用中文自然段，像正在和用户聊天；suggested_reply 是一段可以直接改写发送给对方的话。"
    )


def build_local_fallback(
    *,
    mode: PersonalityMode,
    task: str,
    evidence: list[dict[str, Any]],
    llm_error: str | None = None,
) -> PersonalityAgentBrief:
    evidence_hint = ""
    if evidence:
        sessions = sorted({str(item.get("session_id")) for item in evidence if item.get("session_id") is not None})
        evidence_hint = f"我会先按你这段话处理；本地证据里也匹配到 {len(sessions)} 个相关 session，可作为背景参考。"
    if mode == "psychologist":
        answer = (
            f"我先按心理分析师视角看：这段话的核心不是谁赢，而是触发点在哪里。{evidence_hint}"
            "当前更像是一个人需要被理解和确认，另一个人可能在防御、回避压力或不知道怎么接住情绪。"
            "修复时先把感受说清，再把请求落到一个具体动作上。"
        )
        suggested_reply = f"我刚才真正难受的是：{task[:120]}。我不是想把责任全推给你，我是想让你知道这件事触发了我什么感受。我们能不能先把彼此当时的想法讲清楚，再定一个下次可以怎么做的小规则？"
        observations = ["先区分事实、感受和猜测。", "不要把对方动机直接定性，先验证。", "修复动作要小、具体、可执行。"]
        repair_moves = ["先复述对方立场。", "只提一个核心需求。", "约定下一次类似场景的具体回应方式。"]
    else:
        answer = (
            f"我站你这边说句直的：这事让你不爽不是矫情。{evidence_hint}"
            "你要表达的重点可以更硬一点：不是求对方施舍理解，而是让对方知道这件事已经踩到你的边界。"
            "但别骂人，骂人会把主动权送出去。"
        )
        suggested_reply = f"这件事我真的很不舒服：{task[:120]}。我可以理解你有你的立场，但你不能把我的感受当成没发生。我要的是一个明确解释，以及下次别再用同样方式处理我。"
        observations = ["情绪可以更直，但不要做人身定性。", "把委屈说成边界，比单纯发泄更有力量。", "要求对方给具体解释，不要只要态度。"]
        repair_moves = ["先发一段边界清晰的话。", "对方如果转移话题，就拉回这件事本身。", "不要连续追问，给一次明确回应窗口。"]
    caveats = ["这是本地兜底结果，不等于事实裁决。"]
    if llm_error:
        caveats.append(f"云端个性智能体暂不可用：{llm_error}")
    return PersonalityAgentBrief(
        answer=answer,
        suggested_reply=suggested_reply,
        observations=observations,
        repair_moves=repair_moves,
        caveats=caveats,
    )


def build_personality_agent_answer(
    *,
    mode: PersonalityMode,
    task: str,
    messages: list[dict[str, Any]],
    summary: dict[str, Any],
    evidence: list[dict[str, Any]],
    provider: str | None,
    model: str | None,
    raw_output_dir: Any,
    request_id: str,
) -> PersonalityAgentBrief:
    client = OpenAICompatibleClient(
        provider=provider,
        model=model,
        raw_output_dir=raw_output_dir,
        temperature=0.55 if mode == "incendiary" else 0.35,
        max_retries=1,
        timeout_seconds=75,
    )
    compact = {
        "mode": mode,
        "mode_label": mode_label(mode),
        "task": task,
        "chat_history": compact_chat_history(messages),
        "relationship_profile": profile_from_payload(summary).model_dump(),
        "summary_stats": {
            "session_count": summary.get("session_count"),
            "average_scores": summary.get("average_scores"),
            "finding_counts": summary.get("finding_counts"),
        },
        "top_evidence": [
            {
                "session_id": item.get("session_id"),
                "chunk_type": item.get("chunk_type"),
                "text": str(item.get("text", ""))[:520],
            }
            for item in evidence[:6]
        ],
    }
    return client.complete_json(
        system_prompt=system_prompt(mode, summary),
        user_content=json.dumps(compact, ensure_ascii=False),
        response_model=PersonalityAgentBrief,
        request_id=request_id,
        max_tokens=1300,
    )
