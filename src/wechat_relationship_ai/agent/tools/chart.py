"""
Chart generation tools for visualizing relationship metrics.

This module provides tools for generating line charts and bar charts
to visualize trends and patterns in the relationship data.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime
from typing import Any

from wechat_relationship_ai.agent.tools.base import (
    BaseTool,
    ToolParameter,
    ToolResult,
)
from wechat_relationship_ai.agent.local_agent import (
    build_metric_chart,
    metric_aliases,
)
from wechat_relationship_ai.domain.relationship_profile import (
    RelationshipProfile,
    profile_from_payload,
)


class LineChartTool(BaseTool):
    """Tool for generating line charts of relationship metrics over time.

    This tool can plot metrics like sweetness, coldness, care score, etc.
    over different time buckets (day, week, month).

    Example usage by LLM:
        User: "Show me the sweetness trend over the past months"
        LLM calls: draw_line_chart(metric="sweetness_score", bucket="month")
    """

    def __init__(self, summary: dict[str, Any]):
        """Initialize the line chart tool.

        Args:
            summary: The relationship summary data containing sessions
        """
        self._summary = summary
        self._profile = profile_from_payload(summary)

    @property
    def name(self) -> str:
        return "draw_line_chart"

    @property
    def description(self) -> str:
        # Get metric names from profile
        aliases = metric_aliases(self._profile)
        metric_examples = ", ".join([
            f"{alias} ({label})"
            for alias, (label, _) in list(aliases.items())[:5]
        ])

        return (
            f"绘制预置关系指标的趋势折线图。"
            f"可以按日、周或月聚合数据，展示指标随时间的变化趋势。"
            f"支持的指标包括：{metric_examples} 等。"
            f"适合用于回答关系评分的「趋势如何」「变化情况」「走势」等问题。"
            f"如果数据来自 RAG 证据或模型临时抽取的 records，应使用 draw_chart_from_records。"
        )

    def get_parameters(self) -> dict[str, ToolParameter]:
        # Get all available metrics
        aliases = metric_aliases(self._profile)
        metric_names = list(aliases.keys())

        return {
            "metric": ToolParameter(
                type="string",
                description=(
                    f"要绘制的指标名称。"
                    f"可用指标：{', '.join(metric_names[:10])}等。"
                    f"常用指标：sweetness_score({self._profile.closeness_metric_label})、"
                    f"coldness_score(冷淡度)、care_score(关心程度)、"
                    f"user_a_emotion_score({self._profile.participant_a_label}情绪)、"
                    f"user_b_emotion_score({self._profile.participant_b_label}情绪)"
                ),
                enum=None,  # Too many to enumerate, let LLM choose
                required=True,
            ),
            "bucket": ToolParameter(
                type="string",
                description="时间聚合粒度",
                enum=["day", "week", "month"],
                required=False,
            ),
        }

    async def execute(
        self,
        metric: str,
        bucket: str = "week",
    ) -> ToolResult:
        """Execute the line chart generation.

        Args:
            metric: The metric name to plot (e.g., "sweetness_score")
            bucket: Time bucket for aggregation ("day", "week", or "month")

        Returns:
            ToolResult with chart data or error
        """
        try:
            # Validate bucket
            if bucket not in ["day", "week", "month"]:
                return ToolResult(
                    success=False,
                    error=f"Invalid bucket '{bucket}'. Must be one of: day, week, month",
                    metadata={"tool": self.name, "metric": metric},
                )

            # Validate metric exists
            aliases = metric_aliases(self._profile)
            if metric not in aliases:
                available = ", ".join(list(aliases.keys())[:10])
                return ToolResult(
                    success=False,
                    error=f"Unknown metric '{metric}'. Available metrics: {available}...",
                    metadata={"tool": self.name, "metric": metric},
                )

            # Build the chart using existing logic. The legacy builder infers metric/bucket
            # from natural-language keywords, so pass the display label instead of the
            # internal metric key to avoid defaulting back to sweetness_score.
            label = aliases[metric][0]
            bucket_label = {"day": "按日", "week": "按周", "month": "按月"}[bucket]
            chart = build_metric_chart(
                self._summary,
                task=f"{label}{bucket_label}折线趋势",
            )

            if not chart:
                return ToolResult(
                    success=False,
                    error=f"Failed to generate chart for metric '{metric}'",
                    metadata={"tool": self.name, "metric": metric},
                )

            return ToolResult(
                success=True,
                data=chart,
                metadata={
                    "tool": self.name,
                    "metric": metric,
                    "bucket": bucket,
                    "chart_type": "line",
                    "points_count": len(chart.get("points", [])),
                },
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=f"Chart generation failed: {type(e).__name__}: {e}",
                metadata={
                    "tool": self.name,
                    "metric": metric,
                    "exception": type(e).__name__,
                },
            )


class BarChartTool(BaseTool):
    """Tool for generating bar charts showing frequency or distribution.

    This tool can show frequency of keywords, flags, or other categorical data.

    Example usage by LLM:
        User: "How often do they talk about money?"
        LLM calls: draw_bar_chart(category="money")
    """

    def __init__(self, summary: dict[str, Any]):
        """Initialize the bar chart tool.

        Args:
            summary: The relationship summary data
        """
        self._summary = summary
        self._profile = profile_from_payload(summary)

    @property
    def name(self) -> str:
        return "draw_bar_chart"

    @property
    def description(self) -> str:
        return (
            "绘制基于已分析 session flag/事件类型的频率柱状图。"
            "适合用于回答预置关系事件的「出现频率」「分布情况」「统计」等问题。"
            "例如：某个话题出现多少次、某种情绪的占比等。"
            "如果数据来自 RAG 证据或模型临时抽取的 records，应使用 draw_chart_from_records。"
        )

    def get_parameters(self) -> dict[str, ToolParameter]:
        return {
            "category": ToolParameter(
                type="string",
                description=(
                    "要统计的类别。可以是关键词（如「钱」「旅行」）、"
                    "标签（如「冲突」「道歉」）、或其他分类维度。"
                ),
                required=True,
            ),
            "bucket": ToolParameter(
                type="string",
                description="时间聚合粒度（可选）",
                enum=["day", "week", "month"],
                required=False,
            ),
        }

    async def execute(
        self,
        category: str,
        bucket: str = "month",
    ) -> ToolResult:
        """Execute the bar chart generation.

        Args:
            category: The category to count (keyword, flag, etc.)
            bucket: Time bucket for aggregation

        Returns:
            ToolResult with chart data or error
        """
        try:
            # Use build_frequency_chart from local_agent
            from wechat_relationship_ai.agent.local_agent import build_frequency_chart

            chart = build_frequency_chart(
                self._summary,
                task=f"{category}频率统计",
            )

            if not chart:
                return ToolResult(
                    success=False,
                    error=f"Failed to generate frequency chart for '{category}'",
                    metadata={"tool": self.name, "category": category},
                )

            return ToolResult(
                success=True,
                data=chart,
                metadata={
                    "tool": self.name,
                    "category": category,
                    "bucket": bucket,
                    "chart_type": "bar",
                },
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=f"Bar chart generation failed: {type(e).__name__}: {e}",
                metadata={
                    "tool": self.name,
                    "category": category,
                    "exception": type(e).__name__,
                },
            )


class RecordsChartTool(BaseTool):
    """Build a chart artifact from model-extracted structured records."""

    @property
    def name(self) -> str:
        return "draw_chart_from_records"

    @property
    def description(self) -> str:
        return (
            "从结构化 records 生成通用图表 artifact。"
            "适合模型已经从用户输入、图片或 RAG 证据中抽出字段后，用这些临时数据画折线图、柱状图或时间趋势图。"
            "例如转账金额、红包金额、争吵次数、道歉次数、主动联系次数等非预置指标。"
            "records 里不要放私密聊天原文；只放可计算字段和 evidence_refs。"
        )

    def get_parameters(self) -> dict[str, ToolParameter]:
        return {
            "records": ToolParameter(
                type="array",
                description=(
                    "结构化记录列表。每条记录是对象，至少包含 x_field 和 y_field 对应字段。"
                    "示例：[{\"date\":\"2026-01-01\",\"amount\":520,\"evidence_refs\":[\"chunk:1\"]}]。"
                    "不要包含原始聊天全文。"
                ),
                items={"type": "object"},
                required=True,
            ),
            "x_field": ToolParameter(
                type="string",
                description="作为横轴的字段名，例如 date、time、month、sender。",
                required=True,
            ),
            "y_field": ToolParameter(
                type="string",
                description="作为纵轴数值的字段名；count 聚合时可省略或传任意字段。",
                required=False,
            ),
            "title": ToolParameter(
                type="string",
                description="图表标题。",
                required=False,
            ),
            "kind": ToolParameter(
                type="string",
                description="图表类型。",
                enum=["line", "bar"],
                required=False,
            ),
            "aggregation": ToolParameter(
                type="string",
                description="同一横轴分组下的聚合方式。",
                enum=["sum", "count", "average", "max", "min"],
                required=False,
            ),
            "bucket": ToolParameter(
                type="string",
                description="当 x_field 是日期/时间时的聚合粒度。",
                enum=["raw", "day", "week", "month"],
                required=False,
            ),
            "series_field": ToolParameter(
                type="string",
                description="可选。按此字段拆成多条折线/多组柱，例如 direction 或 sender。",
                required=False,
            ),
            "value_label": ToolParameter(
                type="string",
                description="纵轴显示名，例如 金额、次数。",
                required=False,
            ),
        }

    async def execute(
        self,
        records: list[dict[str, Any]],
        x_field: str,
        y_field: str = "value",
        title: str = "自定义图表",
        kind: str = "line",
        aggregation: str = "sum",
        bucket: str = "raw",
        series_field: str = "",
        value_label: str = "",
        **_: Any,
    ) -> ToolResult:
        try:
            normalized = self._normalize_records(records)
            if not normalized:
                return ToolResult(success=False, error="records must be a non-empty list", metadata={"tool": self.name})
            if kind not in {"line", "bar"}:
                kind = "line"
            if aggregation not in {"sum", "count", "average", "max", "min"}:
                aggregation = "sum"
            if bucket not in {"raw", "day", "week", "month"}:
                bucket = "raw"
            x_field = str(x_field or "").strip()
            y_field = str(y_field or "value").strip()
            series_field = str(series_field or "").strip()
            if not x_field:
                return ToolResult(success=False, error="x_field is required", metadata={"tool": self.name})

            chart = (
                self._build_series_chart(
                    normalized,
                    x_field=x_field,
                    y_field=y_field,
                    series_field=series_field,
                    title=title,
                    kind=kind,
                    aggregation=aggregation,
                    bucket=bucket,
                    value_label=value_label,
                )
                if series_field
                else self._build_single_chart(
                    normalized,
                    x_field=x_field,
                    y_field=y_field,
                    title=title,
                    kind=kind,
                    aggregation=aggregation,
                    bucket=bucket,
                    value_label=value_label,
                )
            )
            return ToolResult(
                success=True,
                data=chart,
                metadata={
                    "tool": self.name,
                    "record_count": len(normalized),
                    "point_count": len(chart.get("points") or []),
                    "series_count": len(chart.get("series") or []),
                    "aggregation": aggregation,
                    "bucket": bucket,
                },
            )
        except Exception as exc:
            return ToolResult(
                success=False,
                error=f"Records chart generation failed: {type(exc).__name__}: {exc}",
                metadata={"tool": self.name, "exception": type(exc).__name__},
            )

    def _normalize_records(self, records: Any) -> list[dict[str, Any]]:
        if not isinstance(records, list):
            return []
        normalized: list[dict[str, Any]] = []
        for record in records[:500]:
            if not isinstance(record, dict):
                continue
            normalized.append(
                {
                    key: value
                    for key, value in record.items()
                    if key not in {"text", "raw_text", "message", "messages", "chat_text", "private_text"}
                }
            )
        return normalized

    def _build_single_chart(
        self,
        records: list[dict[str, Any]],
        *,
        x_field: str,
        y_field: str,
        title: str,
        kind: str,
        aggregation: str,
        bucket: str,
        value_label: str,
    ) -> dict[str, Any]:
        grouped: dict[str, list[float]] = defaultdict(list)
        refs: dict[str, list[str]] = defaultdict(list)
        for record in records:
            key = self._x_key(record.get(x_field), bucket=bucket)
            if key is None:
                continue
            value = 1.0 if aggregation == "count" else self._number(record.get(y_field))
            if value is None:
                continue
            grouped[key].append(value)
            refs[key].extend(self._refs(record))

        points = [
            {
                "x": key,
                "value": self._aggregate(values, aggregation),
                "record_count": len(values),
                "evidence_refs": self._dedupe_strings(refs[key])[:12],
            }
            for key, values in sorted(grouped.items())
        ]
        return {
            "kind": kind,
            "title": str(title or "自定义图表")[:120],
            "metric": y_field,
            "label": value_label or y_field,
            "bucket": bucket,
            "aggregation": aggregation,
            "points": points,
            "stats": self._stats(points),
            "source": "model_extracted_records",
        }

    def _build_series_chart(
        self,
        records: list[dict[str, Any]],
        *,
        x_field: str,
        y_field: str,
        series_field: str,
        title: str,
        kind: str,
        aggregation: str,
        bucket: str,
        value_label: str,
    ) -> dict[str, Any]:
        grouped: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
        for record in records:
            key = self._x_key(record.get(x_field), bucket=bucket)
            if key is None:
                continue
            series_key = str(record.get(series_field) or "未分组")[:80]
            value = 1.0 if aggregation == "count" else self._number(record.get(y_field))
            if value is None:
                continue
            grouped[series_key][key].append(value)

        series = []
        for series_key in sorted(grouped):
            points = [
                {"x": key, "value": self._aggregate(values, aggregation), "record_count": len(values)}
                for key, values in sorted(grouped[series_key].items())
            ]
            series.append({"metric": series_key, "label": series_key, "points": points})
        return {
            "kind": "multi_line" if kind == "line" else "bar",
            "title": str(title or "自定义图表")[:120],
            "metric": y_field,
            "label": value_label or y_field,
            "bucket": bucket,
            "aggregation": aggregation,
            "series_field": series_field,
            "series": series,
            "source": "model_extracted_records",
        }

    def _x_key(self, value: Any, *, bucket: str) -> str | None:
        text = str(value or "").strip()
        if not text:
            return None
        if bucket == "raw":
            return text[:80]
        parsed = self._parse_datetime(text)
        if parsed is None:
            return text[:80]
        if bucket == "month":
            return parsed.strftime("%Y-%m")
        if bucket == "week":
            year, week, _weekday = parsed.isocalendar()
            return f"{year}-W{week:02d}"
        return parsed.date().isoformat()

    def _parse_datetime(self, value: str) -> datetime | None:
        text = value.strip().replace("Z", "+00:00")
        for candidate in (text, text[:10], text.replace("/", "-")[:10]):
            try:
                return datetime.fromisoformat(candidate)
            except ValueError:
                continue
        return None

    def _number(self, value: Any) -> float | None:
        if isinstance(value, (int, float)):
            return float(value)
        text = str(value or "").strip()
        if not text:
            return None
        cleaned = text.replace(",", "").replace("￥", "").replace("¥", "").replace("元", "").strip()
        try:
            return float(cleaned)
        except ValueError:
            return None

    def _aggregate(self, values: list[float], aggregation: str) -> float:
        if not values:
            return 0.0
        if aggregation == "count":
            return float(len(values))
        if aggregation == "average":
            return round(sum(values) / len(values), 2)
        if aggregation == "max":
            return round(max(values), 2)
        if aggregation == "min":
            return round(min(values), 2)
        return round(sum(values), 2)

    def _stats(self, points: list[dict[str, Any]]) -> dict[str, Any]:
        values = [float(point["value"]) for point in points if point.get("value") is not None]
        if not values:
            return {"count": 0}
        return {
            "count": len(values),
            "total": round(sum(values), 2),
            "average": round(sum(values) / len(values), 2),
            "max": round(max(values), 2),
            "min": round(min(values), 2),
        }

    def _refs(self, record: dict[str, Any]) -> list[str]:
        refs = record.get("evidence_refs") or record.get("refs") or record.get("message_ids") or []
        if isinstance(refs, str):
            return [refs]
        if isinstance(refs, list):
            return [str(item) for item in refs if str(item).strip()]
        return []

    def _dedupe_strings(self, values: list[str]) -> list[str]:
        deduped: list[str] = []
        seen: set[str] = set()
        for value in values:
            if value in seen:
                continue
            seen.add(value)
            deduped.append(value)
        return deduped
