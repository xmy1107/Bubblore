"""Image generation tool for Agent runtime."""

from __future__ import annotations

from typing import Any

from wechat_relationship_ai.agent.tools.base import BaseTool, ToolParameter, ToolResult
from wechat_relationship_ai.services.image_generation_service import ImageGenerationService


class ImageGenerationTool(BaseTool):
    def __init__(self, service: ImageGenerationService | None = None) -> None:
        self._service = service or ImageGenerationService()

    @property
    def name(self) -> str:
        return "generate_image"

    @property
    def description(self) -> str:
        return (
            "使用已配置的图片模型生成一张图片。"
            "适合普通图片、非关系插画、图标、头像、表情包、泛用海报、参考图变体或视觉概念图。"
            "参数 prompt 应由文本模型根据用户需求完整撰写，包含主体、构图、风格和限制。"
            "如果任务依赖聊天记录或关系证据，应先调用 search_chat_history 做多查询检索并合并结果，"
            "再使用关系视觉、漫画书、幻灯片或图表工具。"
        )

    def get_parameters(self) -> dict[str, ToolParameter]:
        return {
            "prompt": ToolParameter(
                type="string",
                description="图片生成提示词，描述画面主体、风格、构图和需要避免的内容。",
                required=True,
            ),
            "size": ToolParameter(
                type="string",
                description="图片尺寸，例如 1024x1024、1024x1536 或 1536x1024。",
                required=False,
            ),
        }

    async def execute(self, prompt: str, size: str = "1024x1024", **_: Any) -> ToolResult:
        try:
            result = self._service.generate({"prompt": prompt, "size": size})
            return ToolResult(
                success=True,
                data=result,
                metadata={
                    "tool": self.name,
                    "provider": result.get("provider"),
                    "model": result.get("model"),
                    "size": result.get("size"),
                },
            )
        except Exception as exc:
            return ToolResult(
                success=False,
                error=f"Image generation failed: {type(exc).__name__}: {exc}",
                metadata={"tool": self.name, "exception": type(exc).__name__},
            )
