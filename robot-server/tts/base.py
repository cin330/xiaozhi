from __future__ import annotations

from typing import AsyncIterator, Protocol


class TTS(Protocol):
    def stream(self, text: str) -> AsyncIterator[bytes]:
        """一句话 → 24kHz 单声道 16 位 PCM，可以分几块产出。"""
        ...
