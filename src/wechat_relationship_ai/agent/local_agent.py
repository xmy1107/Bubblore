from __future__ import annotations

import json
import os
import uuid
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

import fcntl

from pydantic import BaseModel, Field

from wechat_relationship_ai.agent.config_files import agent_context_block
from wechat_relationship_ai.infrastructure.llm_client import OpenAICompatibleClient
from wechat_relationship_ai.domain.relationship_profile import (
    RelationshipProfile,
    load_relationship_profile,
    profile_from_payload,
    relationship_prompt_block,
)

LINE_CHART_KEYWORDS = ["折线图", "折线", "线图", "曲线", "趋势", "走势图", "变化图", "line", "line chart"]
BAR_CHART_KEYWORDS = ["柱状图", "柱形图", "条形图", "bar", "bar chart"]
IMAGE_GENERATION_KEYWORDS = [
    "漫画",
    "插画",
    "图片",
    "图像",
    "画面",
    "分镜",
    "图标",
    "视觉",
    "配图",
    "封面",
    "海报",
    "表情包",
    "头像",
    "icon",
    "visual",
    "cover",
    "comic",
    "image",
    "illustration",
    "poster",
]
IMAGE_CREATION_KEYWORDS = [
    "生成",
    "画",
    "画张",
    "画一张",
    "画个",
    "生成一张",
    "生成个",
    "做一张",
    "做个",
    "制作",
    "create",
    "generate",
    "draw",
]
IMAGE_REFERENCE_KEYWORDS = [
    "这张图",
    "这张图片",
    "这个图",
    "这个图片",
    "截图",
    "照片",
    "看图",
    "识别",
    "分析这张",
    "理解这张",
    "上传图片",
    "用户上传图片",
    "图片附件",
    "uploaded image",
]
AGENT_AVAILABLE_TOOLS = [
    {"name": "draw_line_chart", "description": "绘制关系指标趋势折线图"},
    {"name": "draw_bar_chart", "description": "绘制关键词、事件或标签频率柱状图"},
    {"name": "build_image_prompt", "description": "把脱敏聊天细节整理成角色、场景、构图和视觉提示词"},
    {"name": "generate_image", "description": "使用已配置图片模型生成漫画、插画、海报或视觉图"},
    {"name": "vision_image_understanding", "description": "理解用户本轮上传的图片、截图或照片"},
    {"name": "search_chat_history", "description": "检索脱敏聊天证据"},
    {"name": "search_sessions", "description": "按条件查找会话"},
    {"name": "compute_statistics", "description": "计算平均值、总数、最大最小等统计"},
    {"name": "compare_metrics", "description": "比较不同时间段或标签下的指标"},
    {"name": "simulate_pk_outcome", "description": "模拟冲突/表达场景的 PK 结果"},
]


def available_tool_summary() -> str:
    return "；".join(f"{tool['name']}（{tool['description']}）" for tool in AGENT_AVAILABLE_TOOLS)


def is_image_generation_request(task: str) -> bool:
    lowered = task.lower()
    if any(keyword in task or keyword in lowered for keyword in IMAGE_REFERENCE_KEYWORDS):
        return any(keyword in task or keyword in lowered for keyword in IMAGE_CREATION_KEYWORDS)
    has_generation_word = any(keyword in task or keyword in lowered for keyword in IMAGE_CREATION_KEYWORDS)
    has_image_word = any(keyword in task or keyword in lowered for keyword in IMAGE_GENERATION_KEYWORDS)
    return has_image_word or (has_generation_word and any(keyword in task for keyword in ["一张", "一个", "图", "画", "icon"]))


def attachment_display_items(attachments: Any, *, include_data: bool = False, limit: int = 6) -> list[dict[str, Any]]:
    if not isinstance(attachments, list):
        return []
    items: list[dict[str, Any]] = []
    for attachment in attachments[:limit]:
        if not isinstance(attachment, dict):
            continue
        item = {
            "name": str(attachment.get("name") or "图片附件")[:180],
            "type": str(attachment.get("type") or "image/*")[:80],
            "size": int(attachment.get("size") or 0) if str(attachment.get("size") or "").isdigit() else attachment.get("size"),
        }
        if include_data and isinstance(attachment.get("data_url"), str):
            item["data_url"] = attachment["data_url"]
        items.append(item)
    return items


def metric_aliases(profile: RelationshipProfile | None = None) -> dict[str, tuple[str, list[str]]]:
    profile = profile or load_relationship_profile()
    if profile.relationship_type != "friends":
        label_a = profile.participant_a_label
        label_b = profile.participant_b_label
        return {
            "sweetness_score": ("甜度", ["甜度", "甜", "亲密", "亲密度"]),
            "care_score": ("关心", ["关心", "照顾", "支持", "在乎"]),
            "coldness_score": ("冷淡", ["冷淡", "冷暴力", "冷处理", "疏远", "不回"]),
            "user_a_emotion_score": (f"{label_a}情绪", [f"{label_a}情绪", "USER_A情绪", "我的情绪"]),
            "user_b_emotion_score": (f"{label_b}情绪", [f"{label_b}情绪", "USER_B情绪", "对方情绪", "TA情绪"]),
            "support_proxy_score": ("付出/支持", ["付出", "投入", "贡献", "支持度", "帮忙", "迁就"]),
            "dependency_proxy_score": ("相互依赖度", ["相互依赖", "依赖度", "依赖"]),
            "initiative_proxy_score": ("进取心", ["进取心", "主动性", "推进", "行动力"]),
        }
    return {
        "sweetness_score": (
            profile.closeness_metric_label,
            [profile.closeness_metric_label, "友情温度", "亲近", "信任", "支持感", "甜度", "甜", "亲密", "亲密度"],
        ),
        "care_score": ("关心", ["关心", "照顾", "支持", "在乎"]),
        "coldness_score": ("冷淡", ["冷淡", "冷暴力", "冷处理", "疏远", "不回"]),
        "user_a_emotion_score": (
            f"{profile.participant_a_label}情绪",
            [f"{profile.participant_a_label}情绪", "朋友A情绪", "男方情绪", "我的情绪"],
        ),
        "user_b_emotion_score": (
            f"{profile.participant_b_label}情绪",
            [f"{profile.participant_b_label}情绪", "朋友B情绪", "女方情绪", "她情绪", "TA情绪"],
        ),
        "support_proxy_score": ("付出/支持", ["付出", "投入", "贡献", "支持度", "帮忙", "迁就"]),
        "dependency_proxy_score": ("相互依赖度", ["相互依赖", "依赖度", "依赖"]),
        "initiative_proxy_score": ("主动推进度", ["主动推进", "进取心", "主动性", "推进", "行动力"]),
    }


