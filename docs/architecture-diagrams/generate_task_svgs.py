from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape


WIDTH = 1600
HEIGHT = 1000
OUT_DIR = Path(__file__).resolve().parent

BG = "#07111f"
PANEL = "#0d1c2d"
PANEL_2 = "#10263a"
PANEL_3 = "#0a1726"
LINE = "#28435c"
TEXT = "#eef7ff"
MUTED = "#9fb3c8"
FAINT = "#6e8399"
BLUE = "#55c7f7"
GREEN = "#5ee2a0"
AMBER = "#f6c65b"
PINK = "#ff6f91"
PURPLE = "#b79cff"
TEAL = "#2dd4bf"
RED = "#ff8a80"


def h(value: object) -> str:
    return escape(str(value), {'"': "&quot;"})


def is_wide(ch: str) -> bool:
    return ord(ch) > 127


def wrap_text(text: str, max_units: float) -> list[str]:
    lines: list[str] = []
    current = ""
    width = 0.0
    for ch in text:
        ch_width = 1.0 if is_wide(ch) else 0.56
        if current and width + ch_width > max_units:
            lines.append(current.rstrip())
            current = ch.lstrip()
            width = ch_width
        else:
            current += ch
            width += ch_width
    if current:
        lines.append(current.rstrip())
    return lines


def text_units(value: str) -> float:
    return sum(1.0 if is_wide(ch) else 0.56 for ch in value)


def text(
    x: int,
    y: int,
    value: str,
    *,
    size: int = 18,
    fill: str = TEXT,
    weight: int = 520,
    anchor: str = "start",
    opacity: float | None = None,
) -> str:
    opacity_attr = f' opacity="{opacity}"' if opacity is not None else ""
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
        f'fill="{fill}" text-anchor="{anchor}"{opacity_attr}>{h(value)}</text>'
    )


def multiline(
    x: int,
    y: int,
    values: str | list[str],
    *,
    size: int = 16,
    fill: str = MUTED,
    weight: int = 500,
    max_units: float = 34,
    line_gap: int | None = None,
) -> str:
    line_gap = line_gap or int(size * 1.45)
    raw_lines = [values] if isinstance(values, str) else values
    parts: list[str] = []
    cursor = y
    for raw in raw_lines:
        for line in wrap_text(raw, max_units):
            parts.append(text(x, cursor, line, size=size, fill=fill, weight=weight))
            cursor += line_gap
    return "\n".join(parts)


def rect(
    x: int,
    y: int,
    w: int,
    height: int,
    *,
    fill: str = PANEL,
    stroke: str = LINE,
    rx: int = 10,
    sw: float = 1.4,
    opacity: float | None = None,
    extra: str = "",
) -> str:
    opacity_attr = f' opacity="{opacity}"' if opacity is not None else ""
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{height}" rx="{rx}" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{opacity_attr}{extra}/>'
    )


def line(
    x1: int,
    y1: int,
    x2: int,
    y2: int,
    *,
    color: str = BLUE,
    width: float = 2.4,
    arrow: str = "arrow-blue",
    dashed: bool = False,
    opacity: float = 1.0,
) -> str:
    dash = ' stroke-dasharray="8 8"' if dashed else ""
    marker = f' marker-end="url(#{arrow})"' if arrow else ""
    return (
        f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" '
        f'stroke-width="{width}" opacity="{opacity}"{dash}{marker}/>'
    )


def path(
    d: str,
    *,
    color: str = BLUE,
    width: float = 2.4,
    arrow: str = "arrow-blue",
    dashed: bool = False,
    opacity: float = 1.0,
    fill: str = "none",
) -> str:
    dash = ' stroke-dasharray="8 8"' if dashed else ""
    marker = f' marker-end="url(#{arrow})"' if arrow else ""
    return (
        f'<path d="{d}" fill="{fill}" stroke="{color}" stroke-width="{width}" '
        f'opacity="{opacity}"{dash}{marker}/>'
    )


