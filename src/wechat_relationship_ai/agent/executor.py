"""
Agent execution runtime with tool calling support.

This module provides the AgentExecutor which orchestrates the
LLM <-> Tool calling loop for multi-step agent interactions.
"""

from __future__ import annotations

import json
import time
import asyncio
from typing import Any, AsyncIterator, Literal

from pydantic import BaseModel, Field

from wechat_relationship_ai.agent.tool_registry import ToolRegistry
from wechat_relationship_ai.agent.tools.base import ToolResult
from wechat_relationship_ai.infrastructure.llm_client import OpenAICompatibleClient


class AgentMessage(BaseModel):
    """Message emitted during agent execution (for streaming).

    Attributes:
        type: Message type (text, tool_call, tool_result, error, thinking)
        content: Message content (varies by type)
        timestamp: Unix timestamp when message was created
        metadata: Additional metadata about the message
    """

    type: Literal["text", "tool_call", "tool_result", "error", "thinking"]
    content: str | dict[str, Any]
    timestamp: float = Field(default_factory=time.time)
    metadata: dict[str, Any] = Field(default_factory=dict)


class AgentExecutor:
    """Executor for running agents with tool calling.

    The executor manages the LLM <-> Tool calling loop:
    1. Send user query to LLM with available tools
    2. LLM decides whether to call tools or respond
    3. If tools called, execute them and send results back to LLM
    4. Repeat until LLM provides final answer or max iterations reached

    Example:
        executor = AgentExecutor(
            llm_client=client,
            tool_registry=registry,
            max_iterations=10
        )

        async for message in executor.run("画一个甜度趋势图", context):
            if message.type == "text":
                print(f"Agent: {message.content}")
            elif message.type == "tool_call":
                print(f"Calling tool: {message.content['tool']}")
            elif message.type == "tool_result":
                print(f"Tool result: {message.content['result']}")
    """

    def __init__(
        self,
        llm_client: OpenAICompatibleClient,
        tool_registry: ToolRegistry,
        *,
        max_iterations: int = 10,
        max_tool_calls: int = 8,
        max_images_per_run: int = 1,
        system_prompt_template: str | None = None,
    ):
        """Initialize the agent executor.

        Args:
            llm_client: LLM client for making API calls
            tool_registry: Registry containing available tools
            max_iterations: Maximum number of LLM <-> Tool iterations
            system_prompt_template: Optional custom system prompt
        """
        self.client = llm_client
        self.registry = tool_registry
        self.max_iterations = max_iterations
        self.max_tool_calls = max(0, int(max_tool_calls))
        self.max_images_per_run = max(0, int(max_images_per_run))
        self.system_prompt_template = system_prompt_template or self._default_system_prompt()

    def _default_system_prompt(self) -> str:
        """Generate default system prompt with available tools."""
        return """你是一个关系分析 Agent，可以调用工具来完成任务。

根据用户目标和工具描述自主选择工具；如果不需要工具，可以直接回答。只基于当前上下文、用户本轮输入和工具返回结果回答，不要声称读取未提供的原始数据。

{tools_description}

当前上下文：
{context_info}
"""

    def _build_system_prompt(self, context: dict[str, Any]) -> str:
        """Build system prompt with context information.

        Args:
            context: Context data (summary, profile, etc.)

        Returns:
            Formatted system prompt
        """
        tools_desc = self.registry.get_tool_description_summary()
        from wechat_relationship_ai.agent.config_files import agent_context_block

        # Extract context info
        session_count = len(context.get("sessions", []))
        participant_a = context.get("profile", {}).get("participant_a_label", "用户 A")
        participant_b = context.get("profile", {}).get("participant_b_label", "用户 B")

        context_info = f"""- 会话总数: {session_count}
- 分析对象: {participant_a} 和 {participant_b}
- 数据来源: 微信聊天记录"""

        system_prompt = self.system_prompt_template.format(
            tools_description=tools_desc,
            context_info=context_info,
        )
        persona_block = agent_context_block()
        return f"{persona_block}\n\n{system_prompt}" if persona_block else system_prompt

    async def run(
        self,
        task: str,
        context: dict[str, Any],
    ) -> AsyncIterator[AgentMessage]:
        """Run the agent to complete a task.

        This is the main execution loop. It yields messages as the agent
        progresses through tool calls and reasoning.

        Args:
            task: User's task/question
            context: Context data containing summary, profile, etc.

        Yields:
            AgentMessage objects representing the agent's progress

        Example:
            async for msg in executor.run("画甜度趋势", context):
                if msg.type == "tool_call":
                    print(f"Calling: {msg.content['tool']}")
                elif msg.type == "text":
                    print(f"Answer: {msg.content}")
        """
        # Initialize conversation
        messages = [
            {"role": "system", "content": self._build_system_prompt(context)},
            {"role": "user", "content": self._user_message_content(task, context)},
        ]

        tools = self.registry.to_openai_function_schemas()
        iteration = 0
        tool_calls_used = 0
        image_calls_used = 0
        while iteration < self.max_iterations:
            iteration += 1

            try:
                # Call LLM with tools
                response = self.client.chat_completion(
                    messages=messages,
                    tools=tools if tools else None,
                    tool_choice="auto",
                    request_id=f"agent_iteration_{iteration}",
                    max_tokens=4096,
                )

                # Extract assistant message
                assistant_msg = response["choices"][0]["message"]

                # Check if LLM wants to call tools
                tool_calls = assistant_msg.get("tool_calls")

                if tool_calls:
                    # LLM decided to call tools
                    # Add assistant message to history
                    messages.append({
                        "role": "assistant",
                        "content": assistant_msg.get("content"),
                        "tool_calls": tool_calls,
                    })

                    # Execute each tool call
                    for tool_call in tool_calls:
                        function = tool_call.get("function", {})
                        tool_name = function.get("name", "")
                        tool_args_str = function.get("arguments", "{}")

                        # Parse arguments
                        try:
                            tool_args = json.loads(tool_args_str)
                        except json.JSONDecodeError:
                            tool_args = {}

                        if tool_calls_used >= self.max_tool_calls:
                            yield AgentMessage(
                                type="error",
                                content=f"达到本轮工具调用上限 ({self.max_tool_calls})，请缩小任务范围后重试",
                                metadata={
                                    "iteration": iteration,
                                    "limit": "max_tool_calls",
                                    "max_tool_calls": self.max_tool_calls,
                                },
                            )
                            return
                        if self._is_image_tool(tool_name) and image_calls_used >= self.max_images_per_run:
                            yield AgentMessage(
                                type="error",
                                content=f"达到本轮图片生成上限 ({self.max_images_per_run})，请确认后再继续生成更多图片",
                                metadata={
                                    "iteration": iteration,
                                    "limit": "max_images_per_run",
                                    "max_images_per_run": self.max_images_per_run,
                                },
                            )
                            return
                        tool_calls_used += 1
                        if self._is_image_tool(tool_name):
                            image_calls_used += 1

                        # Notify user about tool call
                        yield AgentMessage(
                            type="tool_call",
                            content={
                                "tool": tool_name,
                                "arguments": tool_args,
                            },
                            metadata={
                                "iteration": iteration,
                                "tool_call_id": tool_call.get("id"),
                            },
                        )

                        # Execute the tool
                        if self._supports_progress(tool_name):
                            result = None
                            async for item in self._execute_tool_with_optional_progress(
                                tool_name,
                                tool_args,
                                iteration=iteration,
                                tool_call_id=tool_call.get("id"),
                            ):
                                if isinstance(item, AgentMessage):
                                    yield item
                                else:
                                    result = item
                            if result is None:
                                result = ToolResult(success=False, error=f"{tool_name} did not return a result")
                        else:
                            result = await self.registry.execute(tool_name, **tool_args)

                        # Notify user about result
                        yield AgentMessage(
                            type="tool_result",
                            content={
                                "tool": tool_name,
                                "success": result.success,
                                "data": result.data,
                                "error": result.error,
                            },
                            metadata={
                                "iteration": iteration,
                                "tool_call_id": tool_call.get("id"),
                            },
                        )

                        # Add tool result to conversation
                        messages.append({
                            "role": "tool",
                            "tool_call_id": tool_call.get("id"),
                            "name": tool_name,
                            "content": json.dumps(result.data, ensure_ascii=False) if result.success else result.error,
                        })

                else:
                    # LLM provided final answer (no more tool calls)
                    final_content = assistant_msg.get("content", "")

                    if final_content:
                        yield AgentMessage(
                            type="text",
                            content=final_content,
                            metadata={
                                "iteration": iteration,
                                "final": True,
                            },
                        )

                    # Done
                    return

            except Exception as e:
                # Error during execution
                yield AgentMessage(
                    type="error",
                    content=f"执行出错: {type(e).__name__}: {e}",
                    metadata={
                        "iteration": iteration,
                        "exception": type(e).__name__,
                    },
                )
                return

        # Reached max iterations
        yield AgentMessage(
            type="error",
            content=f"达到最大迭代次数 ({self.max_iterations})，任务可能过于复杂",
            metadata={"iteration": iteration},
        )

    def _user_message_content(self, task: str, context: dict[str, Any]) -> str | list[dict[str, Any]]:
        attachments = self._image_attachments_for_prompt(context.get("_user_attachments"))
        if not attachments:
            return task

        text = f"{task}\n\n用户本轮上传了 {len(attachments)} 张图片，作为同一轮输入上下文。"
        content: list[dict[str, Any]] = [{"type": "text", "text": text}]
        for attachment in attachments:
            content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": attachment["data_url"]},
                }
            )
        return content

    def _image_attachments_for_prompt(self, attachments: Any) -> list[dict[str, Any]]:
        if not isinstance(attachments, list):
            return []
        images: list[dict[str, Any]] = []
        for attachment in attachments[:4]:
            if not isinstance(attachment, dict):
                continue
            data_url = str(attachment.get("data_url") or "")
            if not data_url.startswith("data:image/") or ";base64," not in data_url:
                continue
            images.append({"data_url": data_url})
        return images

    def _is_image_tool(self, tool_name: str) -> bool:
        return tool_name in {"generate_image", "create_relationship_visual", "create_relationship_comic_book"}

    def _supports_progress(self, tool_name: str) -> bool:
        return tool_name in {"create_relationship_visual", "create_relationship_comic_book", "generate_image"}

    async def _execute_tool_with_optional_progress(
        self,
        tool_name: str,
        tool_args: dict[str, Any],
        *,
        iteration: int,
        tool_call_id: str | None,
    ) -> AsyncIterator[AgentMessage | ToolResult]:
        queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        loop = asyncio.get_running_loop()

        def progress(payload: dict[str, Any]) -> None:
            if not isinstance(payload, dict):
                return
            loop.call_soon_threadsafe(queue.put_nowait, dict(payload))

        async def call_tool() -> ToolResult:
            return await self.registry.execute(tool_name, **{**tool_args, "_progress": progress})

        def run_in_thread() -> ToolResult:
            return asyncio.run(call_tool())

        task = asyncio.create_task(asyncio.to_thread(run_in_thread))
        while not task.done():
            try:
                payload = await asyncio.wait_for(queue.get(), timeout=0.25)
            except asyncio.TimeoutError:
                continue
            yield AgentMessage(
                type="thinking",
                content=payload,
                metadata={
                    "iteration": iteration,
                    "tool_call_id": tool_call_id,
                    "progress": True,
                },
            )

        while not queue.empty():
            payload = queue.get_nowait()
            yield AgentMessage(
                type="thinking",
                content=payload,
                metadata={
                    "iteration": iteration,
                    "tool_call_id": tool_call_id,
                    "progress": True,
                },
            )
        yield await task

