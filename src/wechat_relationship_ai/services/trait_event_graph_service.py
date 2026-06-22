from __future__ import annotations

from collections import defaultdict
from math import sqrt
from typing import Any

from wechat_relationship_ai.domain.relationship_profile import profile_from_payload
from wechat_relationship_ai.services.analysis_service import (
    build_session_lookup,
    enrich_event_with_time,
    filtered_lowfreq_events,
    session_midpoint_timestamp,
)
from wechat_relationship_ai.rag.vector_rag import hashing_embedding


TRAIT_LEXICON = [
    ("焦虑", ["焦虑", "担心", "不安", "怕失去", "患得患失", "紧张"]),
    ("安全感需求", ["安全感", "确认", "保证", "在乎", "被选择", "确定性"]),
    ("依赖", ["依赖", "黏", "陪伴", "想你", "离不开", "需要你"]),
    ("独立", ["独立", "自己", "一个人", "自主", "不依赖", "自由"]),
    ("冷漠", ["冷漠", "冷淡", "不关心", "无所谓", "敷衍", "淡掉"]),
    ("边界感", ["边界", "空间", "距离", "隐私", "不想说", "别管"]),
    ("回避", ["回避", "逃避", "不回应", "沉默", "躲", "不想面对"]),
    ("主动修复", ["修复", "道歉", "哄", "解释", "补救", "和好"]),
    ("被动等待", ["等你", "看你", "随便", "你决定", "不主动", "等回应"]),
    ("控制欲", ["控制", "要求", "必须", "规矩", "限制", "按我说"]),
    ("占有欲", ["占有", "吃醋", "别人", "异性", "只属于", "不许"]),
    ("信任", ["信任", "相信", "坦诚", "放心", "透明", "不怀疑"]),
    ("怀疑", ["怀疑", "猜", "不信", "骗", "隐瞒", "秘密"]),
    ("敏感", ["敏感", "想多", "在意", "细节", "语气", "变化"]),
    ("钝感", ["钝感", "没意识", "没发现", "粗心", "忽略", "后知后觉"]),
    ("共情", ["理解", "感受", "共情", "站在", "体谅", "心疼"]),
    ("防御", ["反驳", "解释自己", "不是", "凭什么", "防御", "被指责"]),
    ("攻击性", ["攻击", "骂", "指责", "讽刺", "阴阳", "刺痛"]),
    ("委屈感", ["委屈", "不公平", "难受", "被误解", "没人懂", "受伤"]),
    ("愧疚感", ["愧疚", "对不起", "抱歉", "亏欠", "不好意思", "自责"]),
    ("内疚补偿", ["补偿", "弥补", "下次", "买", "请", "补回来"]),
    ("责任感", ["负责", "责任", "承担", "解决", "应该", "做到"]),
    ("逃避责任", ["甩锅", "不是我", "没办法", "你也", "推脱", "逃避责任"]),
    ("承诺倾向", ["承诺", "保证", "以后", "一直", "未来", "确定"]),
    ("承诺回避", ["不确定", "以后再说", "别想太远", "压力", "不保证", "随缘"]),
    ("现实优先", ["现实", "工作", "赚钱", "学习", "忙", "安排"]),
    ("浪漫需求", ["浪漫", "仪式感", "礼物", "惊喜", "约会", "纪念"]),
    ("仪式感", ["仪式感", "纪念日", "节日", "生日", "红包", "礼物"]),
    ("务实", ["实际", "实用", "解决", "效率", "省钱", "安排"]),
    ("理想化", ["理想", "完美", "期待", "应该像", "想象", "标准"]),
    ("自尊心", ["自尊", "面子", "尊严", "被看低", "丢脸", "不服"]),
    ("自卑", ["自卑", "不配", "不够好", "差", "没用", "被嫌弃"]),
    ("优越感", ["优越", "高位", "看不起", "评判", "教育", "指导"]),
    ("讨好", ["讨好", "顺着", "怕你生气", "哄你", "不敢", "迁就"]),
    ("退让", ["退让", "让步", "算了", "我改", "你说得对", "妥协"]),
    ("坚持原则", ["原则", "底线", "不能", "必须", "不接受", "坚持"]),
    ("边界模糊", ["说不清", "暧昧", "越界", "边界模糊", "没界限", "混乱"]),
    ("需要陪伴", ["陪我", "陪伴", "在身边", "见面", "一起", "陪着"]),
    ("需要空间", ["空间", "一个人待", "别逼", "冷静", "缓缓", "安静"]),
    ("情绪外露", ["哭", "崩溃", "生气", "难受", "发脾气", "爆发"]),
    ("情绪压抑", ["忍", "憋", "没说", "压着", "不表达", "藏起来"]),
    ("情绪稳定", ["稳定", "平和", "冷静", "理性", "慢慢说", "不急"]),
    ("情绪波动", ["忽冷忽热", "反复", "波动", "突然", "一会儿", "变化大"]),
    ("冷处理", ["冷处理", "不回", "已读不回", "消失", "断联", "沉默"]),
    ("热情主动", ["主动", "热情", "积极", "约", "找你", "分享"]),
    ("关系推进", ["推进", "确定关系", "见家长", "未来", "计划", "旅行"]),
    ("关系退缩", ["退缩", "不想继续", "分开", "缓一缓", "距离", "结束"]),
    ("亲密需求", ["亲密", "抱", "亲", "贴贴", "宝宝", "想见"]),
    ("疏离倾向", ["疏离", "距离", "淡", "少联系", "不见", "不想聊"]),
    ("被重视需求", ["重视", "优先", "第一", "在乎我", "被选择", "特殊"]),
    ("被理解需求", ["理解我", "你懂", "误解", "听我说", "感受", "共情"]),
    ("被尊重需求", ["尊重", "别逼", "选择", "决定", "边界", "自主"]),
    ("表达困难", ["不知道怎么说", "说不清", "表达", "讲不出来", "卡住", "不会说"]),
    ("沟通意愿", ["沟通", "聊聊", "说清楚", "解释", "复盘", "解决"]),
    ("沟通疲惫", ["累了", "不想聊", "说够了", "烦", "没力气", "疲惫"]),
    ("翻旧账", ["以前", "又", "每次", "上次", "一直", "翻旧账"]),
    ("复盘能力", ["复盘", "总结", "下次", "原因", "怎么改", "问题在哪"]),
    ("行动支持", ["接你", "送你", "帮你", "陪你", "买", "做"]),
    ("语言安抚", ["安慰", "哄", "说好听", "保证", "别难过", "乖"]),
    ("行动缺席", ["没来", "没做到", "忘了", "不陪", "没行动", "缺席"]),
    ("言行不一", ["说了没做", "答应", "没做到", "承诺", "兑现", "失约"]),
    ("可靠", ["靠谱", "准时", "做到", "稳定", "兑现", "负责"]),
    ("不稳定", ["不稳定", "变来变去", "忽然", "反复", "不确定", "摇摆"]),
    ("嫉妒", ["嫉妒", "吃醋", "别人", "异性", "前任", "比较"]),
    ("比较心", ["比较", "别人家", "比我", "不如", "更好", "差距"]),
    ("竞争心", ["赢", "输", "证明", "竞争", "不服", "较劲"]),
    ("合作感", ["一起", "我们", "配合", "商量", "共同", "解决"]),
    ("孤独感", ["孤独", "没人", "一个人", "空", "陪伴少", "孤单"]),
    ("失望", ["失望", "算了", "没期待", "心凉", "落空", "不指望"]),
    ("希望感", ["希望", "期待", "会好", "下次", "未来", "相信"]),
    ("决断", ["决定", "分手", "结束", "不回头", "确定", "切断"]),
    ("犹豫", ["犹豫", "纠结", "不知道", "再想想", "不确定", "摇摆"]),
    ("自我保护", ["保护自己", "不受伤", "退后", "边界", "防备", "谨慎"]),
    ("暴露脆弱", ["脆弱", "哭", "怕", "需要", "坦白", "软弱"]),
    ("强势", ["强势", "主导", "要求", "安排", "必须", "压迫"]),
    ("温柔", ["温柔", "耐心", "轻声", "安慰", "照顾", "体贴"]),
    ("耐心", ["耐心", "慢慢", "等", "解释", "陪", "不急"]),
    ("急迫", ["急", "马上", "立刻", "现在", "等不了", "催"]),
    ("耐受冲突", ["吵也能聊", "面对", "解决", "冲突", "承受", "继续说"]),
    ("冲突逃离", ["不吵", "走了", "挂了", "不说了", "逃", "结束对话"]),
    ("原谅倾向", ["原谅", "算了", "过去", "再给机会", "和好", "放下"]),
    ("记仇", ["记得", "过不去", "一直", "旧账", "心结", "阴影"]),
    ("计划性", ["计划", "安排", "时间", "路线", "准备", "规划"]),
    ("随性", ["随便", "看情况", "到时候", "临时", "无所谓", "随缘"]),
    ("分享欲", ["分享", "告诉你", "发给你", "看到", "想给你看", "日常"]),
    ("封闭", ["不说", "不想讲", "关起来", "沉默", "保留", "封闭"]),
    ("信号敏感", ["语气", "标点", "回复速度", "细节", "表情", "变化"]),
    ("需求直接", ["我想要", "我需要", "你要", "希望你", "直接说", "明确"]),
    ("需求试探", ["算了", "没事", "随便", "你猜", "暗示", "试探"]),
    ("公平感", ["公平", "凭什么", "也要", "互相", "平等", "对等"]),
    ("亏欠感", ["亏欠", "欠", "补偿", "对不起", "还你", "弥补"]),
    ("自我中心", ["我觉得", "按我的", "不管你", "只考虑", "自己", "我的感受"]),
    ("照顾他人", ["照顾", "考虑你", "怕你", "为你", "帮你", "替你"]),
    ("现实压力", ["压力", "钱", "工作", "家庭", "考试", "忙"]),
    ("家庭牵连", ["家里", "爸妈", "父母", "家庭", "家长", "亲戚"]),
    ("未来焦虑", ["未来怎么办", "以后", "结婚", "稳定", "长远", "担心未来"]),
    ("短期享受", ["现在开心", "当下", "玩", "开心就好", "不想以后", "享受"]),
    ("修复迟缓", ["过很久", "才道歉", "拖", "冷完", "慢慢恢复", "延迟"]),
    ("快速和好", ["马上和好", "很快", "哄好", "没事了", "缓和", "恢复"]),
    ("拉扯", ["拉扯", "反复", "靠近又远", "推开", "回来", "纠缠"]),
    ("矛盾心态", ["又想", "但又", "一边", "矛盾", "纠结", "既"]),
]

