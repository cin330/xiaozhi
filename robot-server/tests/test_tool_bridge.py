import asyncio

from agent.tool_bridge import ToolBridge, to_openai_name
from protocol.mcp_client import McpClient, McpTool


class FakeDevice:
    """把 McpClient 发出去的请求当场回掉。"""

    def __init__(self):
        self.client = McpClient(self.send)
        self.sent = []

    async def send(self, payload):
        self.sent.append(payload)
        if payload.get("method") == "tools/call":
            name = payload["params"]["name"]
            if name == "self.robot.play_action" and payload["params"]["arguments"].get("name") == "fly":
                reply = {"jsonrpc": "2.0", "id": payload["id"], "error": {"code": -32603, "message": "没有动作 fly"}}
            else:
                reply = {"jsonrpc": "2.0", "id": payload["id"],
                         "result": {"content": [{"type": "text", "text": "已开始执行"}], "isError": False}}
            asyncio.get_running_loop().call_soon(self.client.handle, reply)


def test_openai_name_mapping():
    assert to_openai_name("self.robot.play_action") == "self_robot_play_action"


async def test_bridge_converts_and_calls():
    device = FakeDevice()
    device.client.tools = [
        McpTool("self.robot.play_action", "做动作", {"type": "object", "properties": {"name": {"type": "string"}}}),
        McpTool("self.get_device_status", "状态", {}),
    ]
    bridge = ToolBridge(device.client)
    tools = bridge.openai_tools()
    assert [t["function"]["name"] for t in tools] == ["self_robot_play_action", "self_get_device_status"]
    assert tools[1]["function"]["parameters"] == {"type": "object", "properties": {}}

    assert await bridge.call("self_robot_play_action", '{"name": "nod"}') == "已开始执行"
    assert device.sent[-1]["params"] == {"name": "self.robot.play_action", "arguments": {"name": "nod"}}
    assert await bridge.call("self_robot_play_action", '{"name": "fly"}') == "执行失败：没有动作 fly"
    assert await bridge.call("nope", "{}") == "没有工具 nope"
    assert await bridge.call("self_robot_play_action", "{bad") == "工具参数不是合法的 JSON"