class AgentSession:
    """Persistent agent session with conversation history.

    Unlike AgentExecutor which is stateless, AgentSession maintains
    conversation history across multiple turns.

    Example:
        session = AgentSession(executor)
        await session.add_user_message("画一个甜度趋势图")
        async for msg in session.execute():
            print(msg)

        # Continue conversation
        await session.add_user_message("再画一个冷淡度的")
        async for msg in session.execute():
            print(msg)
    """

    def __init__(
        self,
        executor: AgentExecutor,
        context: dict[str, Any],
    ):
        """Initialize an agent session.

        Args:
            executor: The agent executor to use
            context: Context data for the session
        """
        self.executor = executor
        self.context = context
        self.messages: list[dict[str, Any]] = []
        self._init_system_prompt()

    def _init_system_prompt(self) -> None:
        """Initialize the conversation with system prompt."""
        system_prompt = self.executor._build_system_prompt(self.context)
        self.messages.append({
            "role": "system",
            "content": system_prompt,
        })

    def add_user_message(self, content: str) -> None:
        """Add a user message to the conversation.

        Args:
            content: The user's message
        """
        self.messages.append({
            "role": "user",
            "content": content,
        })

    def add_assistant_message(self, content: str) -> None:
        """Add an assistant message to the conversation.

        Args:
            content: The assistant's message
        """
        self.messages.append({
            "role": "assistant",
            "content": content,
        })

    async def execute(self) -> AsyncIterator[AgentMessage]:
        """Execute the current conversation turn.

        Yields:
            AgentMessage objects as the agent progresses
        """
        # Execute using the executor (which will modify self.messages)
        # For now, we'll create a simplified version
        # In a full implementation, we'd need to integrate the executor's loop
        # with the session's message history

        # Get the last user message
        user_messages = [m for m in self.messages if m["role"] == "user"]
        if not user_messages:
            yield AgentMessage(
                type="error",
                content="No user message to execute",
            )
            return

        last_user_msg = user_messages[-1]["content"]

        # Run the executor
        async for msg in self.executor.run(last_user_msg, self.context):
            yield msg

            # If it's the final text, add to conversation history
            if msg.type == "text" and msg.metadata.get("final"):
                self.add_assistant_message(msg.content)

    def get_history(self) -> list[dict[str, Any]]:
        """Get the full conversation history.

        Returns:
            List of message dictionaries
        """
        return self.messages.copy()

    def clear_history(self) -> None:
        """Clear conversation history (except system prompt)."""
        self.messages = [m for m in self.messages if m["role"] == "system"]