ROMANTIC_ONLY_TRAITS = {"占有欲", "浪漫需求", "仪式感", "亲密需求", "嫉妒", "未来焦虑", "短期享受", "关系推进"}
FRIEND_TRAIT_ADDITIONS = [
    ("友情边界", ["边界", "空间", "打扰", "分寸", "别管", "尊重"]),
    ("分享默契", ["分享", "懂你", "默契", "一起玩", "共同话题", "好笑"]),
    ("互相支持", ["支持", "帮你", "陪你", "鼓励", "撑你", "靠谱"]),
    ("社交距离", ["少联系", "不熟", "普通朋友", "距离", "尴尬", "淡了"]),
    ("共同兴趣", ["游戏", "学习", "工作", "电影", "音乐", "活动"]),
]

TRAIT_LABEL_ALIASES = {
    "安全感需求": "安全感",
    "主动修复": "修复",
    "被动等待": "等待",
    "内疚补偿": "补偿",
    "逃避责任": "甩锅",
    "承诺倾向": "承诺",
    "承诺回避": "回避承诺",
    "现实优先": "现实",
    "浪漫需求": "浪漫",
    "坚持原则": "原则",
    "边界模糊": "越界",
    "需要陪伴": "陪伴",
    "需要空间": "空间",
    "情绪外露": "外露",
    "情绪压抑": "压抑",
    "情绪稳定": "稳定",
    "情绪波动": "波动",
    "热情主动": "主动",
    "关系推进": "推进",
    "关系退缩": "退缩",
    "亲密需求": "亲密",
    "疏离倾向": "疏离",
    "被重视需求": "重视",
    "被理解需求": "理解",
    "被尊重需求": "尊重",
    "表达困难": "表达困难",
    "沟通意愿": "沟通",
    "沟通疲惫": "疲惫",
    "复盘能力": "复盘",
    "行动支持": "支持",
    "语言安抚": "安抚",
    "行动缺席": "缺席",
    "言行不一": "失信",
    "比较心": "比较",
    "竞争心": "竞争",
    "合作感": "合作",
    "孤独感": "孤独",
    "希望感": "希望",
    "自我保护": "保护",
    "暴露脆弱": "脆弱",
    "耐受冲突": "冲突耐受",
    "冲突逃离": "逃离",
    "原谅倾向": "原谅",
    "计划性": "计划",
    "分享欲": "分享",
    "信号敏感": "信号",
    "需求直接": "直说",
    "需求试探": "试探",
    "公平感": "公平",
    "亏欠感": "亏欠",
    "自我中心": "自我",
    "照顾他人": "照顾",
    "现实压力": "压力",
    "家庭牵连": "家庭",
    "未来焦虑": "未来焦虑",
    "短期享受": "当下",
    "修复迟缓": "修复迟缓",
    "快速和好": "快速和好",
    "矛盾心态": "矛盾",
    "友情边界": "边界",
    "分享默契": "默契",
    "互相支持": "支持",
    "社交距离": "距离",
    "共同兴趣": "兴趣",
}