def event_aliases(profile: RelationshipProfile | None = None) -> dict[str, list[str]]:
    profile = profile or load_relationship_profile()
    if profile.relationship_type != "friends":
        return {
            "cold": ["冷淡", "冷暴力", "冷处理", "不回", "疏远"],
            "conflict": ["冲突", "争吵", "吵架", "矛盾"],
            "repair": ["修复", "和好", "道歉", "缓和"],
            "commitment": ["承诺", "确定性", "保证"],
            "future_plan": ["未来", "计划", "旅行", "见面"],
            "support": ["支持", "帮助", "照顾", "付出"],
            "money": ["钱", "转账", "红包", "付款", "收款", "花钱", "买单", "借钱", "还钱", "礼物", "金额", "账单"],
            "intimacy": ["亲密", "甜", "暧昧"],
        }
    return {
        "cold": ["冷淡", "冷暴力", "冷处理", "不回", "疏远"],
        "conflict": ["冲突", "争吵", "吵架", "争论", "分歧", "矛盾"],
        "repair": ["修复", "和好", "道歉", "缓和"],
        "commitment": ["承诺", "约定", "确定性", "保证"],
        "future_plan": ["未来", "计划", "旅行", "见面", "共同安排"],
        "support": ["支持", "帮助", "照顾", "付出"],
        "money": ["钱", "转账", "红包", "付款", "收款", "花钱", "买单", "借钱", "还钱", "礼物", "金额", "账单"],
        "intimacy": ["亲近", "友情温度", "默契", "亲密", "甜", "暧昧"],
    }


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


class AgentBrief(BaseModel):
    summary: str
    action_items: list[str] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)


class AgentChatBrief(BaseModel):
    answer: str
    followups: list[str] = Field(default_factory=list)
    caveats: list[str] = Field(default_factory=list)


def infer_intent(task: str) -> str:
    if is_image_generation_request(task):
        return "image_generation"
    if any(keyword in task for keyword in ["pk", "PK", "模拟", "怎么说", "怎么沟通", "如果我", "会怎样"]):
        return "pk"
    if any(keyword in task for keyword in ["频率", "次数", "多少次", "分布"]):
        return "frequency"
    if any(keyword in task for keyword in ["曲线", "趋势", "变化", "走势图", "变化图", "画图", "画张图", "图表", "可视化", "折线图", "折线", "线图", "柱状图", "柱形图", "条形图"]):
        return "trend"
    return "rag_summary"


def infer_bucket(task: str) -> str:
    if "月" in task:
        return "month"
    if "周" in task:
        return "week"
    return "day"


def latest_keyword_index(task: str, keywords: list[str]) -> int:
    return max((task.rfind(keyword) for keyword in keywords), default=-1)


def infer_chart_kind(task: str) -> str:
    line_index = latest_keyword_index(task, LINE_CHART_KEYWORDS)
    bar_index = latest_keyword_index(task, BAR_CHART_KEYWORDS)
    if bar_index > line_index:
        return "bar"
    return "line"


def has_explicit_line_chart(task: str) -> bool:
    return latest_keyword_index(task, LINE_CHART_KEYWORDS) >= latest_keyword_index(task, BAR_CHART_KEYWORDS) and latest_keyword_index(task, LINE_CHART_KEYWORDS) >= 0


def has_explicit_chart(task: str) -> bool:
    if is_image_generation_request(task):
        return False
    return (
        latest_keyword_index(task, LINE_CHART_KEYWORDS) >= 0
        or latest_keyword_index(task, BAR_CHART_KEYWORDS) >= 0
        or any(keyword in task for keyword in ["画图", "画张图", "图表", "可视化"])
    )


def infer_metric(task: str, profile: RelationshipProfile | None = None) -> tuple[str, str]:
    profile = profile or load_relationship_profile()
    for metric, (label, aliases) in metric_aliases(profile).items():
        if any(alias in task for alias in aliases):
            return metric, label
    return "sweetness_score", profile.closeness_metric_label


def infer_event_type(task: str, profile: RelationshipProfile | None = None) -> tuple[str, str]:
    for event_type, aliases in event_aliases(profile).items():
        if any(alias in task for alias in aliases):
            return event_type, aliases[0]
    return "cold", "冷淡"


def infer_event_types(task: str, profile: RelationshipProfile | None = None) -> list[str]:
    event_types = [
        event_type
        for event_type, aliases in event_aliases(profile).items()
        if any(alias in task for alias in aliases)
    ]
    return event_types or ["cold"]


