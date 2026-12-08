"""edge-tts：微软在线语音，免费但要联网。输出 MP3，用 PyAV 边收边解码成 24kHz PCM。"""

from __future__ import annotations

import logging
import os
from typing import AsyncIterator

from config import TTSConfig
from protocol.messages import DOWNLINK_SAMPLE_RATE


log = logging.getLogger(__name__)

# 还没收到声音就连接失败时，再试这么多次
RETRIES = 1


class EdgeTTS:
    def __init__(self, config: TTSConfig):
        self._voice = config.voice
        self._rate = config.rate
        # aiohttp 不读代理环境变量，要显式传
        self._proxy = config.proxy or os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy") or None

    async def stream(self, text: str) -> AsyncIterator[bytes]:
        import aiohttp
        import edge_tts

        for attempt in range(RETRIES + 1):
            decoder = Mp3StreamDecoder()
            communicate = edge_tts.Communicate(text, self._voice, rate=self._rate, proxy=self._proxy)
            got_audio = False
            try:
                async for chunk in communicate.stream():
                    if chunk["type"] == "audio" and (pcm := decoder.feed(chunk["data"])):
                        got_audio = True
                        yield pcm
            except aiohttp.ClientError as e:
                if got_audio or attempt == RETRIES:
                    raise
                log.warning("edge-tts 连接失败，重试：%s", e)
                continue
            if pcm := decoder.flush():
                yield pcm
            return


class Mp3StreamDecoder:
    """MP3 分块喂进来，凑够完整帧就解出 PCM，不用等整句合成完。"""

    def __init__(self, sample_rate: int = DOWNLINK_SAMPLE_RATE):
        import av

        self._codec = av.CodecContext.create("mp3", "r")
        self._resampler = av.AudioResampler(format="s16", layout="mono", rate=sample_rate)

    def feed(self, data: bytes) -> bytes:
        out = bytearray()
        for packet in self._codec.parse(data):
            self._decode(packet, out)
        return bytes(out)

    def flush(self) -> bytes:
        out = bytearray()
        for packet in self._codec.parse(b""):
            self._decode(packet, out)
        self._decode(None, out)
        for resampled in self._resampler.resample(None):
            out += resampled.to_ndarray().tobytes()
        return bytes(out)

    def _decode(self, packet, out: bytearray) -> None:
        for frame in self._codec.decode(packet):
            for resampled in self._resampler.resample(frame):
                out += resampled.to_ndarray().tobytes()
