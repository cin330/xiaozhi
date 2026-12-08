"""设备工具桥：把设备 MCP 工具转成 OpenAI function calling（方案第五节，设计框架 4.5）。

OpenAI 的函数名只允许字母、数字、下划线和连字符，self.robot.play_action 要改成 self_robot_play_action，
这里存一张反查表。服务端不认识任何具体动作，加动作只改固件。
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import Any

from protocol.mcp_client import McpClient, McpTool

log = logging.getLogger(__name__)

_INVALID = re.compile(r"[^a-zA-Z0-9_-]")


def to_openai_name(name: str) -> str:
    return _INVALID.sub("_", name)[:64]


def to_openai_tool(tool: McpTool, openai_name: str) -> dict[str, Any]:
    schema = dict(tool.input_schema) if tool.input_schema else {}
    schema.setdefault("type", "object")
    schema.setdefault("properties", {})
    return {
        "type": "function",
        "function": {"name": openai_name, "description": tool.description, "parameters": schema},
    }


class ToolBridge:
    def __init__(self, mcp: McpClient):
        self._mcp = mcp
        self._names: dict[str, str] = {}

    def openai_tools(self) -> list[dict[str, Any]]:
        self._names = {}
        tools = []
        for tool in self._mcp.tools:
            name = to_openai_name(tool.name)
            suffix = 2
            while name in self._names:
                name = f"{to_openai_name(tool.name)[:60]}_{suffix}"
                suffix += 1
            self._names[name] = tool.name
            tools.append(to_openai_tool(tool, name))
        return tools

    async def call(self, openai_name: str, arguments: str) -> str:
        """返回交给大模型的文字结果；出错时也返回说明文字，不抛异常。"""
        name = self._names.get(openai_name)
        if name is None:
            return f"没有工具 {openai_name}"
        try:
            args = json.loads(arguments) if arguments and arguments.strip() else {}
        except json.JSONDecodeError:
            return "工具参数不是合法的 JSON"
        if not isinstance(args, dict):
            return "工具参数必须是 JSON 对象"
        log.info("Tool call %s %s", name, args)
        try:
            text, is_error = await self._mcp.call(name, args)
        except asyncio.TimeoutError:
            return "设备没有响应"
        log.info("Tool result %s: %s%s", name, "[error] " if is_error else "", text)
        return f"执行失败：{text}" if is_error else text
