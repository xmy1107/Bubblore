"""
Tool registry for managing and executing Agent tools.

This module provides a central registry for all available tools,
handles tool discovery, validation, and execution.
"""

from __future__ import annotations

import asyncio
from typing import Any, Literal

from wechat_relationship_ai.agent.tools.base import BaseTool, ToolResult


class ToolRegistryError(Exception):
    """Raised when tool registration or execution fails."""


class ToolRegistry:
    """Central registry for Agent tools.

    The registry manages all available tools, validates them,
    and provides a unified interface for tool execution.

    Example:
        registry = ToolRegistry()
        registry.register(MyTool())
        registry.register(AnotherTool())

        # Get all tools as OpenAI function schemas
        schemas = registry.to_openai_function_schemas()

        # Execute a tool
        result = await registry.execute("my_tool", param1="value")
    """

    def __init__(self) -> None:
        """Initialize an empty tool registry."""
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        """Register a tool in the registry.

        Args:
            tool: The tool instance to register

        Raises:
            ToolRegistryError: If a tool with the same name already exists
            ToolRegistryError: If the tool is invalid
        """
        if not isinstance(tool, BaseTool):
            raise ToolRegistryError(
                f"Tool must be an instance of BaseTool, got {type(tool)}"
            )

        if tool.name in self._tools:
            raise ToolRegistryError(
                f"Tool '{tool.name}' is already registered"
            )

        # Validate tool definition
        try:
            tool.get_parameters()
            tool.to_openai_function_schema()
        except Exception as e:
            raise ToolRegistryError(
                f"Invalid tool '{tool.name}': {e}"
            ) from e

        self._tools[tool.name] = tool

    def unregister(self, name: str) -> None:
        """Unregister a tool from the registry.

        Args:
            name: The tool name to unregister

        Raises:
            ToolRegistryError: If the tool is not found
        """
        if name not in self._tools:
            raise ToolRegistryError(f"Tool '{name}' not found")

        del self._tools[name]

    def get(self, name: str) -> BaseTool | None:
        """Get a tool by name.

        Args:
            name: The tool name

        Returns:
            The tool instance, or None if not found
        """
        return self._tools.get(name)

    def has(self, name: str) -> bool:
        """Check if a tool is registered.

        Args:
            name: The tool name

        Returns:
            True if the tool exists, False otherwise
        """
        return name in self._tools

    def list_tools(self) -> list[BaseTool]:
        """Get all registered tools.

        Returns:
            List of tool instances
        """
        return list(self._tools.values())

    def list_tool_names(self) -> list[str]:
        """Get all registered tool names.

        Returns:
            List of tool names
        """
        return list(self._tools.keys())

    def to_openai_function_schemas(self) -> list[dict[str, Any]]:
        """Convert all tools to OpenAI function calling format.

        Returns:
            List of OpenAI function schemas
        """
        return [tool.to_openai_function_schema() for tool in self._tools.values()]

    def to_anthropic_tool_schemas(self) -> list[dict[str, Any]]:
        """Convert all tools to Anthropic tool use format.

        Returns:
            List of Anthropic tool schemas
        """
        return [tool.to_anthropic_tool_schema() for tool in self._tools.values()]

    async def execute(self, name: str, **kwargs: Any) -> ToolResult:
        """Execute a tool by name.

        Args:
            name: The tool name
            **kwargs: Parameters to pass to the tool

        Returns:
            ToolResult containing execution result

        Raises:
            ToolRegistryError: If the tool is not found
        """
        tool = self.get(name)
        if not tool:
            return ToolResult(
                success=False,
                error=f"Tool '{name}' not found. Available tools: {', '.join(self.list_tool_names())}",
                metadata={"tool": name},
            )

        try:
            result = await tool.execute(**kwargs)
            return result
        except Exception as e:
            return ToolResult(
                success=False,
                error=f"Tool execution failed: {type(e).__name__}: {e}",
                metadata={"tool": name, "exception": type(e).__name__},
            )

    async def execute_multiple(
        self,
        calls: list[dict[str, Any]],
        *,
        parallel: bool = True,
    ) -> list[ToolResult]:
        """Execute multiple tools.

        Args:
            calls: List of tool calls, each with 'name' and 'parameters'
            parallel: Whether to execute tools in parallel (default: True)

        Returns:
            List of ToolResult objects

        Example:
            results = await registry.execute_multiple([
                {"name": "tool1", "parameters": {"param": "value"}},
                {"name": "tool2", "parameters": {"param": "value"}},
            ])
        """
        if parallel:
            # Execute all tools concurrently
            tasks = [
                self.execute(call["name"], **call.get("parameters", {}))
                for call in calls
            ]
            return await asyncio.gather(*tasks, return_exceptions=False)
        else:
            # Execute tools sequentially
            results = []
            for call in calls:
                result = await self.execute(
                    call["name"],
                    **call.get("parameters", {})
                )
                results.append(result)
            return results

    def get_tool_description_summary(self) -> str:
        """Get a human-readable summary of all tools.

        Useful for system prompts to inform the LLM about available tools.

        Returns:
            Formatted string describing all tools
        """
        if not self._tools:
            return "No tools available."

        lines = ["Available tools:"]
        for tool in self._tools.values():
            params = tool.get_parameters()
            param_str = ", ".join([
                f"{name}: {param.type}"
                for name, param in params.items()
            ])
            lines.append(f"- {tool.name}({param_str}): {tool.description}")

        return "\n".join(lines)

    def __len__(self) -> int:
        """Get the number of registered tools."""
        return len(self._tools)

    def __contains__(self, name: str) -> bool:
        """Check if a tool is registered using 'in' operator."""
        return name in self._tools

    def __repr__(self) -> str:
        tool_names = ", ".join(self._tools.keys())
        return f"<ToolRegistry({len(self._tools)} tools: {tool_names})>"
