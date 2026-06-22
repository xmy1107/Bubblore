"""
Agent module for tool-based LLM interactions.

This module provides a framework for building LLM agents that can
use tools via function calling (OpenAI) or tool use (Anthropic).

Components:
- BaseTool: Abstract base class for all tools
- ToolRegistry: Central registry for managing tools
- Tools: Pre-built tools for charts, search, statistics, etc.

Example:
    from wechat_relationship_ai.agent import ToolRegistry
    from wechat_relationship_ai.agent.tools.chart import LineChartTool

    # Create registry and register tools
    registry = ToolRegistry()
    registry.register(LineChartTool(summary))

    # Get OpenAI function schemas
    schemas = registry.to_openai_function_schemas()

    # Execute a tool
    result = await registry.execute("draw_line_chart",
                                    metric="sweetness_score",
                                    bucket="month")
"""

from wechat_relationship_ai.agent.tool_registry import (
    ToolRegistry,
    ToolRegistryError,
)
from wechat_relationship_ai.agent.tools.base import (
    BaseTool,
    ToolParameter,
    ToolResult,
)

__all__ = [
    "BaseTool",
    "ToolParameter",
    "ToolResult",
    "ToolRegistry",
    "ToolRegistryError",
]
