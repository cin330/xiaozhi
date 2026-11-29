"""下行音频按实时节奏发送：先连发几帧垫底，之后 60ms 一帧，避免设备缓冲区溢出。"""

from __future__ import annotations

import asyncio
from typing import Awaitable, Callable

from protocol.messages import FRAME_MS


class PacedSender:
    def __init__(self, send: Callable[[bytes], Awaitable[None]], prebuffer_frames: int = 5):
        self._send = send
        self._prebuffer = prebuffer_frames
        self._frame_s = FRAME_MS / 1000
        self._t0: float | None = None
        self._count = 0

    async def send(self, packet: bytes) -> None:
        loop = asyncio.get_running_loop()
        now = loop.time()
        if self._t0 is None:
            self._t0 = now
        target = self._t0 + (self._count - self._prebuffer) * self._frame_s
        if now - target > self._prebuffer * self._frame_s:
            # 落后太多（比如两句话之间 TTS 在合成），设备缓冲已经空了，重新对齐，允许再垫几帧
            self._t0 = now - (self._count - self._prebuffer) * self._frame_s
            target = now
        if target > now:
            await asyncio.sleep(target - now)
        await self._send(packet)
        self._count += 1
