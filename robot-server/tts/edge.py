"""edge-tts：微软在线语音，免费但要联网。输出 MP3，用 PyAV 解码成 24kHz PCM。"""

from __future__ import annotations

import asyncio
import io
from typing import AsyncIterator

from config import TTSConfig
from protocol.messages import DOWNLINK_SAMPLE_RATE


def decode_mp3(data: bytes, sample_rate: int = DOWNLINK_SAMPLE_RATE) -> bytes:
    import av

    out = bytearray()
    with av.open(io.BytesIO(data), format="mp3") as container:
        resampler = av.AudioResampler(format="s16", layout="mono", rate=sample_rate)
        for frame in container.decode(audio=0):
            for resampled in resampler.resample(frame):
                out += resampled.to_ndarray().tobytes()
        for resampled in resampler.resample(None):
            out += resampled.to_ndarray().tobytes()
    return bytes(out)


class EdgeTTS:
    def __init__(self, config: TTSConfig):
        self._voice = config.voice
        self._rate = config.rate

    async def stream(self, text: str) -> AsyncIterator[bytes]:
        import edge_tts

        communicate = edge_tts.Communicate(text, self._voice, rate=self._rate)
        mp3 = bytearray()
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                mp3 += chunk["data"]
        if mp3:
            yield await asyncio.to_thread(decode_mp3, bytes(mp3))
