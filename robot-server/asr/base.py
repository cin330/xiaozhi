from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass
class Transcript:
    """一段话的识别结果。标签是 SenseVoice 给的，别的 ASR 可以留空，闸门遇到空标签就不按它判断。"""

    text: str
    lang: str = ""      # zh / en / yue / ja / ko / nospeech
    emotion: str = ""   # HAPPY / SAD / ANGRY / NEUTRAL / FEARFUL / DISGUSTED / SURPRISED
    event: str = ""     # Speech / BGM / Applause / Laughter / Cry / Sneeze / Breath / Cough


class ASR(Protocol):
    async def transcribe(self, pcm16k: bytes) -> Transcript:
        """16kHz 单声道 16 位 PCM → 识别结果。"""
        ...