SIDE_TRAIT_REMOVALS = {
    "participant_a": {
        "占有欲",
        "嫉妒",
        "浪漫需求",
        "仪式感",
        "亲密需求",
        "暴露脆弱",
        "孤独感",
        "讨好",
        "需求试探",
        "矛盾心态",
    },
    "participant_b": {
        "现实优先",
        "务实",
        "计划性",
        "复盘能力",
        "竞争心",
        "优越感",
        "坚持原则",
        "决断",
        "自我中心",
        "家庭牵连",
    },
}


def trait_lexicon_for_profile(profile: Any) -> list[tuple[str, list[str]]]:
    if getattr(profile, "relationship_type", "romantic") != "friends":
        return TRAIT_LEXICON
    filtered = [(trait, keywords) for trait, keywords in TRAIT_LEXICON if trait not in ROMANTIC_ONLY_TRAITS]
    addition_labels = {trait for trait, _keywords in FRIEND_TRAIT_ADDITIONS}
    return [*FRIEND_TRAIT_ADDITIONS, *[(trait, keywords) for trait, keywords in filtered if trait not in addition_labels]]


def trait_lexicon_for_side(profile: Any, side: str) -> list[tuple[str, list[str]]]:
    removals = SIDE_TRAIT_REMOVALS.get(side, set())
    merged: dict[str, list[str]] = {}
    for trait, keywords in trait_lexicon_for_profile(profile):
        if trait in removals:
            continue
        label = TRAIT_LABEL_ALIASES.get(trait, trait)
        merged.setdefault(label, [])
        for keyword in keywords:
            if keyword not in merged[label]:
                merged[label].append(keyword)
    return list(merged.items())


