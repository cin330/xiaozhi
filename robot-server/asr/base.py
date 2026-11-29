from __future__ import annotations

from typing import Protocol


class ASR(Protocol):
    async def transcribe(self, pcm16k: bytes) -> str:
        """16kHz 单声道 16 位 PCM → 文字。"""
        ...
