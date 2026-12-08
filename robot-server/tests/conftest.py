from __future__ import annotations

from typing import Any, AsyncIterator

import pytest

from agent.loop import Agent
from asr.base import Transcript
from audio.vad import VAD, EnergyModel
from config import Config, LLMProfile
from llm.router import LLMRouter
from memory.store import Memory
from protocol.session import Services


class StubASR:
    def __init__(self, text: str = "点个头"):
        self.text = text

    async def transcribe(self, pcm16k: bytes) -> Transcript:
        return Transcript(self.text)


class StubTTS:
    async def stream(self, text: str) -> AsyncIterator[bytes]:
        yield b"\x00\x00" * 2400  # 100ms 静音


class ScriptedLLM:
    """每次 stream 按顺序吐出下一轮的事件。"""

    name = "scripted"
    available = True
    profile = LLMProfile()
    first_token_timeout_s = None

    def __init__(self, rounds: list[list[Any]]):
        self.rounds = list(rounds)
        self.requests: list[tuple[list[dict], list[dict]]] = []

    async def stream(self, messages, tools):
        self.requests.append(([dict(m) for m in messages], tools))
        for event in self.rounds.pop(0):
            yield event


@pytest.fixture
def config(tmp_path) -> Config:
    cfg = Config()
    cfg.memory.path = str(tmp_path / "memory.sqlite3")
    cfg.firmware.dir = str(tmp_path / "firmware")
    cfg.vad.backend = "energy"
    return cfg


def make_services(config: Config, llm: ScriptedLLM, asr_text: str = "点个头") -> Services:
    agent = Agent(config.agent, LLMRouter(llm, None, 5), Memory(config.path(config.memory.path)))
    return Services(
        config=config,
        asr=StubASR(asr_text),
        tts=StubTTS(),
        agent=agent,
        vad_factory=lambda: VAD(config.vad, EnergyModel()),
    )
