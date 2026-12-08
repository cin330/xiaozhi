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
        "name": "self.robot.play_action",
        "description": "做一个预设动作，用身体表达情绪。name 可选：stand 站好（也用来立刻停下所有动作）；"
                       "sit 后腿往后撑、屁股沉下去（坐下）；lie_down 四条腿往外撑开、整个身子压低（趴下）；"
                       "nod 身子前端点两下（点头：同意、听懂了）；shake_head 左右扭身子（摇头：不要、否定）；"
                       "look_around 慢慢左右扭身子（张望：好奇）；wave 身子后仰、抬左前腿招手（打招呼、再见）；"
                       "wag 摇屁股（开心、被夸）；bounce 四条腿快速张开收拢、身子上下颠（兴奋、欢迎）；"
                       "bow 前端压低、屁股翘着摇两下（邀你玩：想玩、调皮）；paw 身子后仰、右前腿刨地（着急、等不及）；"
                       "beg 身子后仰、左右前腿轮流抬起来作揖（拜托、撒娇）；push_up 前端压低再撑起来三次（炫耀、逞强）；"
                       "stretch 先前端压低、再后腿往后蹬（伸懒腰：刚睡醒、放松）；sway 身子左右轮流歪（得意、跟着节奏）；"
                       "rock 身子前后轮流低下去，像摇摇马（无聊、自己玩）；shiver 发抖（冷、害怕）；"
                       "doze 趴下、身子慢慢起伏（打盹：困了）。nod、shake_head、look_around、wag、shiver "
                       "在当前姿势上做，坐着、趴着也能做；sit、lie_down、doze 做完保持那个姿势，其余做完回到站立。",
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
