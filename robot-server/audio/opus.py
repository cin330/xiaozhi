"""Opus 编解码。上行是设备的 16kHz 单声道，下行编码成 24kHz 单声道，都是 60ms 一帧。"""

from __future__ import annotations

import opuslib

from protocol.messages import FRAME_MS


class OpusDecoder:
    def __init__(self, sample_rate: int):
        self._decoder = opuslib.Decoder(sample_rate, 1)
        self._frame_samples = sample_rate * FRAME_MS // 1000

    def decode(self, packet: bytes) -> bytes:
        """返回 16 位单声道 PCM。"""
        return self._decoder.decode(packet, self._frame_samples)


class OpusEncoder:
    """把任意长度的 PCM 切成 60ms 一帧编码，不够一帧的留到下一次。"""

    def __init__(self, sample_rate: int):
        self._encoder = opuslib.Encoder(sample_rate, 1, opuslib.APPLICATION_VOIP)
        self._frame_samples = sample_rate * FRAME_MS // 1000
        self._frame_bytes = self._frame_samples * 2
        self._pending = bytearray()

    def encode(self, pcm: bytes) -> list[bytes]:
        self._pending += pcm
        packets = []
        while len(self._pending) >= self._frame_bytes:
            frame = bytes(self._pending[: self._frame_bytes])
            del self._pending[: self._frame_bytes]
            packets.append(self._encoder.encode(frame, self._frame_samples))
        return packets

    def flush(self) -> list[bytes]:
        """把剩下不满一帧的补静音编码掉。"""
        if not self._pending:
            return []
        self._pending += b"\x00" * (self._frame_bytes - len(self._pending))
        return self.encode(b"")
