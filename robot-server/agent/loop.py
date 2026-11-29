"""一轮对话：拼提示词 → 流式生成 → 工具调用 → 分句交给 Speaker（设计框架 4.6）。"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from typing import Any, Protocol

from config import AgentConfig
from llm.router import LLMRouter, TextDelta, ToolCallDelta
from memory.store import Memory

from .prompts import system_prompt
from .text import TextPipeline
from .tool_bridge import ToolBridge

log = logging.getLogger(__name__)


class Speaker(Protocol):
    async def emotion(self, name: str) -> None: ...

    async def say(self, sentence: str) -> None: ...


class Retriever(Protocol):
    def search(self, query: str) -> list[str]: ...


@dataclass
class _PendingCall:
    id: str = ""
    name: str = ""
    arguments: str = ""


@dataclass
class TurnResult:
    reply: str
    tool_calls: list[str] = field(default_factory=list)


class Agent:
    def __init__(self, config: AgentConfig, llm: LLMRouter, memory: Memory, retriever: Retriever | None = None):
        self._cfg = config
        self._llm = llm
        self._memory = memory
        self._retriever = retriever

    async def run(
        self,
        device_id: str,
        user_text: str | None,
        bridge: ToolBridge | None,
        speaker: Speaker,
        instruction: str | None = None,
        body_feelings: list[str] | None = None,
    ) -> TurnResult:
        """user_text 是用户说的话；instruction 不为空时是身体事件引起的主动发言，不写进对话记忆。"""
        query = instruction or user_text or ""
        knowledge = self._retriever.search(query) if (self._retriever and not instruction) else []
        prompt = system_prompt(self._cfg, knowledge, body_feelings=body_feelings)
        messages: list[dict[str, Any]] = [{"role": "system", "content": prompt}]
        messages += self._memory.recent(device_id, self._cfg.history_turns)
        messages.append({"role": "user", "content": query})

        pipeline = TextPipeline()
        called: list[str] = []
        for round_index in range(self._cfg.max_tool_rounds + 1):
            # 最后一轮不再给工具，逼它把话说完
            tools = bridge.openai_tools() if bridge and round_index < self._cfg.max_tool_rounds else []
            round_text, calls = await self._stream_round(messages, tools, pipeline, speaker)
            if not calls:
                break
            messages.append(
                {
                    "role": "assistant",
                    "content": round_text or None,
                    "tool_calls": [
                        {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.arguments}}
                        for c in calls
                    ],
                }
            )
            for c in calls:
                result = await bridge.call(c.name, c.arguments) if bridge else "没有可用的工具"
                called.append(c.name)
                messages.append({"role": "tool", "tool_call_id": c.id, "content": result})

        reply = "".join(pipeline.spoken)
        if not instruction and user_text:
            self._memory.append(device_id, "user", user_text)
            self._memory.append(device_id, "assistant", reply)
        return TurnResult(reply, called)

    async def _stream_round(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]], pipeline: TextPipeline, speaker: Speaker
    ) -> tuple[str, list[_PendingCall]]:
        pipeline.begin_round()
        spoken_before = len(pipeline.spoken)
        pending: dict[int, _PendingCall] = {}
        async for event in self._llm.stream(messages, tools):
            if isinstance(event, TextDelta):
                await _deliver(pipeline.feed(event.text), speaker)
            elif isinstance(event, ToolCallDelta):
                call = pending.setdefault(event.index, _PendingCall())
                if event.id:
                    call.id = event.id
                if event.name:
                    call.name += event.name
                call.arguments += event.arguments
        await _deliver(pipeline.flush(), speaker)

        calls = [c for _, c in sorted(pending.items()) if c.name]
        for c in calls:
            if not c.id:
                c.id = f"call_{uuid.uuid4().hex[:12]}"
        return "".join(pipeline.spoken[spoken_before:]), calls


async def _deliver(items: list[tuple[str, str]], speaker: Speaker) -> None:
    for kind, value in items:
        if kind == "emotion":
            await speaker.emotion(value)
        else:
            await speaker.say(value)
