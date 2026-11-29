"""模拟设备：不接硬件也能把服务端整条链路跑一遍（设计框架第八节第 2 步）。

走的是和真机一样的流程：先 POST OTA 拿 WebSocket 地址，hello 握手，回应服务端的 MCP 请求
（工具列表和固件 robot_tools.cc 注册的一致），发一句录音，收回复音频存成 wav。

用法（在 robot-server/ 目录下，服务端先跑起来）：
  python tools/fake_device.py --wav question.wav            # 16kHz 单声道 16 位 wav
  python tools/fake_device.py --event approach              # 模拟空闲时的身体事件（有人靠近、picked_up、fallen 等）
录一句测试音频：arecord -f S16_LE -r 16000 -c 1 -d 4 question.wav
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import urllib.request
import uuid
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from websockets.asyncio.client import connect  # noqa: E402

from audio.opus import OpusDecoder, OpusEncoder  # noqa: E402
from protocol.messages import DOWNLINK_SAMPLE_RATE, UPLINK_SAMPLE_RATE  # noqa: E402

DEVICE_ID = "02:00:00:00:00:01"


def _int(name: str, lo: int, hi: int, default: int | None = None) -> dict:
    schema = {"type": "integer", "minimum": lo, "maximum": hi}
    if default is not None:
        schema["default"] = default
    return schema


# 和固件 main/boards/robot-dog/robot_tools.cc 里给大模型看的工具一致
FAKE_TOOLS = [
    {
        "name": "self.robot.turn_head",
        "description": "转头、抬头或低头。yaw 正值向机器狗自己的左边转；pitch 正值低头。speed 越大越快。",
        "inputSchema": {
            "type": "object",
            "properties": {"yaw": _int("yaw", -60, 60, 0), "pitch": _int("pitch", -25, 25, 0),
                           "speed": _int("speed", 1, 100, 50)},
        },
    },
    {
        "name": "self.robot.play_action",
        "description": "做一个预设动作。name 可选：stand, sit, lie_down, stretch, wave, sway, nod, shake_head, look_around。",
        "inputSchema": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]},
    },
    {
        "name": "self.robot.walk",
        "description": "走路。direction 可选 forward、backward、turn_left、turn_right；steps 是步数。",
        "inputSchema": {
            "type": "object",
            "properties": {"direction": {"type": "string"}, "steps": _int("steps", 1, 10, 2),
                           "speed": _int("speed", 1, 100, 50)},
            "required": ["direction"],
        },
    },
    {
        "name": "self.robot.get_sensors",
        "description": "读取自己的身体状态（是不是被拿在手里、有没有摔倒）和环境传感器（温度、湿度、光照、接近）。",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "self.robot.ir_send",
        "description": "让红外发射器发一个遥控码，code 格式例如 NEC:00FF30CF。",
        "inputSchema": {"type": "object", "properties": {"code": {"type": "string"}}, "required": ["code"]},
    },
]

FAKE_SENSORS = {
    "body": {"posture": "站在桌上", "tilt_deg": 2},
    "environment": {"temperature_c": 23.5, "humidity_percent": 41.0, "light": 320, "proximity": 12, "age_ms": 400},
}


def mcp_reply(request: dict) -> dict | None:
    method = request.get("method")
    if "id" not in request:
        return None  # 通知不回复
    if method == "initialize":
        result = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}},
                  "serverInfo": {"name": "fake-robot-dog", "version": "0.0.0"}}
    elif method == "tools/list":
        result = {"tools": FAKE_TOOLS}
    elif method == "tools/call":
        name = request["params"]["name"]
        args = request["params"].get("arguments", {})
        print(f"  ⚙ 工具调用 {name} {json.dumps(args, ensure_ascii=False)}")
        text = json.dumps(FAKE_SENSORS, ensure_ascii=False) if name == "self.robot.get_sensors" else "已开始执行"
        result = {"content": [{"type": "text", "text": text}], "isError": False}
    else:
        return {"jsonrpc": "2.0", "id": request["id"], "error": {"code": -32601, "message": "Method not found"}}
    return {"jsonrpc": "2.0", "id": request["id"], "result": result}


def read_wav(path: Path) -> bytes:
    with wave.open(str(path), "rb") as f:
        if f.getframerate() != UPLINK_SAMPLE_RATE or f.getnchannels() != 1 or f.getsampwidth() != 2:
            sys.exit(f"{path} 要是 16kHz 单声道 16 位 wav，可以用 ffmpeg -i in.wav -ar 16000 -ac 1 out.wav 转换")
        return f.readframes(f.getnframes())


def query_ota(server: str) -> str:
    request = urllib.request.Request(
        server.rstrip("/") + "/xiaozhi/ota/",
        data=json.dumps({"application": {"version": "0.0.0", "elf_sha256": ""}}).encode(),
        headers={"Content-Type": "application/json", "Device-Id": DEVICE_ID, "Client-Id": str(uuid.uuid4())},
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        data = json.load(response)
    assert "mqtt" not in data and "activation" not in data, data
    return data["websocket"]["url"]


async def run(args: argparse.Namespace) -> None:
    ws_url = query_ota(args.server)
    print(f"OTA → {ws_url}")
    headers = {"Device-Id": DEVICE_ID, "Client-Id": str(uuid.uuid4()), "Protocol-Version": "1"}
    reply_pcm = bytearray()
    decoder = OpusDecoder(DOWNLINK_SAMPLE_RATE)
    done = asyncio.Event()
    tools_ready = asyncio.Event()

    async with connect(ws_url, additional_headers=headers, max_size=None) as ws:
        await ws.send(json.dumps({
            "type": "hello", "version": 1, "features": {"mcp": True}, "transport": "websocket",
            "audio_params": {"format": "opus", "sample_rate": UPLINK_SAMPLE_RATE, "channels": 1, "frame_duration": 60},
        }))

        async def receive() -> None:
            async for message in ws:
                if isinstance(message, bytes):
                    reply_pcm.extend(decoder.decode(message))
                    continue
                data = json.loads(message)
                kind = data.get("type")
                if kind == "mcp":
                    payload = data["payload"]
                    reply = mcp_reply(payload)
                    if reply is not None:
                        await ws.send(json.dumps({"session_id": data.get("session_id"), "type": "mcp", "payload": reply}))
                    if payload.get("method") == "tools/list":
                        tools_ready.set()
                elif kind == "stt":
                    print(f"  🎤 识别：{data['text']}")
                elif kind == "llm":
                    print(f"  👀 表情：{data.get('emotion')}")
                elif kind == "tts":
                    if data["state"] == "sentence_start":
                        print(f"  🔊 {data.get('text')}")
                    elif data["state"] == "stop":
                        done.set()
                elif kind == "hello":
                    print(f"hello，session {data.get('session_id')}")

        receiver = asyncio.create_task(receive())
        await asyncio.wait_for(tools_ready.wait(), 10)

        if args.event:
            await ws.send(json.dumps({"type": "listen", "state": "detect", "text": f"robot_event:{args.event}"}))
            await ws.send(json.dumps({"type": "listen", "state": "start", "mode": "auto"}))
        else:
            pcm = read_wav(Path(args.wav))
            encoder = OpusEncoder(UPLINK_SAMPLE_RATE)
            await ws.send(json.dumps({"type": "listen", "state": "start", "mode": "manual"}))
            for packet in encoder.encode(pcm) + encoder.flush():
                await ws.send(packet)
                await asyncio.sleep(0.01)
            await ws.send(json.dumps({"type": "listen", "state": "stop"}))

        await asyncio.wait_for(done.wait(), args.timeout)
        receiver.cancel()

    with wave.open(args.out, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(DOWNLINK_SAMPLE_RATE)
        f.writeframes(bytes(reply_pcm))
    print(f"回复音频 {len(reply_pcm) / 2 / DOWNLINK_SAMPLE_RATE:.1f} 秒，已存到 {args.out}")


def main() -> None:
    parser = argparse.ArgumentParser(description="模拟小智设备测服务端")
    parser.add_argument("--server", default="http://127.0.0.1:8000")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--wav", help="要发的一句话，16kHz 单声道 16 位 wav")
    group.add_argument("--event", help="模拟空闲时的身体事件：approach、head_pat、picked_up、shaken、fallen")
    parser.add_argument("--out", default="reply.wav")
    parser.add_argument("--timeout", type=float, default=60)
    asyncio.run(run(parser.parse_args()))


if __name__ == "__main__":
    main()
