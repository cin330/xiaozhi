"""DeepSeek 和 Ollama 本地 Qwen 共用一个 openai 客户端，只靠配置切换（方案第五节）。

降级规则：主模型报错或 first_token_timeout_s 秒内没给出第一个字（或第一个工具调用），就用备用模型重做这一轮。
第一个字到达之前还没有内容送去 TTS，所以切换不会出现半句话；拿到第一个字之后不再切换。
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any, AsyncIterator, Protocol

from config import LLMConfig, LLMProvider

log = logging.getLogger(__name__)


@dataclass
class TextDelta:
    text: str


@dataclass
class ToolCallDelta:
    index: int
    id: str | None
    name: str | None
    arguments: str


Event = TextDelta | ToolCallDelta


class LLM(Protocol):
    name: str

    @property
    def available(self) -> bool: ...

    def stream(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> AsyncIterator[Event]: ...


class LLMUnavailable(Exception):
    pass


class OpenAICompatLLM:
    def __init__(self, name: str, provider: LLMProvider, temperature: float):
        from openai import AsyncOpenAI

        self.name = name
        self._provider = provider
        self._api_key = provider.resolve_api_key()
        self._temperature = temperature
        self._client = AsyncOpenAI(
            base_url=provider.base_url, api_key=self._api_key or "missing", timeout=60, max_retries=0
        )

    @property
    def available(self) -> bool:
        return bool(self._api_key)

    async def stream(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> AsyncIterator[Event]:
        kwargs: dict[str, Any] = {
            "model": self._provider.model,
            "messages": messages,
            "stream": True,
            "temperature": self._temperature,
        }
        if tools:
            kwargs["tools"] = tools
        if self._provider.extra_body:
            kwargs["extra_body"] = self._provider.extra_body
        response = await self._client.chat.completions.create(**kwargs)
        async for chunk in response:
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            if delta.content:
                yield TextDelta(delta.content)
            for call in delta.tool_calls or []:
                function = call.function
                yield ToolCallDelta(
                    index=call.index,
                    id=call.id,
                    name=function.name if function else None,
                    arguments=(function.arguments if function else None) or "",
                )


class LLMRouter:
    def __init__(self, primary: LLM, fallback: LLM | None, first_token_timeout_s: float):
        self._candidates = [llm for llm in (primary, fallback) if llm is not None]
        self._timeout = first_token_timeout_s

    async def stream(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> AsyncIterator[Event]:
        last_error: BaseException | None = None
        for llm in self._candidates:
            if not llm.available:
                log.warning("LLM %s has no API key, skipping", llm.name)
                continue
            events = llm.stream(messages, tools).__aiter__()
            try:
                first = await asyncio.wait_for(events.__anext__(), self._timeout)
            except StopAsyncIteration:
                return
            except Exception as e:  # 超时、网络错误、接口报错都降级
                log.warning("LLM %s failed before first token: %r", llm.name, e)
                last_error = e
                await _close(events)
                continue
            if llm is not self._candidates[0]:
                log.info("Answered by fallback LLM %s", llm.name)
            yield first
            async for event in events:
                yield event
            return
        raise LLMUnavailable(f"没有可用的大模型：{last_error!r}")


async def _close(events: AsyncIterator[Event]) -> None:
    aclose = getattr(events, "aclose", None)
    if aclose is not None:
        try:
            await aclose()
        except Exception:
            pass


def create_router(config: LLMConfig) -> LLMRouter:
    def make(name: str) -> LLM | None:
        if not name:
            return None
        provider = config.providers.get(name)
        if provider is None:
            raise ValueError(f"llm.providers 里没有 {name}")
        return OpenAICompatLLM(name, provider, config.temperature)

    primary = make(config.primary)
    assert primary is not None, "llm.primary 不能为空"
    return LLMRouter(primary, make(config.fallback), config.first_token_timeout_s)
