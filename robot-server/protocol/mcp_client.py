"""设备端是 MCP 服务端，这里是 MCP 客户端。

用小智兼容的旧版流程（2024-11-05）：initialize → tools/list（翻完所有分页）→ tools/call。
每条消息都包在小智的 {"type": "mcp", "payload": <JSON-RPC>} 里，由 Session 负责发送。
"""

from __future__ import annotations

import asyncio
import itertools
import json
import logging
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

log = logging.getLogger(__name__)

PROTOCOL_VERSION = "2024-11-05"
CLIENT_INFO = {"name": "robot-server", "version": "0.1.0"}


class McpError(Exception):
    pass


@dataclass
class McpTool:
    name: str
    description: str
    input_schema: dict[str, Any] = field(default_factory=dict)


class McpClient:
    def __init__(
        self,
        send_payload: Callable[[dict[str, Any]], Awaitable[None]],
        timeout_s: float = 5.0,
        on_notification: Callable[[str, dict[str, Any]], None] | None = None,
    ):
        self._send = send_payload
        self._on_notification = on_notification
        self._timeout = timeout_s
        self._ids = itertools.count(1)
        self._pending: dict[int, asyncio.Future] = {}
        self.tools: list[McpTool] = []
        self.ready = asyncio.Event()

    def handle(self, payload: dict[str, Any]) -> None:
        """收到设备发来的 mcp 消息：响应交给等着的请求；通知（有 method 没有 id）交给 on_notification。"""
        msg_id = payload.get("id")
        if "method" in payload and msg_id is None:
            if self._on_notification is not None:
                self._on_notification(payload["method"], payload.get("params") or {})
            return
        future = self._pending.pop(msg_id, None) if isinstance(msg_id, int) else None
        if future is None or future.done():
            log.debug("Unmatched MCP message: %s", payload)
            return
        if "error" in payload:
            error = payload["error"]
            message = error.get("message") if isinstance(error, dict) else None
            future.set_exception(McpError(message or json.dumps(error, ensure_ascii=False)))
        else:
            future.set_result(payload.get("result", {}))

    async def request(self, method: str, params: dict[str, Any] | None = None, timeout_s: float | None = None) -> Any:
        msg_id = next(self._ids)
        future = asyncio.get_running_loop().create_future()
        self._pending[msg_id] = future
        payload = {"jsonrpc": "2.0", "id": msg_id, "method": method}
        if params is not None:
            payload["params"] = params
        try:
            await self._send(payload)
            return await asyncio.wait_for(future, timeout_s or self._timeout)
        finally:
            self._pending.pop(msg_id, None)

    async def notify(self, method: str) -> None:
        await self._send({"jsonrpc": "2.0", "method": method})

    async def warmup(self) -> None:
        """连接后预热工具目录。失败时工具暂不可用，语音照常。"""
        try:
            await self.request(
                "initialize",
                {"protocolVersion": PROTOCOL_VERSION, "capabilities": {}, "clientInfo": CLIENT_INFO},
            )
            await self.notify("notifications/initialized")
            self.tools = await self.list_tools(with_user_tools=False)
            log.info("Device tools: %s", ", ".join(t.name for t in self.tools))
        except (asyncio.TimeoutError, McpError) as e:
            log.warning("MCP warmup failed, tools unavailable this session: %r", e)
            self.tools = []
        finally:
            self.ready.set()

    async def list_tools(self, with_user_tools: bool = False) -> list[McpTool]:
        tools: list[McpTool] = []
        cursor = ""
        while True:
            result = await self.request("tools/list", {"cursor": cursor, "withUserTools": with_user_tools})
            for t in result.get("tools", []):
                tools.append(McpTool(t["name"], t.get("description", ""), t.get("inputSchema", {})))
            cursor = result.get("nextCursor") or ""
            if not cursor:
                return tools

    async def call(self, name: str, arguments: dict[str, Any]) -> tuple[str, bool]:
        """返回 (文字结果, 是否出错)。固件里工具回调返回的错误走 JSON-RPC error。"""
        try:
            result = await self.request("tools/call", {"name": name, "arguments": arguments})
        except McpError as e:
            return str(e), True
        texts = [c.get("text", "") for c in result.get("content", []) if c.get("type") == "text"]
        return "\n".join(texts), bool(result.get("isError", False))
