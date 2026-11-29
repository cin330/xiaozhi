"""小智 WebSocket 协议里服务端发出的 JSON 消息（方案第六节，详细字段见小智 docs/websocket_zh.md）。"""

from __future__ import annotations

from typing import Any

DOWNLINK_SAMPLE_RATE = 24000  # 和 bread-compact-wifi 的输出采样率一致
UPLINK_SAMPLE_RATE = 16000
FRAME_MS = 60


def hello(session_id: str) -> dict[str, Any]:
    return {
        "type": "hello",
        "transport": "websocket",
        "session_id": session_id,
        "audio_params": {
            "format": "opus",
            "sample_rate": DOWNLINK_SAMPLE_RATE,
            "channels": 1,
            "frame_duration": FRAME_MS,
        },
    }


def stt(session_id: str, text: str) -> dict[str, Any]:
    return {"session_id": session_id, "type": "stt", "text": text}


def emotion(session_id: str, name: str) -> dict[str, Any]:
    return {"session_id": session_id, "type": "llm", "emotion": name}


def tts(session_id: str, state: str, text: str | None = None) -> dict[str, Any]:
    msg = {"session_id": session_id, "type": "tts", "state": state}
    if text is not None:
        msg["text"] = text
    return msg


def mcp(session_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    return {"session_id": session_id, "type": "mcp", "payload": payload}