def parse_time(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def bucket_key(value: str | None, bucket: str) -> str | None:
    parsed = parse_time(value)
    if parsed is None:
        return None
    if bucket == "month":
        return parsed.strftime("%Y-%m")
    if bucket == "week":
        year, week, _weekday = parsed.isocalendar()
        return f"{year}-W{week:02d}"
    return parsed.date().isoformat()


def clamp_score(value: float) -> float:
    return max(0.0, min(100.0, value))


def session_metric_value(session: dict[str, Any], metric: str) -> float | None:
    if metric in session and session.get(metric) is not None:
        return float(session[metric])
    sweetness = float(session.get("sweetness_score") or 0)
    care = float(session.get("care_score") or 0)
    coldness = float(session.get("coldness_score") or 0)
    emotion_a = float(session.get("user_a_emotion_score") or 0)
    emotion_b = float(session.get("user_b_emotion_score") or 0)
    flags = set(session.get("flags") or [])
    if metric == "dependency_proxy_score":
        return clamp_score(0.35 * sweetness + 0.35 * care + 0.20 * ((emotion_a + emotion_b) / 2) - 0.25 * coldness + 20)
    if metric == "initiative_proxy_score":
        bonus = 0
        if "future_plan" in flags:
            bonus += 18
        if "support" in flags:
            bonus += 14
        if "commitment" in flags:
            bonus += 10
        if "repair" in flags:
            bonus += 8
        return clamp_score(36 + bonus + 0.18 * (care - 50) + 0.12 * (sweetness - 50) - 0.18 * coldness)
    if metric == "support_proxy_score":
        bonus = 0
        if "support" in flags:
            bonus += 20
        if "repair" in flags:
            bonus += 8
        if "future_plan" in flags:
            bonus += 6
        if "commitment" in flags:
            bonus += 5
        return clamp_score(28 + bonus + 0.42 * care + 0.12 * sweetness + 0.08 * ((emotion_a + emotion_b) / 2) - 0.18 * coldness)
    return None


def summarize_points(points: list[dict[str, Any]]) -> dict[str, Any]:
    values = [float(point["value"]) for point in points if point.get("value") is not None]
    if not values:
        return {"count": 0}
    first = values[0]
    last = values[-1]
    return {
        "count": len(values),
        "average": round(sum(values) / len(values), 1),
        "first": round(first, 1),
        "last": round(last, 1),
        "delta": round(last - first, 1),
        "max": round(max(values), 1),
        "min": round(min(values), 1),
    }


def build_metric_chart(summary: dict[str, Any], task: str) -> dict[str, Any]:
    profile = profile_from_payload(summary)
    metric, label = infer_metric(task, profile)
    bucket = infer_bucket(task)
    chart_kind = infer_chart_kind(task)
    grouped: dict[str, list[float]] = defaultdict(list)
    session_ids: dict[str, list[int]] = defaultdict(list)
    for session in summary.get("sessions", []):
        key = bucket_key(session.get("start_time"), bucket)
        value = session_metric_value(session, metric)
        if key is None or value is None:
            continue
        grouped[key].append(float(value))
        session_ids[key].append(int(session.get("session_id")))

    points = [
        {
            "x": key,
            "value": round(sum(values) / len(values), 1),
            "session_count": len(values),
            "session_ids": session_ids[key],
        }
        for key, values in sorted(grouped.items())
    ]
    stats = summarize_points(points)
    note = None
    if metric.endswith("_proxy_score"):
        note = f"{label}目前没有独立模型输出，Agent 用{profile.closeness_metric_label}、关心、冷淡、情绪和相关 flag 做本地代理指标。"
    return {
        "kind": chart_kind,
        "title": f"{label}{'按月' if bucket == 'month' else '按周' if bucket == 'week' else '按日'}趋势",
        "metric": metric,
        "label": label,
        "bucket": bucket,
        "points": points,
        "stats": stats,
        "note": note,
    }


def build_frequency_chart(summary: dict[str, Any], task: str) -> dict[str, Any]:
    profile = profile_from_payload(summary)
    event_type, label = infer_event_type(task, profile)
    bucket = infer_bucket(task)
    chart_kind = infer_chart_kind(task)
    grouped: Counter[str] = Counter()
    session_ids: dict[str, set[int]] = defaultdict(set)
    for session in summary.get("sessions", []):
        if event_type not in set(session.get("flags") or []):
            continue
        key = bucket_key(session.get("start_time"), bucket)
        if key is None:
            continue
        grouped[key] += 1
        session_ids[key].add(int(session.get("session_id")))
    for finding in summary.get("merged_lowfreq_events") or summary.get("lowfreq_findings", []):
        if finding.get("finding_type") != event_type:
            continue
        session_id = int((finding.get("session_ids") or [finding.get("session_id")])[0])
        session = next((item for item in summary.get("sessions", []) if int(item.get("session_id")) == session_id), None)
        key = bucket_key(session.get("start_time") if session else None, bucket)
        if key is None:
            continue
        grouped[key] += 1
        session_ids[key].add(session_id)

    points = [
        {
            "x": key,
            "value": count,
            "session_count": len(session_ids[key]),
            "session_ids": sorted(session_ids[key]),
        }
        for key, count in sorted(grouped.items())
    ]
    total = sum(point["value"] for point in points)
    peak = max(points, key=lambda item: item["value"], default=None)
    return {
        "kind": chart_kind,
        "title": f"{label}{'按月' if bucket == 'month' else '按周' if bucket == 'week' else '按日'}频率",
        "event_type": event_type,
        "label": label,
        "bucket": bucket,
        "points": points,
        "stats": {
            "total": total,
            "active_periods": len(points),
            "peak_period": peak["x"] if peak else None,
            "peak_count": peak["value"] if peak else 0,
        },
    }


def build_multi_metric_chart(summary: dict[str, Any], task: str) -> dict[str, Any]:
    bucket = infer_bucket(task)
    profile = profile_from_payload(summary)
    metrics = [
        ("sweetness_score", profile.closeness_metric_label),
        ("care_score", "关心"),
        ("coldness_score", "冷淡"),
        ("user_a_emotion_score", f"{profile.participant_a_label}情绪"),
        ("user_b_emotion_score", f"{profile.participant_b_label}情绪"),
    ]
    grouped: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for session in summary.get("sessions", []):
        key = bucket_key(session.get("start_time"), bucket)
        if key is None:
            continue
        for metric, _label in metrics:
            value = session_metric_value(session, metric)
            if value is not None:
                grouped[key][metric].append(float(value))

    series = []
    for metric, label in metrics:
        points = []
        for key in sorted(grouped):
            values = grouped[key].get(metric, [])
            if values:
                points.append({"x": key, "value": round(sum(values) / len(values), 1)})
        series.append({"metric": metric, "label": label, "points": points})
    return {
        "kind": "multi_line",
        "title": f"核心指标{'按月' if bucket == 'month' else '按周' if bucket == 'week' else '按日'}对照",
        "bucket": bucket,
        "series": series,
    }


def build_event_type_distribution(summary: dict[str, Any], task: str) -> dict[str, Any]:
    bucket = infer_bucket(task)
    grouped: dict[str, Counter[str]] = defaultdict(Counter)
    for event in summary.get("merged_lowfreq_events") or summary.get("lowfreq_findings", []):
        start_time = event.get("start_time")
        if not start_time and event.get("session_ids"):
            first_session_id = int(event["session_ids"][0])
            session = next((item for item in summary.get("sessions", []) if int(item.get("session_id")) == first_session_id), None)
            start_time = session.get("start_time") if session else None
        key = bucket_key(start_time, bucket)
        if key is None:
            continue
        grouped[key][str(event.get("finding_type") or "other")] += 1
    event_types = sorted({event_type for counter in grouped.values() for event_type in counter})
    rows = [
        {"x": key, **{event_type: grouped[key].get(event_type, 0) for event_type in event_types}}
        for key in sorted(grouped)
    ]
    return {
        "kind": "stacked_bar",
        "title": f"重要事件类型{'按月' if bucket == 'month' else '按周' if bucket == 'week' else '按日'}分布",
        "bucket": bucket,
        "categories": event_types,
        "points": rows,
    }


def event_start_time(event: dict[str, Any], sessions_by_id: dict[int, dict[str, Any]]) -> str | None:
    start_time = event.get("start_time")
    if start_time:
        return str(start_time)
    session_ids = event.get("session_ids") or [event.get("session_id")]
    for session_id in session_ids:
        if session_id is None:
            continue
        session = sessions_by_id.get(int(session_id))
        if session and session.get("start_time"):
            return str(session["start_time"])
    return None


def build_event_compare_chart(summary: dict[str, Any], task: str) -> dict[str, Any]:
    bucket = infer_bucket(task)
    profile = profile_from_payload(summary)
    selected_event_types = infer_event_types(task, profile)
    aliases_by_type = event_aliases(profile)
    sessions_by_id = {int(session["session_id"]): session for session in summary.get("sessions", []) if session.get("session_id") is not None}
    grouped: dict[str, Counter[str]] = defaultdict(Counter)

    for session in summary.get("sessions", []):
        key = bucket_key(session.get("start_time"), bucket)
        if key is None:
            continue
        flags = set(session.get("flags") or [])
        for event_type in selected_event_types:
            if event_type in flags:
                grouped[key][event_type] += 1

    for event in summary.get("merged_lowfreq_events") or summary.get("lowfreq_findings", []):
        event_type = str(event.get("finding_type") or "other")
        if event_type not in selected_event_types:
            continue
        key = bucket_key(event_start_time(event, sessions_by_id), bucket)
        if key is not None:
            grouped[key][event_type] += 1

    series = []
    for event_type in selected_event_types:
        label = aliases_by_type.get(event_type, [event_type])[0]
        points = [
            {"x": key, "value": grouped[key].get(event_type, 0)}
            for key in sorted(grouped)
            if grouped[key].get(event_type, 0) > 0
        ]
        series.append({"metric": event_type, "label": label, "points": points})
    return {
        "kind": "multi_line",
        "title": f"{' / '.join(aliases_by_type.get(item, [item])[0] for item in selected_event_types)}对照",
        "bucket": bucket,
        "series": series,
    }


def build_event_timeline(summary: dict[str, Any], task: str, limit: int = 20) -> dict[str, Any]:
    events = list(summary.get("merged_lowfreq_events") or summary.get("lowfreq_findings", []))
    profile = profile_from_payload(summary)
    selected_event_types = infer_event_types(task, profile)
    aliases_by_type = event_aliases(profile)
    mentioned_alias = any(
        alias in task
        for event_type in selected_event_types
        for alias in aliases_by_type.get(event_type, [])
    )
    if mentioned_alias:
        typed = [event for event in events if event.get("finding_type") in selected_event_types]
        if typed:
            events = typed
    events.sort(key=lambda event: (parse_time(event.get("start_time")) or datetime.max, event.get("event_id", "")))
    selected = events[-limit:] if any(keyword in task for keyword in ["最近", "近期"]) else events[:limit]
    points = [
        {
            "x": event.get("start_time"),
            "title": event.get("title"),
            "summary": event.get("summary"),
            "severity": event.get("severity"),
            "finding_type": event.get("finding_type"),
            "session_ids": event.get("session_ids") or [event.get("session_id")],
        }
        for event in selected
    ]
    return {"kind": "timeline", "title": "重要事件时间线", "points": points}


def build_evidence_table(evidence: list[dict[str, Any]]) -> dict[str, Any]:
    rows = [
        {
            "session_id": item.get("session_id"),
            "chunk_type": item.get("chunk_type"),
            "score": item.get("score"),
            "start_time": item.get("start_time") or item.get("metadata", {}).get("start_time"),
            "text": str(item.get("text", ""))[:260],
        }
        for item in evidence[:8]
    ]
    return {"kind": "table", "title": "证据片段", "columns": ["session_id", "chunk_type", "score", "start_time", "text"], "rows": rows}


def build_chart_bundle(summary: dict[str, Any], task: str, evidence: list[dict[str, Any]]) -> list[dict[str, Any]]:
    charts: list[dict[str, Any]] = []
    profile = profile_from_payload(summary)
    intent = infer_intent(task)
    if intent == "image_generation":
        return []
    explicit_chart = has_explicit_chart(task)
    explicit_line = has_explicit_line_chart(task)
    wants_trend = intent == "trend" or any(keyword in task for keyword in ["走势", "变化", "变化图", "曲线", "趋势", "折线图", "折线", "线图"])
    wants_frequency = intent == "frequency" or any(keyword in task for keyword in ["频率", "次数", "多少次", "分布", "统计"])
    wants_event_review = any(keyword in task for keyword in ["事件", "时间线", "复盘", "冲突", "冷淡", "修复", "关系", "阶段"])
    mentioned_events = infer_event_types(task, profile)

    if wants_frequency:
        charts.append(build_frequency_chart(summary, task))
        if not explicit_line:
            charts.append(build_event_type_distribution(summary, task))
    if wants_trend and intent != "frequency":
        charts.append(build_metric_chart(summary, task))
        charts.append(build_multi_metric_chart(summary, task))
    if len(mentioned_events) >= 2:
        charts.append(build_event_compare_chart(summary, task))
    if (wants_event_review and not explicit_chart) or intent == "rag_summary":
        charts.append(build_event_timeline(summary, task))
        if evidence:
            charts.append(build_evidence_table(evidence))
    if explicit_line and not any(isinstance(chart, dict) and chart.get("kind") == "line" for chart in charts):
        charts.insert(0, build_metric_chart(summary, task))
    if not charts:
        charts.append(build_event_timeline(summary, task))
    deduped = []
    seen = set()
    for chart in charts:
        signature = chart_signature(chart)
        if signature in seen:
            continue
        seen.add(signature)
        deduped.append(chart)
    return deduped[:5]


def chart_signature(chart: dict[str, Any] | None) -> tuple[Any, ...] | None:
    if not chart:
        return None
    return (
        chart.get("kind"),
        chart.get("title"),
        chart.get("metric"),
        chart.get("event_type"),
        chart.get("bucket"),
    )


def summarize_evidence(evidence: list[dict[str, Any]]) -> dict[str, Any]:
    session_ids = sorted({int(item["session_id"]) for item in evidence if item.get("session_id") is not None})
    chunk_counts = Counter(str(item.get("chunk_type", "unknown")) for item in evidence)
    finding_counts = Counter(
        str(item.get("metadata", {}).get("finding_type"))
        for item in evidence
        if item.get("metadata", {}).get("finding_type")
    )
    return {
        "matched_chunks": len(evidence),
        "matched_sessions": len(session_ids),
        "session_ids": session_ids[:30],
        "chunk_counts": dict(chunk_counts),
        "finding_counts": dict(finding_counts),
    }


def build_answer(intent: str, task: str, chart: dict[str, Any] | None, evidence: list[dict[str, Any]]) -> list[str]:
    if intent == "image_generation":
        return [
            "图片请求已识别，将调用图片生成工具并把结果放在工作区。",
            f"当前可用工具：{available_tool_summary()}。",
        ]
    if intent == "trend" and chart:
        stats = chart.get("stats", {})
        answer = [
            f"{chart['title']}已生成，共 {stats.get('count', 0)} 个时间点，均值 {stats.get('average', '--')}。",
            f"首尾变化为 {stats.get('delta', '--')}，最高 {stats.get('max', '--')}，最低 {stats.get('min', '--')}。",
        ]
        if chart.get("note"):
            answer.append(chart["note"])
        return answer
    if intent == "frequency" and chart:
        stats = chart.get("stats", {})
        return [
            f"{chart['title']}已生成，总次数 {stats.get('total', 0)}，覆盖 {stats.get('active_periods', 0)} 个时间段。",
            f"峰值出现在 {stats.get('peak_period') or '--'}，该时间段计数 {stats.get('peak_count', 0)}。",
        ]
    if intent == "pk":
        return ["已把这个事件交给 PK 模式，并基于向量 RAG 命中的历史证据给出风险和沟通建议。"]
    evidence_summary = summarize_evidence(evidence)
    return [
        f"已用向量 RAG 检索这个问题，命中 {evidence_summary['matched_chunks']} 个片段、{evidence_summary['matched_sessions']} 个 session。",
        "下面列出最相关证据；需要图表时可以直接问“某某曲线”或“某某频率图”。",
    ]


def build_agent_chat_ack(local_result: dict[str, Any]) -> str:
    if local_result.get("intent") == "image_generation":
        return "图片生成好了，放工作区了。"
    charts = local_result.get("charts") if isinstance(local_result.get("charts"), list) else []
    has_timeline = any(isinstance(chart, dict) and chart.get("kind") == "timeline" for chart in charts)
    has_visual_chart = any(
        isinstance(chart, dict) and chart.get("kind") in {"line", "multi_line", "bar", "stacked_bar"}
        for chart in charts
    )
    if has_visual_chart and has_timeline:
        return "好的，图和时间线放工作区了。"
    if has_visual_chart:
        return "好的，图放工作区了。"
    if has_timeline:
        return "好的，时间线放工作区了。"
    if (local_result.get("evidence_summary") or {}).get("matched_chunks"):
        return "好的，用到的上下文放工作区了。"
    return "好的，结果放工作区了。"


def build_agent_followups(local_result: dict[str, Any]) -> list[str]:
    if local_result.get("intent") == "image_generation":
        return ["换一个风格再生成", "把提示词改成分镜脚本", "基于这张图做头像风格"]
    charts = [chart for chart in (local_result.get("charts") or []) if isinstance(chart, dict)]
    followups: list[str] = []
    for chart in charts:
        title = str(chart.get("title") or "").strip()
        kind = str(chart.get("kind") or "")
        if kind in {"line", "multi_line"} and title:
            followups.append(f"把{title}里最高和最低的阶段展开讲讲")
        elif kind == "timeline":
            followups.append("把时间线里最关键的三件事单独展开")
        elif kind == "bar" and title:
            followups.append(f"把{title}按阶段做个解释")
        if len(followups) >= 3:
            break
    if len(followups) < 3:
        evidence_summary = local_result.get("evidence_summary") or {}
        if evidence_summary.get("matched_sessions"):
            followups.append("把用到的上下文按 session 归类一下")
    if len(followups) < 3:
        has_line = any(isinstance(chart, dict) and chart.get("kind") in {"line", "multi_line"} for chart in charts)
        followups.append("把关键变化点标出来" if has_line else "换成折线图重新画一版")
    return followups[:3]


def run_local_agent(
    task: str,
    summary: dict[str, Any],
    *,
    evidence: list[dict[str, Any]] | None = None,
    pk_result: dict[str, Any] | None = None,
) -> dict[str, Any]:
    profile = profile_from_payload(summary)
    intent = infer_intent(task)
    evidence = evidence or []
    chart = None
    if intent == "trend":
        chart = build_metric_chart(summary, task)
    elif intent == "frequency":
        chart = build_frequency_chart(summary, task)
    charts = build_chart_bundle(summary, task, evidence)
    signatures = {chart_signature(item) for item in charts}
    if chart and chart_signature(chart) not in signatures:
        charts.insert(0, chart)
    result = {
        "task": task,
        "intent": intent,
        "tools_used": ["generate_image"] if intent == "image_generation" else ["summary", "vector_rag"] + (["pk_simulator"] if pk_result else []),
        "answer": build_answer(intent, task, chart, evidence),
        "chart": chart,
        "charts": charts,
        "evidence_summary": summarize_evidence(evidence),
        "evidence": evidence[:6],
        "pk": pk_result,
        "available_tools": AGENT_AVAILABLE_TOOLS,
        "unsupported_request": False,
        "safety": {
            "raw_data_access": False,
            "private_file_write": False,
            "cloud_api_used": False,
        },
    }
    if profile.relationship_type == "friends":
        result["relationship_profile"] = profile.model_dump()
    return result


def build_agent_brief_with_llm(
    *,
    task: str,
    local_result: dict[str, Any],
    provider: str | None,
    model: str | None,
    raw_output_dir: Any,
) -> AgentBrief:
    client = OpenAICompatibleClient(
        provider=provider,
        model=model,
        raw_output_dir=raw_output_dir,
        temperature=0.2,
        max_retries=2,
        timeout_seconds=45,
    )
    profile = profile_from_payload(local_result)
    compact = {
        "task": task,
        "intent": local_result.get("intent"),
        "answer": local_result.get("answer"),
        "chart_stats": (local_result.get("chart") or {}).get("stats"),
        "evidence_summary": local_result.get("evidence_summary"),
        "top_evidence": [
            {
                "session_id": item.get("session_id"),
                "chunk_type": item.get("chunk_type"),
                "text": str(item.get("text", ""))[:500],
            }
            for item in local_result.get("evidence", [])[:5]
        ],
    }
    if profile.relationship_type == "friends":
        compact["relationship_profile"] = local_result.get("relationship_profile")
    prefix = relationship_prompt_block(profile)
    persona_block = agent_context_block()
    return client.complete_json(
        system_prompt=(
            (prefix + "\n" if prefix else "")
            + (persona_block + "\n" if persona_block else "")
            + "你是一个受限本地关系分析 agent 的云端摘要器。只能基于用户任务和本地工具结果总结，"
            "不要声称读取了原始聊天，不要编造证据。输出 JSON: summary, action_items, caveats。"
        ),
        user_content=str(compact),
        response_model=AgentBrief,
        request_id="local_agent_brief",
        max_tokens=900,
    )


def build_agent_brief_with_llm_auto_fallback(
    *,
    task: str,
    local_result: dict[str, Any],
    provider: str | None,
    model: str | None,
    raw_output_dir: Any,
) -> AgentBrief:
    errors: list[str] = []
    providers: list[tuple[str | None, str | None]] = [(provider, model)]
    if (provider or "").lower() in {"auto", "autocode"}:
        providers.append(("deepseek", None))
    for attempt_provider, attempt_model in providers:
        try:
            return build_agent_brief_with_llm(
                task=task,
                local_result=local_result,
                provider=attempt_provider,
                model=attempt_model,
                raw_output_dir=raw_output_dir,
            )
        except Exception as exc:
            errors.append(f"{attempt_provider or 'default'}: {exc}")
    raise RuntimeError("Agent LLM brief failed; " + " | ".join(errors))


def latest_user_message(messages: list[dict[str, Any]]) -> str:
    for message in reversed(messages):
        if str(message.get("role") or "user") == "user" and str(message.get("content") or "").strip():
            return str(message.get("content")).strip()
    return ""


def build_agent_task_from_messages(messages: list[dict[str, Any]], explicit_task: str | None = None) -> str:
    direct_task = str(explicit_task or "").strip()
    if direct_task:
        return direct_task
    chat_turns = []
    for message in messages[-16:]:
        if not isinstance(message, dict):
            continue
        role = str(message.get("role") or "user")
        if role not in {"user", "assistant"}:
            continue
        content = str(message.get("content") or "").strip()
        if not content:
            continue
        label = "用户" if role == "user" else "Agent聊天回复"
        chat_turns.append(f"{label}: {content[:600]}")
        intermediate_context = intermediate_outputs_context(message.get("intermediate_outputs"))
        if intermediate_context:
            chat_turns.append(intermediate_context)
    if not chat_turns:
        return ""
    return "\n".join(chat_turns)


def intermediate_outputs_context(outputs: Any) -> str:
    compact = compact_intermediate_outputs(outputs)
    if not compact:
        return ""
    parts = ["Agent过程输出："]
    for item in compact[:8]:
        label = str(item.get("label") or item.get("type") or "过程输出").strip()
        content = item.get("content")
        if isinstance(content, (dict, list)):
            content_text = json.dumps(content, ensure_ascii=False)
        else:
            content_text = str(content or "")
        if content_text.strip():
            parts.append(f"- {label}: {content_text[:1200]}")
    return "\n".join(parts)


def compact_chat_history(messages: list[dict[str, Any]], limit: int = 8) -> list[dict[str, Any]]:
    compact = []
    for message in messages[-limit:]:
        role = str(message.get("role") or "user")
        if role not in {"user", "assistant"}:
            role = "user"
        item: dict[str, Any] = {"role": role, "content": str(message.get("content") or "")[:800]}
        attachments = attachment_display_items(message.get("attachments"))
        if attachments:
            item["attachments"] = attachments
        followups = message.get("followups")
        if role == "assistant" and isinstance(followups, list):
            item["followups"] = [str(followup)[:160] for followup in followups[:3] if str(followup).strip()]
        intermediate_outputs = compact_intermediate_outputs(message.get("intermediate_outputs"))
        if intermediate_outputs:
            item["intermediate_outputs"] = intermediate_outputs
        compact.append(item)
    return compact


def compact_intermediate_outputs(outputs: Any) -> list[dict[str, Any]]:
    if not isinstance(outputs, list):
        return []
    compact: list[dict[str, Any]] = []
    allowed_types = {
        "rag_queries",
        "rag_evidence_summary",
        "visual_plan",
        "image_prompt",
        "comic_plan",
        "comic_page_prompts",
        "image_generation_summary",
    }
    for output in outputs[:12]:
        if not isinstance(output, dict):
            continue
        output_type = str(output.get("type") or "").strip()
        if output_type not in allowed_types:
            continue
        item: dict[str, Any] = {"type": output_type}
        label = str(output.get("label") or "").strip()
        if label:
            item["label"] = label[:160]
        content = output.get("content")
        compact_content = _compact_intermediate_content(content)
        if compact_content in ({}, [], ""):
            continue
        item["content"] = compact_content
        compact.append(item)
    return compact


def _compact_intermediate_content(content: Any) -> Any:
    if isinstance(content, str):
        return content.strip()[:3500]
    if isinstance(content, list):
        items: list[Any] = []
        for value in content[:8]:
            compact_value = _compact_intermediate_content(value)
            if compact_value not in ({}, [], ""):
                items.append(compact_value)
        return items
    if isinstance(content, dict):
        compact: dict[str, Any] = {}
        allowed_keys = {
            "queries",
            "query_count",
            "retrieval_mode",
            "matched_chunks",
            "matched_sessions",
            "session_ids",
            "mode",
            "visual_brief",
            "scene",
            "evidence_context",
            "characters",
            "composition",
            "contrast",
            "conclusion",
            "style",
            "negative_prompt",
            "prompt",
            "page_prompts",
            "pages",
            "title",
            "page_count",
            "provider",
            "model",
            "size",
            "image_url",
            "id",
            "role",
            "identity",
            "visual",
            "model_visual_prompt",
            "page_no",
            "caption",
            "visual_goal",
            "page_instructions",
        }
        for key, value in content.items():
            key_text = str(key)
            if key_text not in allowed_keys:
                continue
            compact_value = _compact_intermediate_content(value)
            if compact_value not in ({}, [], ""):
                compact[key_text] = compact_value
        return compact
    if content is None:
        return ""
    return str(content)[:500]


def default_agent_run_dir() -> Path:
    from wechat_relationship_ai.services.object_paths import object_path

    return object_path("agent_runs", "data/derived/agent_runs")


def build_agent_chat_answer(
    *,
    task: str,
    messages: list[dict[str, Any]],
    local_result: dict[str, Any],
    provider: str | None,
    model: str | None,
    raw_output_dir: Any,
    run_id: str,
) -> AgentChatBrief:
    client = OpenAICompatibleClient(
        provider=provider,
        model=model,
        raw_output_dir=raw_output_dir,
        temperature=0.35,
        max_retries=1,
        timeout_seconds=75,
    )
    profile = profile_from_payload(local_result)
    compact = {
        "task": task,
        "chat_history": compact_chat_history(messages),
        "intent": local_result.get("intent"),
        "local_answer": local_result.get("answer"),
        "charts": [
            {
                "kind": chart.get("kind"),
                "title": chart.get("title"),
                "stats": chart.get("stats"),
                "points_count": len(chart.get("points", []) or []),
                "series_count": len(chart.get("series", []) or []),
            }
            for chart in local_result.get("charts", [])
        ],
        "evidence_summary": local_result.get("evidence_summary"),
        "top_evidence": [
            {
                "session_id": item.get("session_id"),
                "chunk_type": item.get("chunk_type"),
                "text": str(item.get("text", ""))[:520],
            }
            for item in local_result.get("evidence", [])[:6]
        ],
    }
    if profile.relationship_type == "friends":
        compact["relationship_profile"] = local_result.get("relationship_profile")
    prefix = relationship_prompt_block(profile)
    persona_block = agent_context_block()
    return client.complete_json(
        system_prompt=(
            (prefix + "\n" if prefix else "")
            + (persona_block + "\n" if persona_block else "")
            + "你是一个局域网内运行的关系分析智能体。语气自然、直接、像正常聊天助手。"
            "只能基于工具结果回答，不要编造聊天内容，不要声称读取 raw data。"
            "answer 会显示在工作区，不是聊天气泡。"
            "用户通常想要图表、时间线和少量结论解读，不要复述检索过程，不要大段粘贴证据原文。"
            "输出 JSON: answer, followups, caveats。answer 用中文自然段，可引用图表标题和少量 session 编号。"
        ),
        user_content=json.dumps(compact, ensure_ascii=False),
        response_model=AgentChatBrief,
        request_id=f"agent_chat_{run_id}",
        max_tokens=1400,
    )


def build_agent_vision_answer(
    *,
    task: str,
    messages: list[dict[str, Any]],
    attachments: list[dict[str, Any]],
    provider: str | None,
    model: str | None,
    raw_output_dir: Any,
    run_id: str,
    profile_payload: dict[str, Any] | None = None,
) -> AgentChatBrief:
    client = OpenAICompatibleClient(
        provider=provider,
        model=model,
        raw_output_dir=raw_output_dir,
        temperature=0.25,
        max_retries=1,
        timeout_seconds=90,
    )
    profile = profile_from_payload(profile_payload or {})
    compact = {
        "task": task,
        "chat_history": compact_chat_history(messages),
        "attachments": attachment_display_items(attachments),
    }
    if profile.relationship_type == "friends":
        compact["relationship_profile"] = profile_payload
    prompt_parts: list[dict[str, Any]] = [
        {
            "type": "text",
            "text": (
                "请分析用户本轮上传的图片，并结合 task/chat_history 回答。"
                "不要声称读取本地 data/ 原始聊天；图片只来自用户本轮上传。"
                "如果图片是聊天截图、表情、照片或界面截图，先说明你看到了什么，再回答用户真正的问题。"
                "输出 JSON: answer, followups, caveats。answer 用中文自然段，直接给结论。"
                "\n\n"
                + json.dumps(compact, ensure_ascii=False)
            ),
        }
    ]
    for attachment in attachments[:4]:
        data_url = str(attachment.get("data_url") or "")
        if not data_url.startswith("data:image/"):
            continue
        prompt_parts.append({"type": "image_url", "image_url": {"url": data_url}})
    if len(prompt_parts) == 1:
        raise ValueError("no readable image attachments")
    prefix = relationship_prompt_block(profile)
    persona_block = agent_context_block()
    return client.complete_json(
        system_prompt=(
            (prefix + "\n" if prefix else "")
            + (persona_block + "\n" if persona_block else "")
            + "你是一个局域网内运行的关系分析智能体，现在具备用户上传图片的视觉理解能力。"
            "只分析用户本轮上传的图片和已给出的脱敏/摘要上下文，不要编造看不到的内容。"
        ),
        user_content=prompt_parts,
        response_model=AgentChatBrief,
        request_id=f"agent_vision_{run_id}",
        max_tokens=1200,
    )


def create_agent_run(
    *,
    messages: list[dict[str, Any]],
    local_result: dict[str, Any],
    llm_brief: dict[str, Any] | None,
    run_dir: str | Path | None = None,
    run_id: str | None = None,
    source: str | None = None,
    runtime_messages: list[dict[str, Any]] | None = None,
    activity: list[dict[str, Any]] | None = None,
    final_response: dict[str, Any] | None = None,
) -> dict[str, Any]:
    run_id = "".join(char for char in (run_id or "") if char.isalnum() or char in {"_", "-"}) or uuid.uuid4().hex[:12]
    payload = {
        "run_id": run_id,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "messages": compact_chat_history(messages, limit=20),
        "local_result": local_result,
        "llm_brief": llm_brief,
    }
    if source:
        payload["source"] = source
    if runtime_messages is not None:
        payload["runtime_messages"] = runtime_messages
    if activity is not None:
        payload["activity"] = activity
    if final_response is not None:
        payload["final_response"] = final_response
    target_dir = Path(run_dir or os.environ.get("WECHAT_AI_AGENT_RUN_DIR") or default_agent_run_dir())
    path = target_dir / f"{run_id}.json"
    with file_lock(path):
        previous_payload: dict[str, Any] = {}
        if path.exists():
            try:
                previous_payload = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                previous_payload = {}
        workspace_items = _agent_workspace_items_for_run(
            previous_payload=previous_payload,
            current_payload=payload,
        )
        if workspace_items:
            payload["workspace_items"] = workspace_items
        atomic_write_json(path, payload)
    return payload


def _agent_workspace_items_for_run(
    *,
    previous_payload: dict[str, Any],
    current_payload: dict[str, Any],
) -> list[dict[str, Any]]:
    existing = previous_payload.get("workspace_items") if isinstance(previous_payload, dict) else []
    if not isinstance(existing, list):
        existing = []
    items = [item for item in existing if isinstance(item, dict)]
    current_item = _agent_workspace_item_from_payload(current_payload, sequence=len(items))
    if current_item:
        items.append(current_item)
    return items


def _agent_workspace_item_from_payload(payload: dict[str, Any], *, sequence: int) -> dict[str, Any] | None:
    final_response = payload.get("final_response") if isinstance(payload.get("final_response"), dict) else {}
    local_result = payload.get("local_result") if isinstance(payload.get("local_result"), dict) else {}
    activity = (
        payload.get("activity")
        if isinstance(payload.get("activity"), list)
        else final_response.get("activity")
        if isinstance(final_response.get("activity"), list)
        else local_result.get("activity")
        if isinstance(local_result.get("activity"), list)
        else []
    )
    artifacts = (
        final_response.get("artifacts")
        if isinstance(final_response.get("artifacts"), list)
        else local_result.get("artifacts")
        if isinstance(local_result.get("artifacts"), list)
        else []
    )
    if not (final_response or artifacts or activity):
        return None
    item_payload = dict(final_response or local_result)
    if activity and not isinstance(item_payload.get("activity"), list):
        item_payload["activity"] = activity
    if artifacts and not isinstance(item_payload.get("artifacts"), list):
        item_payload["artifacts"] = artifacts
    return {
        "id": f"{payload.get('run_id') or 'agent_run'}_{sequence + 1}",
        "run_id": payload.get("run_id"),
        "title": _agent_workspace_item_title(final_response, artifacts, sequence=sequence),
        "status": final_response.get("status") or local_result.get("status") or "completed",
        "source": payload.get("source") or final_response.get("source") or local_result.get("source"),
        "payload": item_payload,
        "created_at": payload.get("created_at"),
    }


def _agent_workspace_item_title(final_response: dict[str, Any], artifacts: list[Any], *, sequence: int) -> str:
    primary = next(
        (
            item
            for item in artifacts
            if isinstance(item, dict) and item.get("artifact_type") != "evidence_list"
        ),
        None,
    )
    if isinstance(primary, dict) and primary.get("title"):
        return str(primary["title"])
    if final_response.get("answer"):
        return f"Agent 结果 {sequence + 1}"
    return f"工作区结果 {sequence + 1}"


def safe_agent_run_id(run_id: str) -> str:
    return "".join(char for char in run_id if char.isalnum() or char in {"_", "-"})


def list_agent_runs(run_dir: str | Path | None = None, limit: int = 30) -> list[dict[str, Any]]:
    target_dir = Path(run_dir or os.environ.get("WECHAT_AI_AGENT_RUN_DIR") or default_agent_run_dir())
    if not target_dir.exists():
        return []
    records = []
    for path in sorted(target_dir.glob("*.json"), key=lambda item: item.stat().st_mtime_ns, reverse=True):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            continue
        messages = payload.get("messages") or []
        first_user = next((item for item in messages if item.get("role") == "user"), {})
        local_result = payload.get("local_result") if isinstance(payload.get("local_result"), dict) else {}
        final_response = payload.get("final_response") if isinstance(payload.get("final_response"), dict) else {}
        workspace_items = [item for item in payload.get("workspace_items") or [] if isinstance(item, dict)]
        artifacts = (
            final_response.get("artifacts")
            if isinstance(final_response.get("artifacts"), list)
            else local_result.get("artifacts")
            if isinstance(local_result.get("artifacts"), list)
            else []
        )
        if workspace_items:
            artifacts = [
                artifact
                for item in workspace_items
                for artifact in (
                    (item.get("payload") or {}).get("artifacts")
                    if isinstance((item.get("payload") or {}).get("artifacts"), list)
                    else []
                )
                if isinstance(artifact, dict)
            ]
        artifact_types = [
            str(item.get("artifact_type"))
            for item in artifacts
            if isinstance(item, dict) and item.get("artifact_type")
        ]
        activity = (
            payload.get("activity")
            if isinstance(payload.get("activity"), list)
            else final_response.get("activity")
            if isinstance(final_response.get("activity"), list)
            else local_result.get("activity")
            if isinstance(local_result.get("activity"), list)
            else []
        )
        if workspace_items:
            activity = [
                step
                for item in workspace_items
                for step in (
                    (item.get("payload") or {}).get("activity")
                    if isinstance((item.get("payload") or {}).get("activity"), list)
                    else []
                )
                if isinstance(step, dict)
            ]
        records.append(
            {
                "run_id": payload.get("run_id") or path.stem,
                "created_at": payload.get("created_at"),
                "first_user_input": str(first_user.get("content") or "")[:120],
                "task": str(first_user.get("content") or "")[:120],
                "source": payload.get("source") or ("llm" if payload.get("llm_brief") else "local"),
                "status": final_response.get("status") or local_result.get("status") or "completed",
                "artifact_count": len(artifacts),
                "artifact_types": artifact_types[:8],
                "activity_count": len(activity),
                "workspace_count": len(workspace_items) or int(bool(artifacts or activity or final_response)),
                "workspace_restorable": bool(workspace_items or artifacts or activity or final_response),
                "error": final_response.get("error") or local_result.get("error"),
            }
        )
        if len(records) >= limit:
            break
    return records


def read_agent_run(run_id: str, run_dir: str | Path | None = None) -> dict[str, Any]:
    safe_run_id = safe_agent_run_id(run_id)
    if not safe_run_id or safe_run_id != run_id:
        raise FileNotFoundError(run_id)
    target_dir = Path(run_dir or os.environ.get("WECHAT_AI_AGENT_RUN_DIR") or default_agent_run_dir())
    path = target_dir / f"{safe_run_id}.json"
    if not path.exists():
        raise FileNotFoundError(run_id)
    return json.loads(path.read_text(encoding="utf-8"))


def delete_agent_run(run_id: str, run_dir: str | Path | None = None) -> bool:
    safe_run_id = safe_agent_run_id(run_id)
    if not safe_run_id or safe_run_id != run_id:
        return False
    target_dir = Path(run_dir or os.environ.get("WECHAT_AI_AGENT_RUN_DIR") or default_agent_run_dir())
    path = target_dir / f"{safe_run_id}.json"
    with file_lock(path):
        if not path.exists():
            return False
        path.unlink()
    return True
