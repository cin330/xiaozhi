"""一轮对话：拼提示词 → 流式生成 → 工具调用 → 分句交给 Speaker（设计框架 4.6）。

提示词按回答它的模型的档位拼（降级到本地模型时历史、示范给得少），结构见 agent/prompts.py。
大模型回 [silent] 表示这句话不是对它说的：不出声、不写记忆。
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from typing import Any, Protocol

from config import AgentConfig, LLMProfile
from llm.router import Build, LLMRouter, TextDelta, ToolCallDelta
from memory.store import Memory

from .prompts import heard, moment, pick_examples, system_prompt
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
    silent: bool = False


class Agent:
    def __init__(
        self,
        config: AgentConfig,
        llm: LLMRouter,
        memory: Memory,
        retriever: Retriever | None = None,
        examples: list[dict] | None = None,
    ):
        self._cfg = config
        self._llm = llm
        self._memory = memory
        self._retriever = retriever
        self._examples = examples or []  # 示范池，见 agent/examples.yaml

    async def run(
        self,
        device_id: str,
        user_text: str | None,
        bridge: ToolBridge | None,
        speaker: Speaker,
        instruction: str | None = None,
        body_feelings: list[str] | None = None,
        seed: str = "",
        overheard: list[str] | None = None,
    ) -> TurnResult:
        """user_text 是用户说的话；instruction 不为空时是身体事件引起的主动发言，不写进对话记忆。

        seed 决定抽哪几组示范，同一次会话传同一个（会话 ID），提示词前缀才不变。
        """
        query = instruction or user_text or ""
        knowledge = self._retriever.search(query) if (self._retriever and not instruction) else []
        current = moment(body_feelings=body_feelings, knowledge=knowledge, overheard=overheard)
        current += "\n" + (instruction or heard(query))
        extra: list[dict[str, Any]] = []  # 这一轮的工具调用和结果

        def build(profile: LLMProfile) -> list[dict[str, Any]]:
            examples = pick_examples(self._examples, profile.examples, seed or device_id)
            messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt(self._cfg, examples)}]
            messages += self._history(device_id, profile.history_turns)
            messages.append({"role": "user", "content": current})
            return messages + extra

        pipeline = TextPipeline(
            self._cfg.banned_phrases, self._cfg.max_sentences, self._cfg.strip_words, [self._cfg.name]
        )
        called: list[str] = []
        for round_index in range(self._cfg.max_tool_rounds + 1):
            # 最后一轮不再给工具，逼它把话说完
            tools = bridge.openai_tools() if bridge and round_index < self._cfg.max_tool_rounds else []
            round_text, calls = await self._stream_round(build, tools, pipeline, speaker)
            if not calls or pipeline.silent:
                break
            extra.append(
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
                extra.append({"role": "tool", "tool_call_id": c.id, "content": result})

        if pipeline.silent:
            log.info("[%s] 不接话：%s", device_id, query)
            return TurnResult("", called, silent=True)
        if pipeline.dropped:
            log.info("[%s] 没说出口：%s", device_id, " | ".join(pipeline.dropped))
        reply = "".join(pipeline.spoken)
        if not instruction and user_text:
            self._memory.append(device_id, "user", user_text)
            self._memory.append(device_id, "assistant", reply, pipeline.emotion)
        return TurnResult(reply, called)

    def _history(self, device_id: str, turns: int) -> list[dict[str, Any]]:
        messages = []
        for m in self._memory.recent(device_id, turns):
            if m["role"] == "user":
                messages.append({"role": "user", "content": heard(m["content"])})
            else:
                tag = f"[{m['emotion']}] " if m.get("emotion") else ""
                messages.append({"role": "assistant", "content": tag + m["content"]})
        return messages

    async def _stream_round(
        self, build: Build, tools: list[dict[str, Any]], pipeline: TextPipeline, speaker: Speaker
    ) -> tuple[str, list[_PendingCall]]:
        pipeline.begin_round()
        spoken_before = len(pipeline.spoken)
        pending: dict[int, _PendingCall] = {}
        async for event in self._llm.stream(build, tools):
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