def pill(
    x: int,
    y: int,
    w: int,
    height: int,
    label: str,
    *,
    fill: str = PANEL_2,
    stroke: str = BLUE,
    text_fill: str = TEXT,
    size: int = 15,
    weight: int = 700,
) -> str:
    return "\n".join(
        [
            rect(x, y, w, height, fill=fill, stroke=stroke, rx=height // 2, sw=1.4),
            text(x + w // 2, y + height // 2 + 6, label, size=size, fill=text_fill, weight=weight, anchor="middle"),
        ]
    )


def node(
    x: int,
    y: int,
    w: int,
    height: int,
    title: str,
    body: str | list[str] = "",
    *,
    accent: str = BLUE,
    fill: str = PANEL,
    title_size: int = 19,
    body_size: int = 14,
    body_units: float | None = None,
    badge: str | None = None,
) -> str:
    body_units = body_units or max(18, (w - 40) / 8)
    parts = [
        rect(x, y, w, height, fill=fill, stroke=accent, rx=10, sw=1.7, extra=' filter="url(#soft-shadow)"'),
        f'<rect x="{x}" y="{y}" width="7" height="{height}" rx="4" fill="{accent}"/>',
    ]
    if badge:
        parts.append(pill(x + w - 58, y + 14, 36, 24, badge, fill="#07111f", stroke=accent, size=12))
    parts.append(text(x + 24, y + 34, title, size=title_size, fill=TEXT, weight=780))
    if body:
        parts.append(
            multiline(
                x + 24,
                y + 61,
                body,
                size=body_size,
                fill=MUTED,
                weight=500,
                max_units=body_units,
                line_gap=body_size + 7,
            )
        )
    return "\n".join(parts)


def note(x: int, y: int, w: int, height: int, title: str, lines_: list[str], *, accent: str = AMBER) -> str:
    parts = [
        rect(x, y, w, height, fill="#0b1828", stroke=accent, rx=10, sw=1.2, opacity=0.96),
        text(x + 18, y + 30, title, size=17, fill=accent, weight=780),
    ]
    cursor = y + 58
    for item in lines_:
        parts.append(f'<circle cx="{x + 22}" cy="{cursor - 5}" r="3.6" fill="{accent}"/>')
        units = (w - 72) / 8
        parts.append(multiline(x + 36, cursor, item, size=14, fill=MUTED, max_units=units, line_gap=20))
        cursor += max(24, len(wrap_text(item, units)) * 20 + 8)
    return "\n".join(parts)


def folder(x: int, y: int, w: int, height: int, title: str, lines_: list[str], *, accent: str = BLUE) -> str:
    tab_w = min(142, max(82, len(title) * 13))
    parts = [
        f'<path d="M{x} {y + 18} Q{x} {y + 8} {x + 10} {y + 8} H{x + tab_w} '
        f'L{x + tab_w + 18} {y + 30} H{x + w - 10} Q{x + w} {y + 30} {x + w} {y + 40} '
        f'V{y + height - 10} Q{x + w} {y + height} {x + w - 10} {y + height} '
        f'H{x + 10} Q{x} {y + height} {x} {y + height - 10} Z" '
        f'fill="{PANEL}" stroke="{accent}" stroke-width="1.6" filter="url(#soft-shadow)"/>',
        text(x + 22, y + 56, title, size=18, fill=TEXT, weight=780),
        multiline(x + 22, y + 86, lines_, size=14, fill=MUTED, max_units=(w - 44) / 8, line_gap=20),
    ]
    return "\n".join(parts)


def header(index: str, title_value: str, subtitle: str, accent: str) -> str:
    subtitle_x = max(430, min(720, int(70 + text_units(title_value) * 34 + 58)))
    subtitle_units = max(46, (1510 - subtitle_x) / 8)
    return "\n".join(
        [
            rect(42, 30, 1516, 104, fill="#091827", stroke="#243b53", rx=14, sw=1.2),
            text(70, 72, f"ARCHITECTURE MAP {index}", size=17, fill=accent, weight=820),
            text(70, 112, title_value, size=34, fill=TEXT, weight=840),
            multiline(subtitle_x, 88, subtitle, size=17, fill=MUTED, max_units=subtitle_units, line_gap=25),
        ]
    )


def frame(title_value: str, subtitle: str, index: str, accent: str, body: str) -> str:
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-labelledby="title desc">
  <title id="title">{h(index + " " + title_value)}</title>
  <desc id="desc">{h(subtitle)}</desc>
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#071625"/>
      <stop offset="1" stop-color="#040b14"/>
    </linearGradient>
    <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">
      <path d="M 40 0 L 0 0 0 40" fill="none" stroke="#163047" stroke-width="0.7" opacity="0.42"/>
    </pattern>
    <filter id="soft-shadow" x="-10%" y="-10%" width="120%" height="120%">
      <feDropShadow dx="0" dy="10" stdDeviation="10" flood-color="#01050a" flood-opacity="0.28"/>
    </filter>
    <marker id="arrow-blue" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="8" markerHeight="8" orient="auto">
      <path d="M 0 0 L 10 5 L 0 10 z" fill="{BLUE}"/>
    </marker>
    <marker id="arrow-green" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="8" markerHeight="8" orient="auto">
      <path d="M 0 0 L 10 5 L 0 10 z" fill="{GREEN}"/>
    </marker>
    <marker id="arrow-amber" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="8" markerHeight="8" orient="auto">
      <path d="M 0 0 L 10 5 L 0 10 z" fill="{AMBER}"/>
    </marker>
    <marker id="arrow-pink" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="8" markerHeight="8" orient="auto">
      <path d="M 0 0 L 10 5 L 0 10 z" fill="{PINK}"/>
    </marker>
    <marker id="arrow-purple" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="8" markerHeight="8" orient="auto">
      <path d="M 0 0 L 10 5 L 0 10 z" fill="{PURPLE}"/>
    </marker>
    <style>
      text {{ font-family: Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC', 'Microsoft YaHei', sans-serif; letter-spacing: 0; }}
      .mono {{ font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', monospace; }}
    </style>
  </defs>
  <rect width="{WIDTH}" height="{HEIGHT}" fill="url(#bg)"/>
  <rect width="{WIDTH}" height="{HEIGHT}" fill="url(#grid)" opacity="0.45"/>
  {header(index, title_value, subtitle, accent)}
  {body}
</svg>
'''


def render_user_flow() -> str:
    steps = [
        ("1", "导入对象", ["配置页填写对象信息", "粘贴 data.json", "可选语音转写"]),
        ("2", "配置边界", ["关系分支 romantic/friends", "脱敏词表和展示名", "文本/图片模型配置"]),
        ("3", "运行流水线", ["点击运行全部", "或逐步运行 12 个步骤", "失败后从失败步重跑"]),
        ("4", "确认完成", ["状态点全部 completed", "summary 和 RAG 索引存在", "当前对象已激活"]),
        ("5", "进入功能页", ["总览/搜索/性格特质", "PK 和 Agent", "漫画/海报/头像生成"]),
    ]
    parts: list[str] = []
    x0 = 70
    y = 190
    w = 268
    gap = 38
    for idx, title_, body in steps:
        x = x0 + (int(idx) - 1) * (w + gap)
        parts.append(node(x, y, w, 210, title_, body, accent=[BLUE, PURPLE, AMBER, GREEN, PINK][int(idx) - 1], badge=idx, body_units=22))
        if idx != "5":
            parts.append(line(x + w + 8, y + 104, x + w + gap - 8, y + 104, color=BLUE, arrow="arrow-blue"))

    parts.extend(
        [
            text(70, 468, "为什么必须先配置对象", size=24, weight=820, fill=TEXT),
            node(70, 500, 330, 164, "对象决定所有路径", ["source/private/derived 都挂在同一对象下", "总览、搜索、PK、Agent 只读当前对象"], accent=BLUE),
            node(430, 500, 330, 164, "对象决定语义", ["关系分支先写入 relationship_profile.json", "朋友关系下亲密度不使用浪漫甜度语义"], accent=PURPLE),
            node(790, 500, 330, 164, "对象决定隐私", ["private/redaction_lexicon.json 先准备", "云分析从 sessions_redacted.json 开始"], accent=AMBER),
            node(1150, 500, 330, 164, "对象决定结果", ["summary/search/vector index 都是对象级产物", "切对象后页面和 run 记录跟随切换"], accent=GREEN),
            text(70, 735, "按钮什么时候点", size=24, weight=820, fill=TEXT),
            rect(70, 768, 1460, 128, fill=PANEL_3, stroke="#28445e", rx=12),
            pill(100, 805, 184, 42, "没有对象", stroke=RED, fill="#201724", text_fill=RED),
            line(296, 826, 404, 826, color=RED, arrow="arrow-pink"),
            pill(420, 805, 206, 42, "点：创建/导入对象", stroke=BLUE, fill="#092033"),
            line(638, 826, 746, 826, color=BLUE),
            pill(762, 805, 218, 42, "点：运行全部流水线", stroke=AMBER, fill="#2a2415", text_fill=AMBER),
            line(992, 826, 1100, 826, color=AMBER, arrow="arrow-amber"),
            pill(1116, 805, 180, 42, "completed", stroke=GREEN, fill="#10251f", text_fill=GREEN),
            line(1308, 826, 1378, 826, color=GREEN, arrow="arrow-green"),
            pill(1394, 805, 108, 42, "看结果", stroke=PINK, fill="#271523", text_fill=PINK),
            multiline(100, 874, "如果只缺图片 Provider，文字分析、搜索和 PK 仍可用；漫画/海报/头像会显示图片配置错误。", size=15, fill=MUTED, max_units=116),
        ]
    )
    return frame("用户使用流程图", "从导入对象到运行流水线，再到总览、搜索、PK、Agent 和漫画/图片生成。", "01", BLUE, "\n".join(parts))


def render_data_lifecycle() -> str:
    parts: list[str] = [
        rect(62, 172, 1476, 684, fill="#071423", stroke="#27435f", rx=14),
        text(90, 218, "当前对象目录内的产物链路", size=24, weight=830),
    ]
    boxes = [
        (90, 270, 230, 142, "source", ["data.json", "voice_transcriptions.jsonl", "原始导入，只在本地读取"], BLUE),
        (370, 270, 250, 142, "derived/raw", ["messages.jsonl", "sessions.json", "会话切分与媒体引用"], PURPLE),
        (670, 270, 250, 142, "redacted", ["messages_redacted.jsonl", "sessions_redacted.json", "云分析输入边界"], AMBER),
        (970, 270, 250, 142, "analysis", ["fast_session_results.jsonl", "lowfreq_results.jsonl", "merged_lowfreq_events.json"], PINK),
        (1270, 270, 230, 142, "serving artifacts", ["analysis_summary.json", "search_index.json", "vector_index.jsonl"], GREEN),
    ]
    for i, (x, y, w, hh, title_, body, accent) in enumerate(boxes):
        parts.append(folder(x, y, w, hh, title_, body, accent=accent))
        if i < len(boxes) - 1:
            parts.append(line(x + w + 16, y + 78, boxes[i + 1][0] - 16, y + 78, color=accent, arrow=["arrow-blue", "arrow-purple", "arrow-amber", "arrow-pink"][i]))

    parts.extend(
        [
            path("M795 430 C795 500 700 510 700 574", color=AMBER, arrow="arrow-amber"),
            node(540, 572, 320, 118, "sessions_redacted.json 是云边界", ["fast / lowfreq / PK / Agent 文字证据只能使用脱敏会话。"], accent=AMBER, fill="#211b12", body_units=33),
            path("M1390 430 C1390 510 1260 520 1260 594", color=GREEN, arrow="arrow-green"),
            node(1110, 592, 330, 120, "API/front-end", ["/api/summary, /api/sessions", "/api/search, /api/vector-rag/query", "web/legacy 页面只读当前对象产物"], accent=GREEN, body_units=34),
            node(90, 570, 340, 142, "对象切换排障", ["检查 /api/system/status path_info", "summary、sessions、RAG 必须来自同一对象", "调试 WECHAT_AI_*_PATH 会绕过对象选择"], accent=BLUE, body_units=34),
            text(90, 790, "重建规则", size=22, weight=820),
            multiline(90, 824, "上游 source/messages/sessions 变化后，下游 redacted、analysis、summary、search_index、vector_index 都需要同步重建；否则会出现页面空、session_id 错位或对象切换后仍看到旧结果。", size=16, fill=MUTED, max_units=128),
        ]
    )
    return frame("数据生命周期图", "`data/objects/<对象ID>/source` 到 `derived`、脱敏、分析、索引、API 和前端的完整链路。", "02", GREEN, "\n".join(parts))


def render_privacy_boundary() -> str:
    parts: list[str] = [
        rect(70, 176, 450, 680, fill="#20151d", stroke=RED, rx=14, sw=1.6),
        rect(575, 176, 390, 680, fill="#1e1a11", stroke=AMBER, rx=14, sw=1.6),
        rect(1020, 176, 510, 680, fill="#0a1e2f", stroke=BLUE, rx=14, sw=1.6),
        text(100, 220, "永远本地", size=25, fill=RED, weight=850),
        text(605, 220, "本地脱敏边界", size=25, fill=AMBER, weight=850),
        text(1050, 220, "允许外呼的脱敏能力", size=25, fill=BLUE, weight=850),
        node(105, 270, 360, 128, "原始 source", ["source/data.json", "source/voice_transcriptions.jsonl", "原始媒体文件"], accent=RED, fill="#291923", body_units=35),
        node(105, 430, 360, 128, "private", ["redaction_lexicon.json", "redaction_map.json", "本地显示映射，不上传"], accent=RED, fill="#291923", body_units=35),
        node(105, 590, 360, 128, "本地密钥和配置", [".env", "config/agent/models.json", "API Key 不进前端"], accent=RED, fill="#291923", body_units=35),
        node(610, 285, 320, 122, "privacy/redact.py", ["用词表和规则替换敏感值", "生成 messages/sessions redacted"], accent=AMBER, fill="#28210f", body_units=33),
        node(610, 455, 320, 138, "云分析唯一聊天输入", ["derived/sessions_redacted.json", "derived/messages_redacted.jsonl", "脱敏占位符可进入提示词"], accent=AMBER, fill="#28210f", body_units=33),
        node(1055, 255, 410, 132, "文本 Provider", ["fast / lowfreq / PK / Agent 文字回答", "只接收脱敏 session、summary、证据片段"], accent=BLUE, body_units=43),
        node(1055, 430, 410, 132, "RAG / embedding", ["search_index 和 vector_index 基于脱敏数据", "远端 embedding 也只看脱敏文本"], accent=GREEN, body_units=43),
        node(1055, 605, 410, 132, "图片 Provider", ["漫画、插画、海报、头像、表情包", "默认不发送原始媒体；失败返回可读边界"], accent=PINK, body_units=43),
        line(465, 334, 610, 334, color=RED, arrow="arrow-amber"),
        line(465, 494, 610, 494, color=RED, arrow="arrow-amber"),
        line(930, 512, 1055, 320, color=AMBER, arrow="arrow-blue"),
        line(930, 512, 1055, 496, color=AMBER, arrow="arrow-green"),
        line(930, 512, 1055, 670, color=AMBER, arrow="arrow-pink"),
            note(575, 742, 390, 92, "检查点", ["审计命令不打印原始聊天；llm_raw_* 抽查脱敏占位符；private 目录和 .env 保持 Git 忽略。"], accent=AMBER),
    ]
    return frame("隐私边界图", "明确哪些文件永远本地，哪些脱敏后才允许进入文本模型、RAG 或图片生成。", "03", AMBER, "\n".join(parts))


def render_object_workspace() -> str:
    parts: list[str] = [
        rect(76, 172, 560, 706, fill=PANEL_3, stroke="#29465f", rx=14),
        text(108, 218, "对象工作区", size=25, weight=850),
        folder(116, 260, 460, 128, "data/objects/<对象ID>/source", ["data.json", "voice_transcriptions.jsonl"], accent=BLUE),
        folder(116, 426, 460, 128, "data/objects/<对象ID>/private", ["redaction_lexicon.json", "redaction_map.json"], accent=RED),
        folder(116, 592, 460, 190, "data/objects/<对象ID>/derived", ["relationship_profile.json", "messages/sessions + redacted", "analysis/rag/pk_sessions/agent_runs", "agent_artifacts/generated_images"], accent=GREEN),
        rect(690, 172, 840, 706, fill=PANEL_3, stroke="#29465f", rx=14),
        text(722, 218, "当前对象选择顺序", size=25, weight=850),
        node(730, 270, 330, 130, "1. 环境变量优先", ["WECHAT_AI_ACTIVE_OBJECT_ID", "适合调试或命令行指定"], accent=PURPLE, badge="1"),
        node(730, 450, 330, 130, "2. current_object.json", ["data/objects/current_object.json", "配置页激活对象时写入"], accent=BLUE, badge="2"),
        node(730, 630, 330, 130, "3. 没有当前对象", ["API 状态页提示缺对象或缺派生产物", "页面显示空状态"], accent=AMBER, badge="3"),
        node(1130, 334, 320, 166, "ObjectPaths", ["source_dir / private_dir / derived_dir", "summary / sessions / rag / runs", "所有 services 和 stores 共用"], accent=GREEN, body_units=34),
        node(1130, 566, 320, 166, "切对象实际切了什么", ["API 读写路径", "PK/Agent run 输出", "RAG 和图片产物目录", "缓存需要清理"], accent=PINK, body_units=34),
        line(1060, 335, 1130, 400, color=PURPLE, arrow="arrow-green"),
        line(1060, 515, 1130, 400, color=BLUE, arrow="arrow-green"),
        line(1290, 500, 1290, 566, color=GREEN, arrow="arrow-pink"),
        note(690, 785, 760, 78, "维护规则", ["常规运行避免写死 WECHAT_AI_*_PATH 平铺覆盖项，保持所有服务跟随 active object。"], accent=AMBER),
    ]
    return frame("对象工作区结构图", "解释 `source/`、`private/`、`derived/`、`current_object.json` 和 `.env` 如何共同决定当前对象。", "04", PURPLE, "\n".join(parts))


def render_agent_routing() -> str:
    branches = [
        (90, 520, "趋势图", "draw_line_chart", ["/api/metrics/timeseries", "summary relationship_metrics"], BLUE),
        (330, 520, "频率统计", "compute_statistics / draw_bar_chart", ["summary flags", "/api/findings"], GREEN),
        (570, 520, "证据问答", "search_chat_history", ["/api/vector-rag/query", "脱敏 evidence"], PURPLE),
        (810, 520, "PK 模拟", "run_pk_simulation", ["/api/pk/start|round", "pk_sessions"], AMBER),
        (1050, 520, "漫画/图片", "generate_image / comic", ["image_provider", "generated_images"], PINK),
        (1290, 520, "普通文字", "text response", ["text_provider", "SOUL.md / USER.md"], TEAL),
    ]
    parts: list[str] = [
        node(600, 190, 400, 116, "用户一句话", ["例：画一张我们冷淡期的漫画", "例：最近冷淡趋势怎么样？"], accent=BLUE, body_units=44),
        line(800, 306, 800, 365, color=BLUE),
        node(570, 365, 460, 116, "AgentService / Runtime", ["解析意图、选择工具、收集证据、落盘 agent_runs", "工具异常转成可读 ToolResult"], accent=GREEN, body_units=50),
    ]
    for x, y, title_, tool, body, accent in branches:
        parts.append(path(f"M800 481 C800 505 {x + 100} 500 {x + 100} 520", color=accent, arrow={BLUE:"arrow-blue", GREEN:"arrow-green", PURPLE:"arrow-purple", AMBER:"arrow-amber", PINK:"arrow-pink", TEAL:"arrow-green"}[accent]))
        parts.append(node(x, y, 210, 178, title_, [tool, *body], accent=accent, body_units=22))
    parts.extend(
        [
            rect(90, 760, 1410, 96, fill=PANEL_3, stroke="#29465f", rx=12),
            text(122, 800, "关键区别", size=21, weight=830),
            multiline(122, 832, "数据图表和统计走本地 summary/timeseries；证据问答走 RAG；PK 走 PK service；漫画、海报、头像和表情包必须走 image_provider，不能误判为柱状图。", size=16, fill=MUTED, max_units=124),
        ]
    )
    return frame("Agent 工具路由图", "用户问一句话后，Agent 如何路由到趋势、统计、RAG、PK、图片生成或普通文字回答。", "05", PINK, "\n".join(parts))


def render_model_providers() -> str:
    parts: list[str] = [
        node(110, 190, 450, 128, "配置来源", [".env / 环境变量", "配置页写入 config/agent/models.json", "API Key 只保存在本地"], accent=PURPLE, body_units=46),
        line(560, 254, 690, 254, color=PURPLE, arrow="arrow-purple"),
        node(690, 184, 300, 140, "model_selection(scope)", ["scope=text", "scope=image", "embedding_model 单独配置"], accent=BLUE, body_units=32),
        line(840, 324, 430, 410, color=BLUE, arrow="arrow-blue"),
        line(840, 324, 1170, 410, color=PINK, arrow="arrow-pink"),
        line(840, 324, 800, 738, color=GREEN, arrow="arrow-green"),
        rect(80, 400, 600, 300, fill="#091f31", stroke=BLUE, rx=14),
        text(120, 448, "文本 Provider", size=26, fill=BLUE, weight=850),
        node(120, 488, 220, 136, "高频/低频分析", ["analyze_fast", "analyze_lowfreq", "merge_lowfreq_events"], accent=BLUE, body_units=24),
        node(380, 488, 220, 136, "交互文字", ["PK", "Agent 文字回答", "Personality Agent"], accent=TEAL, body_units=24),
        multiline(120, 660, "文本模型可用只能说明文字链路可调用，不代表图片模型、余额、下载或图片接口也可用。", size=15, fill=MUTED, max_units=58),
        rect(920, 400, 600, 300, fill="#241421", stroke=PINK, rx=14),
        text(960, 448, "图片 Provider", size=26, fill=PINK, weight=850),
        node(960, 488, 220, 136, "单图生成", ["generate_image", "海报/头像/表情包", "视觉概念图"], accent=PINK, fill="#2b1727", body_units=24),
        node(1220, 488, 220, 136, "多页产物", ["relationship comic book", "slide deck", "agent_artifacts"], accent=AMBER, fill="#2b1f10", body_units=24),
        multiline(960, 660, ["图片失败要返回 Provider、模型名、Key、余额、超时、下载失败等检查项。", "不要让 /api/agent/chat 冒泡 500。"], size=15, fill=MUTED, max_units=54),
        node(580, 756, 440, 112, "Embedding / RAG", ["WECHAT_AI_EMBEDDING_MODEL，默认 hashing", "vector_index 基于脱敏 messages/sessions/summary"], accent=GREEN, body_units=48),
    ]
    return frame("文本模型 vs 图片模型调用图", "高频/低频/PK/Agent 文字回答走 text_provider；漫画/海报/头像/图片走 image_provider。", "06", BLUE, "\n".join(parts))


def api_row(y: int, page: str, api: str, note_text: str, accent: str) -> str:
    return "\n".join(
        [
            rect(90, y, 300, 70, fill=PANEL, stroke=accent, rx=8),
            text(112, y + 30, page, size=19, weight=790, fill=TEXT),
            multiline(112, y + 54, note_text, size=13, fill=FAINT, max_units=31, line_gap=17),
            rect(430, y, 1040, 70, fill=PANEL_3, stroke="#29465f", rx=8),
            multiline(458, y + 30, api, size=16, fill=MUTED, max_units=112, line_gap=21),
            line(390, y + 35, 430, y + 35, color=accent, arrow={BLUE:"arrow-blue", GREEN:"arrow-green", PURPLE:"arrow-purple", AMBER:"arrow-amber", PINK:"arrow-pink"}.get(accent, "arrow-blue")),
        ]
    )


def render_frontend_api_map() -> str:
    rows = [
        ("总览", "/api/summary, /api/sessions, /api/findings, /api/metrics/timeseries", "允许页面超过一屏", BLUE),
        ("性格特质", "/api/trait-event-graph", "UI 名称；内部 data-page=map", PURPLE),
        ("搜索", "/api/search, /api/vector-rag/query", "UI 名称；内部 data-page=query", GREEN),
        ("PK", "/api/pk/start, /api/pk/start-events, /api/pk/round, /api/pk/round-events, /api/pk/sessions", "单屏内滚动", AMBER),
        ("Agent", "/api/agent/chat, /api/agent/chat-events, /api/agent/runs, /api/agent/images/{filename}, /api/agent/artifacts/*", "单屏内滚动", PINK),
        ("配置对象", "/api/objects, /api/objects/active, /api/objects/{id}/activate, /api/objects/{id}/pipeline/*, /api/agent/config", "单屏内展示", TEAL),
    ]
    parts = [
        rect(62, 170, 1476, 720, fill=PANEL_3, stroke="#29465f", rx=14),
        text(90, 218, "web/legacy 页面到 FastAPI 端点", size=25, weight=850),
        pill(1160, 188, 310, 42, "默认入口：/ 和 /legacy", stroke=BLUE, fill="#092033"),
    ]
    y = 270
    for page, api, note_text, accent in rows:
        parts.append(api_row(y, page, api, note_text, accent))
        y += 88
    parts.append(
        note(
            90,
            800,
            1380,
            78,
            "前端硬规则",
            ["默认不要改 web/src；配置、搜索、PK、Agent 页面不能超过一个视口高度，通过内部容器滚动承载溢出。"],
            accent=AMBER,
        )
    )
    return frame("前端页面与 API 映射图", "`web/legacy` 主界面每个页面对应哪些 API，以及哪些内部路由标识不能被 UI 改名破坏。", "07", BLUE, "\n".join(parts))


def render_code_layers() -> str:
    layers = [
        ("web/legacy", "暗色调无构建主前端；只做交互、展示、错误状态", BLUE),
        ("api_routes", "FastAPI 路由；参数校验、HTTP 错误、响应封装", PURPLE),
        ("services", "业务编排；对象、Agent、PK、RAG、媒体、图片生成", GREEN),
        ("stores", "JSON/JSONL/run/artifact 读写和缓存边界", AMBER),
        ("domain + feature modules", "domain/schemas；analysis、rag、pk、agent、privacy、ingestion", TEAL),
        ("data/objects + providers", "当前对象目录、本地配置、text/image/embedding Provider", PINK),
    ]
    parts = [rect(170, 170, 1260, 730, fill=PANEL_3, stroke="#29465f", rx=14)]
    y = 205
    for idx, (title_, body, accent) in enumerate(layers, start=1):
        parts.append(node(250, y, 1100, 76, title_, body, accent=accent, body_units=110, badge=str(idx)))
        if idx < len(layers):
            parts.append(line(800, y + 76, 800, y + 96, color=accent, arrow={BLUE:"arrow-blue", PURPLE:"arrow-purple", GREEN:"arrow-green", AMBER:"arrow-amber", TEAL:"arrow-green", PINK:"arrow-pink"}[accent]))
        y += 96
    parts.extend(
        [
            path("M250 246 C120 300 120 570 250 770", color=BLUE, arrow="arrow-blue", dashed=True, opacity=0.7),
            text(82, 508, "请求进入", size=17, fill=BLUE, weight=780),
            path("M1350 770 C1480 570 1480 300 1350 246", color=GREEN, arrow="arrow-green", dashed=True, opacity=0.7),
            text(1408, 508, "结果返回", size=17, fill=GREEN, weight=780),
            note(250, 810, 1100, 74, "分层约束", ["路由层不要直接拼 data/objects 路径；stores 不调用 LLM；LLM 不读 private 映射；新增功能优先复用 object_paths。"], accent=AMBER),
        ]
    )
    return frame("代码模块分层图", "请求从哪里进、业务逻辑在哪里、文件读写在哪里，以及隐私边界应停在哪一层。", "08", GREEN, "\n".join(parts))


def render_pipeline_state_machine() -> str:
    steps = [
        ("1", "profile", "写关系分支", PURPLE),
        ("2", "preprocess", "source -> messages/sessions", BLUE),
        ("3", "redact", "生成 redacted", AMBER),
        ("4", "analyze_fast", "--resume 文本模型", PINK),
        ("5", "audit_fast", "不打印原文", GREEN),
        ("6", "select_lowfreq", "筛候选", TEAL),
        ("7", "analyze_lowfreq", "--resume 文本模型", PINK),
        ("8", "audit_lowfreq", "不打印原文", GREEN),
        ("9", "build_summary", "聚合摘要", BLUE),
        ("10", "merge_events", "跨 session 合并", PURPLE),
        ("11", "search_index", "关键词索引", GREEN),
        ("12", "vector_index", "向量索引", AMBER),
    ]
    parts = [
        rect(60, 170, 1480, 700, fill=PANEL_3, stroke="#29465f", rx=14),
        text(90, 214, "对象构建 12 步", size=25, weight=850),
    ]
    positions: list[tuple[int, int]] = []
    for row in range(2):
        for col in range(6):
            idx = row * 6 + col
            x = 90 + col * 240
            y = 270 + row * 230
            positions.append((x, y))
            no, title_, detail, accent = steps[idx]
            parts.append(node(x, y, 200, 116, f"{no}. {title_}", detail, accent=accent, body_units=22))
            if col < 5:
                parts.append(line(x + 200, y + 58, x + 238, y + 58, color=accent, arrow={PURPLE:"arrow-purple", BLUE:"arrow-blue", AMBER:"arrow-amber", PINK:"arrow-pink", GREEN:"arrow-green", TEAL:"arrow-green"}[accent]))
    parts.append(path("M1370 386 C1465 422 1465 478 1370 506", color=BLUE, arrow="arrow-blue"))
    parts.extend(
        [
            rect(90, 740, 560, 92, fill="#101e2e", stroke="#29465f", rx=10),
            text(118, 776, "状态机", size=19, weight=820),
            pill(210, 752, 90, 34, "pending", stroke=FAINT, fill="#0b1725", size=13),
            line(304, 769, 350, 769, color=FAINT),
            pill(360, 752, 88, 34, "queued", stroke=BLUE, fill="#092033", size=13),
            line(452, 769, 498, 769, color=BLUE),
            pill(508, 752, 92, 34, "running", stroke=AMBER, fill="#2a2415", text_fill=AMBER, size=13),
            line(602, 769, 650, 769, color=AMBER, arrow="arrow-amber"),
            pill(660, 752, 116, 34, "completed", stroke=GREEN, fill="#10251f", text_fill=GREEN, size=13),
            path("M554 790 C554 830 430 830 430 792", color=RED, arrow="arrow-pink", dashed=True),
            pill(370, 806, 112, 34, "failed", stroke=RED, fill="#291923", text_fill=RED, size=13),
            note(720, 740, 760, 92, "运行规则", ["run-all 从第一个未完成步骤继续；analyze_fast 和 analyze_lowfreq 支持 --resume；--skip-llm 会停在 redact 后。"], accent=AMBER),
        ]
    )
    return frame("流水线状态机图", "展示对象构建 12 步、依赖顺序、可 resume 步骤，以及失败后如何重跑。", "09", AMBER, "\n".join(parts))


def render_deployment_runtime() -> str:
    parts: list[str] = [
        node(110, 220, 300, 132, "浏览器", ["访问 http://127.0.0.1:8000", "可信局域网访问主机 IP:8000"], accent=BLUE, body_units=32),
        node(610, 205, 380, 162, "FastAPI 服务", ["uv run uvicorn wechat_relationship_ai.api:app", "本机：--host 127.0.0.1", "局域网：--host 0.0.0.0"], accent=GREEN, body_units=42),
        node(1180, 220, 300, 132, "外部 Provider", ["text_provider", "image_provider", "可选 embedding provider"], accent=PINK, body_units=32),
        line(410, 286, 610, 286, color=BLUE),
        line(990, 286, 1180, 286, color=PINK, arrow="arrow-pink"),
        node(190, 520, 300, 150, "本地配置", [".env", "config/agent/models.json", "API Key 不提交"], accent=PURPLE, body_units=32),
        node(650, 500, 300, 190, "本地对象数据", ["data/objects/current_object.json", "data/objects/<对象ID>/source", "private", "derived"], accent=AMBER, body_units=32),
        node(1110, 520, 300, 150, "运行产物", ["pk_sessions", "agent_runs", "agent_artifacts", "generated_images"], accent=TEAL, body_units=32),
        path("M800 367 C800 430 800 450 800 500", color=GREEN, arrow="arrow-amber"),
        line(490, 595, 650, 595, color=PURPLE, arrow="arrow-amber"),
        line(950, 595, 1110, 595, color=AMBER, arrow="arrow-green"),
        rect(80, 780, 1440, 88, fill=PANEL_3, stroke="#29465f", rx=12),
        text(112, 818, "启动前检查", size=21, weight=830),
        multiline(112, 850, "uv sync；需要 /refactor 时才 npm run frontend:build；/health 返回 ok；/api/system/status 能看到当前对象、文件路径和 Provider 状态。不要把局域网服务暴露到公网。", size=16, fill=MUTED, max_units=126),
    ]
    return frame("部署/运行图", "本机模式、局域网模式、浏览器访问、API Key/.env、本地数据目录和外部 Provider 的运行关系。", "10", TEAL, "\n".join(parts))


RENDERERS = {
    "01-user-flow.svg": render_user_flow,
    "02-data-lifecycle.svg": render_data_lifecycle,
    "03-privacy-boundary.svg": render_privacy_boundary,
    "04-object-workspace.svg": render_object_workspace,
    "05-agent-routing.svg": render_agent_routing,
    "06-model-providers.svg": render_model_providers,
    "07-frontend-api-map.svg": render_frontend_api_map,
    "08-code-layers.svg": render_code_layers,
    "09-pipeline-state-machine.svg": render_pipeline_state_machine,
    "10-deployment-runtime.svg": render_deployment_runtime,
}


def main() -> None:
    for file_name, renderer in RENDERERS.items():
        (OUT_DIR / file_name).write_text(renderer(), encoding="utf-8")


if __name__ == "__main__":
    main()
