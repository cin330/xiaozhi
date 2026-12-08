"""用 TestClient 扮演设备，把一轮带工具调用的对话从头到尾走一遍。"""

import json

from fastapi.testclient import TestClient

from audio.opus import OpusEncoder
from llm.router import TextDelta, ToolCallDelta
from main import create_app
from tests.conftest import ScriptedLLM, make_services

HELLO = {
    "type": "hello", "version": 1, "features": {"mcp": True}, "transport": "websocket",
    "audio_params": {"format": "opus", "sample_rate": 16000, "channels": 1, "frame_duration": 60},
}
TOOLS = [{"name": "self.robot.play_action", "description": "做动作",
          "inputSchema": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}}]


def receive(ws):
    message = ws.receive()
    if message.get("bytes") is not None:
        return message["bytes"]
    return json.loads(message["text"])


def reply_mcp(ws, request, result):
    ws.send_json({"type": "mcp", "payload": {"jsonrpc": "2.0", "id": request["payload"]["id"], "result": result}})


def warm_up(ws):
    ws.send_json(HELLO)
    assert receive(ws)["type"] == "hello"
    init = receive(ws)
    assert init["payload"]["method"] == "initialize"
    reply_mcp(ws, init, {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}}})
    assert receive(ws)["payload"]["method"] == "notifications/initialized"
    listing = receive(ws)
    assert listing["payload"]["method"] == "tools/list"
    assert listing["payload"]["params"]["withUserTools"] is False
    reply_mcp(ws, listing, {"tools": TOOLS})


def run_until_tts_stop(ws, on_tool_call=None):
    events = []
    while True:
        message = receive(ws)
        if isinstance(message, bytes):
            events.append("audio")
            continue
        if message["type"] == "mcp":
            events.append(("tool", message["payload"]["params"]["name"], message["payload"]["params"]["arguments"]))
            reply_mcp(ws, message, {"content": [{"type": "text", "text": "已开始执行"}], "isError": False})
            continue
        events.append(message)
        if message["type"] == "tts" and message["state"] == "stop":
            return events


def test_manual_turn_with_tool_call(config):
    llm = ScriptedLLM([
        [ToolCallDelta(0, "call_1", "self_robot_play_action", '{"name":'), ToolCallDelta(0, None, None, ' "nod"}')],
        [TextDelta("[happy]好的，"), TextDelta("我点头啦！")],
    ])
    services = make_services(config, llm, asr_text="点个头")
    with TestClient(create_app(services)) as client:
        with client.websocket_connect("/xiaozhi/v1/", headers={"Device-Id": "aa:bb"}) as ws:
            warm_up(ws)
            ws.send_json({"type": "listen", "state": "start", "mode": "manual"})
            encoder = OpusEncoder(16000)
            for packet in encoder.encode(b"\x00\x00" * 16000):
                ws.send_bytes(packet)
            ws.send_json({"type": "listen", "state": "stop"})
            events = run_until_tts_stop(ws)

    texts = [e for e in events if isinstance(e, dict)]
    assert texts[0] == {"session_id": texts[0]["session_id"], "type": "stt", "text": "点个头"}
    assert texts[1]["emotion"] == "thinking"
    assert ("tool", "self.robot.play_action", {"name": "nod"}) in events
    emotions = [e["emotion"] for e in texts if e["type"] == "llm"]
    assert emotions == ["thinking", "happy"]
    tts = [(e["state"], e.get("text")) for e in texts if e["type"] == "tts"]
    assert tts == [("start", None), ("sentence_start", "好的，我点头啦！"), ("stop", None)]
    assert events.count("audio") >= 2

    # 第二次请求大模型时，工具结果已经放进对话里了
    second_messages = llm.requests[1][0]
    assert second_messages[-1] == {"role": "tool", "tool_call_id": "call_1", "content": "已开始执行"}
    assert llm.requests[0][1][0]["function"]["name"] == "self_robot_play_action"


def test_idle_body_event_wakes_with_instruction(config):
    """空闲时固件借用唤醒入口发 robot_event:approach，服务端主动打招呼，不写进对话记忆。"""
    llm = ScriptedLLM([[TextDelta("[happy]嗨，你来啦！")]])
    services = make_services(config, llm)
    with TestClient(create_app(services)) as client:
        with client.websocket_connect("/xiaozhi/v1/", headers={"Device-Id": "aa:bb"}) as ws:
            warm_up(ws)
            ws.send_json({"type": "listen", "state": "detect", "text": "robot_event:approach"})
            events = run_until_tts_stop(ws)

    sentences = [e["text"] for e in events if isinstance(e, dict) and e.get("state") == "sentence_start"]
    assert sentences == ["嗨，你来啦！"]
    assert not any(isinstance(e, dict) and e["type"] == "stt" for e in events)
    assert "有人走到你面前" in llm.requests[0][0][-1]["content"]
    assert services.agent._memory.recent("aa:bb", 10) == []


def notify(ws, event):
    ws.send_json({"type": "mcp", "payload": {"jsonrpc": "2.0", "method": "notifications/robot_event",
                                             "params": {"event": event}}})


def test_conversation_body_events(config):
    """对话中：被拿起要主动说一句；被摸头只记下来，放进下一轮的提示词。"""
    llm = ScriptedLLM([
        [TextDelta("[surprised]哇，要带我去哪？")],
        [TextDelta("[happy]嘿嘿，好舒服。")],
    ])
    services = make_services(config, llm, asr_text="你喜欢这样吗")
    with TestClient(create_app(services)) as client:
        with client.websocket_connect("/xiaozhi/v1/", headers={"Device-Id": "aa:bb"}) as ws:
            warm_up(ws)
            ws.send_json({"type": "listen", "state": "start", "mode": "manual"})
            notify(ws, "picked_up")
            spoken = [e["text"] for e in run_until_tts_stop(ws)
                      if isinstance(e, dict) and e.get("state") == "sentence_start"]
            assert spoken == ["哇，要带我去哪？"]

            notify(ws, "head_pat")
            notify(ws, "no_such_event")
            ws.send_json({"type": "listen", "state": "start", "mode": "manual"})
            for packet in OpusEncoder(16000).encode(b"\x00\x00" * 8000):
                ws.send_bytes(packet)
            ws.send_json({"type": "listen", "state": "stop"})
            events = run_until_tts_stop(ws)

    assert any(isinstance(e, dict) and e.get("type") == "stt" for e in events)
    current = llm.requests[1][0][-1]["content"]  # 身体感觉在最后一条用户消息的【此刻】里
    assert "用户在摸你的头" in current and "你被用户拿起来了" in current
    assert current.endswith("【听到】你喜欢这样吗")
    assert len(llm.requests) == 2  # head_pat 和未知事件都没有引起额外的发言
