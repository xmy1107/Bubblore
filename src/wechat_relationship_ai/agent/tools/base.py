"""
Base classes for Agent tools.

This module provides the foundation for building tools that can be called by LLMs
using function calling (OpenAI) or tool use (Anthropic).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Literal

from pydantic import BaseModel, Field


class ToolParameter(BaseModel):
    """Parameter definition for a tool.

    Follows JSON Schema specification for OpenAI function calling.
    """

    type: str = Field(
        description="Parameter type: string, number, integer, boolean, object, array"
    )
    description: str = Field(
        description="Human-readable description of the parameter"
    )
    enum: list[str] | None = Field(
        default=None,
        description="Allowed values for this parameter"
    )
    items: dict[str, Any] | None = Field(
        default=None,
        description="Schema for array items (if type is array)"
    )
    properties: dict[str, Any] | None = Field(
        default=None,
        description="Schema for object properties (if type is object)"
    )
    required: bool = Field(
        default=True,
        description="Whether this parameter is required"
    )


class ToolResult(BaseModel):
    """Result of tool execution.

    Attributes:
        success: Whether the tool executed successfully
        data: The result data (can be any JSON-serializable type)
        error: Error message if execution failed
        metadata: Additional metadata about the execution
    """

    success: bool = Field(
        description="Whether the tool executed successfully"
    )
    data: Any = Field(
        default=None,
        description="The result data"
    )
    error: str | None = Field(
        default=None,
        description="Error message if execution failed"
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Additional metadata"
    )


class BaseTool(ABC):
    """Abstract base class for all Agent tools.

    Each tool must implement:
    - name: Unique identifier for the tool
    - description: Human-readable description for LLM
    - get_parameters: Parameter definitions
    - execute: The actual tool logic

    Example:
        class MyTool(BaseTool):
            @property
            def name(self) -> str:
                return "my_tool"

            @property
            def description(self) -> str:
                return "Does something useful"

            def get_parameters(self) -> dict[str, ToolParameter]:
                return {
                    "input": ToolParameter(
                        type="string",
                        description="The input value",
                        required=True
                    )
                }

            async def execute(self, input: str) -> ToolResult:
                result = do_something(input)
                return ToolResult(success=True, data=result)
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Unique tool name (snake_case, e.g., 'draw_line_chart').

        This name will be used by the LLM to call the tool.
        """
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """Human-readable description of what the tool does.

        Should be detailed enough for the LLM to understand when to use it.
        """
        pass

    @abstractmethod
    def get_parameters(self) -> dict[str, ToolParameter]:
        """Get parameter definitions for this tool.

        Returns:
            Dictionary mapping parameter names to ToolParameter definitions.
        """
        pass

    @abstractmethod
    async def execute(self, **kwargs: Any) -> ToolResult:
        """Execute the tool with given parameters.

        Args:
            **kwargs: Parameters passed from the LLM

        Returns:
            ToolResult containing success status, data, or error
        """
        pass

    def to_openai_function_schema(self) -> dict[str, Any]:
        """Convert tool definition to OpenAI function calling format.

        Returns:
            Dictionary in OpenAI function schema format
        """
        parameters = self.get_parameters()

        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": {
                        name: {
                            "type": param.type,
                            "description": param.description,
                            **({("enum" if param.type != "array" else "items"):
                                (param.enum if param.type != "array" else param.items)}
                               if (param.enum or param.items) else {}),
                            **({"properties": param.properties} if param.properties else {}),
                        }
                        for name, param in parameters.items()
                    },
                    "required": [
                        name for name, param in parameters.items()
                        if param.required
                    ],
                },
            },
        }

    def to_anthropic_tool_schema(self) -> dict[str, Any]:
        """Convert tool definition to Anthropic tool use format.

        Returns:
            Dictionary in Anthropic tool schema format
        """
        parameters = self.get_parameters()

        return {
            "name": self.name,
            "description": self.description,
            "input_schema": {
                "type": "object",
                "properties": {
                    name: {
                        "type": param.type,
                        "description": param.description,
                        **({("enum" if param.type != "array" else "items"):
                            (param.enum if param.type != "array" else param.items)}
                           if (param.enum or param.items) else {}),
                        **({"properties": param.properties} if param.properties else {}),
                    }
                    for name, param in parameters.items()
                },
                "required": [
                    name for name, param in parameters.items()
                    if param.required
                ],
            },
        }

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}(name={self.name!r})>"
