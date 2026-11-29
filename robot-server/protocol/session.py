"""每条 WebSocket 连接一个 Session：hello 握手、消息分发、一轮对话的调度和打断（设计框架 4.4）。"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import uuid
from dataclasses import dataclass, field
from typing import Any, Callable

from fastapi import WebSocket

from agent.loop import Agent
from agent.events import EVENTS, NOTIFICATION_METHOD, parse_wake_text
from agent.tool_bridge import ToolBridge
from asr.base import ASR
from audio.opus import OpusDecoder, OpusEncoder
from audio.sender import PacedSender
from audio.vad import VAD
from config import Config
from llm.router import LLMUnavailable
from tts.base import TTS

from . import messages
from .mcp_client import McpClient

log = logging.getLogger(__name__)

HELLO_TIMEOUT_S = 10
MCP_READY_WAIT_S = 3
BODY_FEELING_WINDOW_S = 60  # 多久以内的身体事件放进提示词


@dataclass
class Services:
    config: Config
    asr: ASR
    tts: TTS
    agent: Agent
    vad_factory: Callable[[], VAD]
    sessions: dict[str, "Session"] = field(default_factory=dict)


class Session:
    def __init__(self, ws: WebSocket, services: Services, device_id: str, client_id: str):
        self.ws = ws
        self.services = services
        self.device_id = device_id or client_id or "unknown"
        self.session_id = uuid.uuid4().hex
        self.mcp = McpClient(self._send_mcp, on_notification=self._on_mcp_notification)
        self.bridge = ToolBridge(self.mcp)

        self._send_lock = asyncio.Lock()
        self._decoder = OpusDecoder(messages.UPLINK_SAMPLE_RATE)
        self._vad = services.vad_factory()
        self._listening = False
        self._mode = "auto"
        self._manual_pcm = bytearray()
        self.speaking = False
        self._turn: asyncio.Task | None = None
        self._background: set[asyncio.Task] = set()
        self._last_activity = 0.0
        self._body_events: list[tuple[float, str]] = []  # (时间, 事件名)

    # ---------------------------------------------------------------- 发送

    async def send_json(self, message: dict[str, Any]) -> None:
        async with self._send_lock:
            await self.ws.send_text(json.dumps(message, ensure_ascii=False))

    async def send_audio(self, packet: bytes) -> None:
        async with self._send_lock:
            await self.ws.send_bytes(packet)

    async def _send_mcp(self, payload: dict[str, Any]) -> None:
        await self.send_json(messages.mcp(self.session_id, payload))

    def touch(self) -> None:
        """有人说话或者手动调了工具，推迟自动关闭。"""
        self._last_activity = asyncio.get_running_loop().time()

    # ---------------------------------------------------------------- 主循环

    async def run(self) -> None:
        hello = await asyncio.wait_for(self._receive_hello(), HELLO_TIMEOUT_S)
        await self.send_json(messages.hello(self.session_id))
        log.info("[%s] hello, audio=%s", self.device_id, hello.get("audio_params"))
        self.touch()

        if (hello.get("features") or {}).get("mcp"):
            self._spawn(self.mcp.warmup())
        else:
            self.mcp.ready.set()
        self._spawn(self._watchdog())

        try:
            while True:
                message = await self.ws.receive()
                if message["type"] == "websocket.disconnect":
                    break
                if message.get("bytes") is not None:
                    self._on_audio(message["bytes"])
                elif message.get("text") is not None:
                    await self._on_text(message["text"])
        finally:
            await self._cancel_turn()
            for task in list(self._background):
                task.cancel()

    async def _receive_hello(self) -> dict[str, Any]:
        while True:
            message = await self.ws.receive()
            if message["type"] == "websocket.disconnect":
                raise ConnectionError("disconnected before hello")
            text = message.get("text")
            if text is None:
                continue
            data = json.loads(text)
            if data.get("type") == "hello":
                return data

    def _spawn(self, coro) -> None:
        task = asyncio.create_task(coro)
        self._background.add(task)
        task.add_done_callback(self._background.discard)

    async def _watchdog(self) -> None:
        limit = self.services.config.server.no_voice_close_s
        loop = asyncio.get_running_loop()
        while True:
            await asyncio.sleep(5)
            busy = self.speaking or (self._turn is not None and not self._turn.done())
            if busy:
                self.touch()
            elif loop.time() - self._last_activity > limit:
                log.info("[%s] no voice for %.0fs, closing", self.device_id, limit)
                await self.ws.close()
                return

    # ---------------------------------------------------------------- 收到的消息

    async def _on_text(self, text: str) -> None:
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            log.warning("[%s] bad JSON: %s", self.device_id, text[:200])
            return
        kind = data.get("type")
        if kind == "listen":
            self._on_listen(data)
        elif kind == "abort":
            log.info("[%s] abort", self.device_id)
            await self._cancel_turn()
        elif kind == "mcp":
            self.mcp.handle(data.get("payload") or {})
        elif kind == "hello":
            await self.send_json(messages.hello(self.session_id))
        else:
            log.debug("[%s] ignored message: %s", self.device_id, data)

    def _on_listen(self, data: dict[str, Any]) -> None:
        state = data.get("state")
        if state == "start":
            self._listening = True
            self._mode = data.get("mode") or "auto"
            self._manual_pcm.clear()
            self._vad.reset()
            self.touch()
        elif state == "stop":
            self._listening = False
            if self._mode == "manual" and self._manual_pcm:
                pcm = bytes(self._manual_pcm)
                self._manual_pcm.clear()
                self._start_turn(pcm=pcm)
        elif state == "detect":
            text = data.get("text", "")
            log.info("[%s] wake: %s", self.device_id, text)
            event = parse_wake_text(text)
            if event is not None:
                # 空闲时的身体事件：固件已经判断过冷却时间，这里直接主动说一句
                self._record_body_event(event)
                if event in EVENTS and EVENTS[event].instruction:
                    self._start_turn(instruction=EVENTS[event].instruction)

    def _on_mcp_notification(self, method: str, params: dict[str, Any]) -> None:
        if method != NOTIFICATION_METHOD:
            log.debug("[%s] ignored notification %s", self.device_id, method)
            return
        event = str(params.get("event", ""))
        if event not in EVENTS:
            log.info("[%s] unknown body event %r", self.device_id, event)
            return
        log.info("[%s] body event: %s", self.device_id, event)
        self._record_body_event(event)
        self.touch()
        spec = EVENTS[event]
        busy = self.speaking or (self._turn is not None and not self._turn.done())
        if spec.speak_in_conversation and spec.instruction and not busy:
            self._start_turn(instruction=spec.instruction)

    def _record_body_event(self, event: str) -> None:
        self._body_events.append((asyncio.get_running_loop().time(), event))
        self._body_events = self._body_events[-10:]

    def body_feelings(self) -> list[str]:
        now = asyncio.get_running_loop().time()
        feelings = []
        for t, event in self._body_events:
            if now - t <= BODY_FEELING_WINDOW_S and event in EVENTS:
                feelings.append(f"{int(now - t)} 秒前：{EVENTS[event].description}")
        return feelings

    def _on_audio(self, packet: bytes) -> None:
        if not self._listening or self.speaking:
            return
        try:
            pcm = self._decoder.decode(packet)
        except Exception as e:
            log.debug("[%s] opus decode failed: %r", self.device_id, e)
            return
        if self._mode == "manual":
            self._manual_pcm += pcm
            return
        utterance = self._vad.feed(pcm)
        if utterance:
            self.touch()
            self._start_turn(pcm=utterance)

    # ---------------------------------------------------------------- 一轮对话

    def _start_turn(self, pcm: bytes | None = None, instruction: str | None = None) -> None:
        if self._turn is not None and not self._turn.done():
            self._turn.cancel()  # 用户接着说了新的一句，旧的这轮作废
        self._turn = asyncio.create_task(self._run_turn(pcm, instruction))

    async def _cancel_turn(self) -> None:
        if self._turn is not None and not self._turn.done():
            self._turn.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._turn

    async def _run_turn(self, pcm: bytes | None, instruction: str | None) -> None:
        speaker = TtsSpeaker(self, self.services.tts)
        try:
            text = None
            if instruction is None:
                text = (await self.services.asr.transcribe(pcm or b"")).strip()
                if not text:
                    return
                log.info("[%s] 用户：%s", self.device_id, text)
                await self.send_json(messages.stt(self.session_id, text))
            await self.send_json(messages.emotion(self.session_id, "thinking"))

            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(self.mcp.ready.wait(), MCP_READY_WAIT_S)
            bridge = self.bridge if self.mcp.tools else None
            result = await self.services.agent.run(
                self.device_id, text, bridge, speaker, instruction=instruction, body_feelings=self.body_feelings()
            )
            log.info("[%s] 回答：%s %s", self.device_id, result.reply, result.tool_calls or "")
            await speaker.finish()
        except asyncio.CancelledError:
            await speaker.cancel()
            raise
        except LLMUnavailable as e:
            log.error("[%s] %s", self.device_id, e)
            await speaker.emotion("sad")
            await speaker.say("我现在连不上大脑了，稍后再试试吧。")
            await speaker.finish()
        except Exception:
            log.exception("[%s] turn failed", self.device_id)
            await speaker.cancel()

    def on_speech_finished(self) -> None:
        self.speaking = False
        self._vad.reset()  # 播放期间的回声不算


class TtsSpeaker:
    """Agent 的输出端：情绪直接发 llm 消息；句子排队合成，按 tts start / sentence_start / Opus / stop 发给设备。"""

    def __init__(self, session: Session, tts: TTS):
        self._session = session
        self._tts = tts
        self._queue: asyncio.Queue[str | None] = asyncio.Queue()
        self._worker: asyncio.Task | None = None

    async def emotion(self, name: str) -> None:
        await self._session.send_json(messages.emotion(self._session.session_id, name))

    async def say(self, sentence: str) -> None:
        if self._worker is None:
            self._worker = asyncio.create_task(self._run())
        await self._queue.put(sentence)

    async def finish(self) -> None:
        if self._worker is not None:
            await self._queue.put(None)
            await self._worker

    async def cancel(self) -> None:
        if self._worker is not None and not self._worker.done():
            self._worker.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._worker

    async def _run(self) -> None:
        session = self._session
        sid = session.session_id
        encoder = OpusEncoder(messages.DOWNLINK_SAMPLE_RATE)
        sender = PacedSender(session.send_audio)
        started = False
        try:
            while (sentence := await self._queue.get()) is not None:
                if not started:
                    started = True
                    session.speaking = True
                    await session.send_json(messages.tts(sid, "start"))
                await session.send_json(messages.tts(sid, "sentence_start", sentence))
                try:
                    async for pcm in self._tts.stream(sentence):
                        for packet in encoder.encode(pcm):
                            await sender.send(packet)
                    for packet in encoder.flush():
                        await sender.send(packet)
                except asyncio.CancelledError:
                    raise
                except Exception:
                    log.exception("TTS failed for %r", sentence)
        finally:
            if started:
                session.on_speech_finished()
                with contextlib.suppress(Exception):
                    await session.send_json(messages.tts(sid, "stop"))