def event_blob(event: dict[str, Any], side: str | None = None) -> str:
    common_keys = ["finding_type", "title", "summary", "resolution_state", "merge_reason"]
    side_keys = {
        "participant_a": ["user_a_need", "user_a_behavior", "participant_a_need"],
        "participant_b": ["user_b_need", "user_b_behavior", "participant_b_need"],
    }.get(side, ["user_a_need", "user_b_need"])
    return " ".join(str(event.get(key) or "") for key in [*common_keys, *side_keys])


def trait_relevance(event: dict[str, Any], keywords: list[str], side: str | None = None) -> float:
    text = event_blob(event, side)
    hits = sum(1 for keyword in keywords if keyword in text)
    trait_text = " ".join(keywords)
    lexical_score = min(1.0, hits * 0.26)
    semantic_score = max(0.0, vector_cosine(hashing_embedding(text), hashing_embedding(trait_text)))
    severity = float(event.get("severity") or 0)
    multi = max(0, len(event.get("source_finding_ids", [])) - 1)
    score = min(1.0, lexical_score + semantic_score * 0.72 + severity / 360 + multi * 0.05)
    if hits <= 0 and score < 0.24:
        return 0.0
    return round(score, 3)


def vector_cosine(left: list[float], right: list[float]) -> float:
    left_norm = sqrt(sum(value * value for value in left))
    right_norm = sqrt(sum(value * value for value in right))
    if left_norm <= 0 or right_norm <= 0:
        return 0.0
    return sum(a * b for a, b in zip(left, right)) / (left_norm * right_norm)


def trait_weight(links: list[dict[str, Any]]) -> float:
    if not links:
        return 0.0
    event_count = len({str(link.get("event_id")) for link in links})
    total_relevance = sum(float(link.get("relevance") or 0) for link in links)
    max_relevance = max(float(link.get("relevance") or 0) for link in links)
    avg_severity = sum(float(link.get("event_severity") or 0) for link in links) / len(links)
    return round(min(100.0, event_count * 10 + total_relevance * 34 + max_relevance * 26 + avg_severity * 0.16), 1)


