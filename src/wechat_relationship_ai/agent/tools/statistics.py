"""
Statistics and analysis tools for relationship data.

This module provides tools for aggregating and analyzing
relationship metrics, patterns, and behaviors.
"""

from __future__ import annotations

from typing import Any

from wechat_relationship_ai.agent.tools.base import (
    BaseTool,
    ToolParameter,
    ToolResult,
)


class StatisticsTool(BaseTool):
    """Tool for computing statistics and aggregations.

    This tool can calculate various statistics like averages, counts,
    distributions, and comparisons across the relationship data.

    Example usage by LLM:
        User: "平均甜度是多少？"
        LLM calls: compute_statistics(metric="sweetness_score", operation="average")
    """

    def __init__(self, summary: dict[str, Any]):
        """Initialize the statistics tool.

        Args:
            summary: The relationship summary data
        """
        self._summary = summary

    @property
    def name(self) -> str:
        return "compute_statistics"

    @property
    def description(self) -> str:
        return (
            "计算关系数据的统计指标。可以计算平均值、总和、最大值、"
            "最小值、标准差等。适合用于回答「平均」「总共」「最高」"
            "「分布」等统计问题。"
        )

    def get_parameters(self) -> dict[str, ToolParameter]:
        return {
            "metric": ToolParameter(
                type="string",
                description=(
                    "要统计的指标。例如：sweetness_score(甜度)、"
                    "coldness_score(冷淡度)、care_score(关心程度)、"
                    "message_count(消息数量)等"
                ),
                required=True,
            ),
            "operation": ToolParameter(
                type="string",
                description="统计操作类型",
                enum=["average", "sum", "max", "min", "count", "std"],
                required=True,
            ),
            "filter_flag": ToolParameter(
                type="string",
                description="筛选条件：只统计包含特定标签的会话（可选）",
                required=False,
            ),
        }

    async def execute(
        self,
        metric: str,
        operation: str,
        filter_flag: str | None = None,
    ) -> ToolResult:
        """Execute statistics computation.

        Args:
            metric: The metric to compute statistics for
            operation: The statistical operation (average, sum, max, min, count, std)
            filter_flag: Optional flag filter

        Returns:
            ToolResult with statistics or error
        """
        try:
            sessions = self._summary.get("sessions", [])

            # Filter by flag if specified
            if filter_flag:
                sessions = [
                    s for s in sessions
                    if filter_flag in s.get("flags", [])
                ]

            if not sessions:
                return ToolResult(
                    success=True,
                    data={
                        "metric": metric,
                        "operation": operation,
                        "value": None,
                        "count": 0,
                        "message": "没有符合条件的会话",
                    },
                    metadata={"tool": self.name},
                )

            # Extract values
            values = []
            for session in sessions:
                val = session.get(metric)
                if val is not None:
                    try:
                        values.append(float(val))
                    except (ValueError, TypeError):
                        continue

            if not values:
                return ToolResult(
                    success=False,
                    error=f"Metric '{metric}' not found or has no numeric values",
                    metadata={"tool": self.name, "metric": metric},
                )

            # Compute statistics
            if operation == "average":
                result = sum(values) / len(values)
            elif operation == "sum":
                result = sum(values)
            elif operation == "max":
                result = max(values)
            elif operation == "min":
                result = min(values)
            elif operation == "count":
                result = len(values)
            elif operation == "std":
                mean = sum(values) / len(values)
                variance = sum((x - mean) ** 2 for x in values) / len(values)
                result = variance ** 0.5
            else:
                return ToolResult(
                    success=False,
                    error=f"Unknown operation '{operation}'",
                    metadata={"tool": self.name, "operation": operation},
                )

            return ToolResult(
                success=True,
                data={
                    "metric": metric,
                    "operation": operation,
                    "value": round(result, 2),
                    "count": len(values),
                    "filter": {"flag": filter_flag} if filter_flag else None,
                },
                metadata={
                    "tool": self.name,
                    "metric": metric,
                    "operation": operation,
                },
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=f"Statistics computation failed: {type(e).__name__}: {e}",
                metadata={
                    "tool": self.name,
                    "exception": type(e).__name__,
                },
            )


class ComparisonTool(BaseTool):
    """Tool for comparing metrics across different conditions.

    This tool can compare values between time periods, between participants,
    or across different session types.

    Example usage by LLM:
        User: "最近一个月和之前相比，甜度有变化吗？"
        LLM calls: compare_metrics(metric="sweetness_score", group_by="month")
    """

    def __init__(self, summary: dict[str, Any]):
        """Initialize the comparison tool.

        Args:
            summary: The relationship summary data
        """
        self._summary = summary

    @property
    def name(self) -> str:
        return "compare_metrics"

    @property
    def description(self) -> str:
        return (
            "比较不同条件下的指标差异。可以按时间段、标签、或其他维度分组比较。"
            "适合用于回答「最近相比之前」「A和B的区别」「变化趋势」等对比问题。"
        )

    def get_parameters(self) -> dict[str, ToolParameter]:
        return {
            "metric": ToolParameter(
                type="string",
                description="要比较的指标",
                required=True,
            ),
            "group_by": ToolParameter(
                type="string",
                description="分组维度",
                enum=["month", "flag", "participant"],
                required=True,
            ),
            "flags": ToolParameter(
                type="array",
                description="要比较的标签列表（当 group_by='flag' 时使用）",
                items={"type": "string"},
                required=False,
            ),
        }

    async def execute(
        self,
        metric: str,
        group_by: str,
        flags: list[str] | None = None,
    ) -> ToolResult:
        """Execute metric comparison.

        Args:
            metric: The metric to compare
            group_by: How to group the data (month, flag, participant)
            flags: List of flags to compare (when group_by='flag')

        Returns:
            ToolResult with comparison data or error
        """
        try:
            sessions = self._summary.get("sessions", [])

            if not sessions:
                return ToolResult(
                    success=False,
                    error="No sessions available for comparison",
                    metadata={"tool": self.name},
                )

            if group_by == "month":
                # Group by month
                from collections import defaultdict
                from datetime import datetime

                groups = defaultdict(list)
                for session in sessions:
                    start_time = session.get("start_time")
                    if not start_time:
                        continue
                    try:
                        dt = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
                        month_key = dt.strftime("%Y-%m")
                        val = session.get(metric)
                        if val is not None:
                            groups[month_key].append(float(val))
                    except (ValueError, TypeError):
                        continue

                # Compute averages
                comparison = {
                    month: {
                        "average": round(sum(values) / len(values), 2),
                        "count": len(values),
                    }
                    for month, values in sorted(groups.items())
                }

            elif group_by == "flag":
                # Group by flags
                if not flags:
                    return ToolResult(
                        success=False,
                        error="flags parameter is required when group_by='flag'",
                        metadata={"tool": self.name},
                    )

                comparison = {}
                for flag in flags:
                    flagged_sessions = [
                        s for s in sessions
                        if flag in s.get("flags", [])
                    ]
                    values = [
                        float(s.get(metric))
                        for s in flagged_sessions
                        if s.get(metric) is not None
                    ]
                    if values:
                        comparison[flag] = {
                            "average": round(sum(values) / len(values), 2),
                            "count": len(values),
                        }
                    else:
                        comparison[flag] = {
                            "average": None,
                            "count": 0,
                        }

            elif group_by == "participant":
                # Compare metrics related to each participant
                comparison = {
                    "user_a": {},
                    "user_b": {},
                }

                # Try to find participant-specific metrics
                metric_a = metric.replace("user_b", "user_a")
                metric_b = metric.replace("user_a", "user_b")

                values_a = [
                    float(s.get(metric_a))
                    for s in sessions
                    if s.get(metric_a) is not None
                ]
                values_b = [
                    float(s.get(metric_b))
                    for s in sessions
                    if s.get(metric_b) is not None
                ]

                if values_a:
                    comparison["user_a"] = {
                        "average": round(sum(values_a) / len(values_a), 2),
                        "count": len(values_a),
                    }
                if values_b:
                    comparison["user_b"] = {
                        "average": round(sum(values_b) / len(values_b), 2),
                        "count": len(values_b),
                    }

            else:
                return ToolResult(
                    success=False,
                    error=f"Unknown group_by value '{group_by}'",
                    metadata={"tool": self.name},
                )

            return ToolResult(
                success=True,
                data={
                    "metric": metric,
                    "group_by": group_by,
                    "comparison": comparison,
                },
                metadata={
                    "tool": self.name,
                    "metric": metric,
                    "group_by": group_by,
                },
            )

        except Exception as e:
            return ToolResult(
                success=False,
                error=f"Comparison failed: {type(e).__name__}: {e}",
                metadata={
                    "tool": self.name,
                    "exception": type(e).__name__,
                },
            )