class TraitEventGraphService:
    def build_graph(self, summary: dict[str, Any], *, min_severity: float = 0.0) -> dict[str, Any]:
        profile = profile_from_payload(summary)
        session_lookup = build_session_lookup(summary)
        events = [
            enrich_event_with_time(event, session_lookup)
            for event in filtered_lowfreq_events(summary, min_severity=min_severity)
        ]
        events.sort(key=lambda item: (session_midpoint_timestamp(item) is None, session_midpoint_timestamp(item) or 0))
        event_nodes = []
        links = []
        side_nodes: dict[str, list[dict[str, Any]]] = {"participant_a": [], "participant_b": []}
        trait_links_by_event: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
        for side in ["participant_a", "participant_b"]:
            trait_lexicon = trait_lexicon_for_side(profile, side)
            trait_limit = max(1, len(trait_lexicon) // 2)
            trait_records: list[dict[str, Any]] = []
            for index, (trait, keywords) in enumerate(trait_lexicon, start=1):
                trait_id = f"{side}_{index}"
                trait_links = []
                for event in events:
                    relevance = trait_relevance(event, keywords, side)
                    if relevance >= 0.24:
                        trait_links.append(
                            {
                                "event_id": event.get("event_id"),
                                "trait_id": trait_id,
                                "side": side,
                                "relevance": relevance,
                                "event_severity": event.get("severity"),
                            }
                        )
                weight = trait_weight(trait_links)
                if weight <= 0:
                    continue
                trait_records.append(
                    {
                        "node": {
                            "trait_id": trait_id,
                            "label": trait,
                            "side": side,
                            "keywords": keywords[:4],
                            "event_count": len({str(link.get("event_id")) for link in trait_links}),
                            "weight": weight,
                        },
                        "links": trait_links,
                    }
                )
            trait_records.sort(
                key=lambda item: (
                    item["node"]["event_count"],
                    item["node"]["weight"],
                    max((float(link.get("relevance") or 0) for link in item["links"]), default=0.0),
                ),
                reverse=True,
            )
            selected_records = trait_records[:trait_limit]
            side_nodes[side] = [record["node"] for record in selected_records]
            for record in selected_records:
                for link in record["links"]:
                    trait_links_by_event[(str(link.get("event_id")), side)].append(
                        {key: value for key, value in link.items() if key != "event_severity"}
                    )

        for event in events:
            event_id = str(event.get("event_id"))
            for side in ["participant_a", "participant_b"]:
                ranked = sorted(
                    trait_links_by_event.get((event_id, side), []),
                    key=lambda item: item["relevance"],
                    reverse=True,
                )
                links.extend(ranked[:12])

        for event in events:
            event_nodes.append(
                {
                    "event_id": event.get("event_id"),
                    "title": event.get("title"),
                    "summary": event.get("summary"),
                    "finding_type": event.get("finding_type"),
                    "severity": event.get("severity"),
                    "resolution_state": event.get("resolution_state"),
                    "session_ids": event.get("session_ids", []),
                    "start_session_id": event.get("start_session_id"),
                    "end_session_id": event.get("end_session_id"),
                    "start_time": event.get("start_time"),
                    "end_time": event.get("end_time"),
                    "evidence_message_ids": event.get("evidence_message_ids", []),
                    "user_a_need": event.get("user_a_need"),
                    "user_b_need": event.get("user_b_need"),
                }
            )
        return {
            "relationship_profile": profile.model_dump(),
            "participant_a_traits": side_nodes["participant_a"],
            "participant_b_traits": side_nodes["participant_b"],
            "male_traits": side_nodes["participant_a"],
            "female_traits": side_nodes["participant_b"],
            "events": event_nodes,
            "links": links,
            "meta": {
                "trait_count_per_side": max(len(side_nodes["participant_a"]), len(side_nodes["participant_b"])),
                "participant_a_trait_count": len(side_nodes["participant_a"]),
                "participant_b_trait_count": len(side_nodes["participant_b"]),
                "source_trait_count": {
                    "participant_a": len(trait_lexicon_for_side(profile, "participant_a")),
                    "participant_b": len(trait_lexicon_for_side(profile, "participant_b")),
                },
                "min_event_severity": min_severity,
                "method": "keyword_hits + local_hashing_vector_cosine + event_weight",
                "max_traits_per_event_side": 12,
                "participant_a_label": profile.participant_a_label,
                "participant_b_label": profile.participant_b_label,
            },
        }
