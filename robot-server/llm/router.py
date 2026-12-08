"""DeepSeek 和 Ollama 本地 Qwen 共用一个 openai 客户端，只靠配置切换（方案第五节）。

降级规则：主模型报错或 first_token_timeout_s 秒内没给出第一个字（或第一个工具调用），就用备用模型重做这一轮。
第一个字到达之前还没有内容送去 TTS，所以切换不会出现半句话；拿到第一个字之后不再切换。
提示词由调用方按模型的档位（LLMProfile）拼：降级时按备用模型的档位重新拼一份。

熔断：主模型连续失败 breaker_failures 次，接下来 breaker_cooldown_s 秒直接用备用模型，并在后台预加载它；
冷却结束后先试一次主模型，还失败就马上再熔断。
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from typing import Any, AsyncIterator, Callable, Protocol

from config import LLMConfig, LLMProfile, LLMProvider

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
    profile: LLMProfile
    first_token_timeout_s: float | None

    @property
    def available(self) -> bool: ...

    def stream(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> AsyncIterator[Event]: ...


class LLMUnavailable(Exception):
    pass


# 按模型档位拼出这一轮要发的消息
Build = Callable[[LLMProfile], list[dict[str, Any]]]


class OpenAICompatLLM:
    def __init__(self, name: str, provider: LLMProvider, temperature: float):
        from openai import AsyncOpenAI

        self.name = name
        self.profile = provider.profile
        self.first_token_timeout_s = provider.first_token_timeout_s
        self._provider = provider
        self._api_key = provider.resolve_api_key()
        self._temperature = provider.temperature if provider.temperature is not None else temperature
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
        if self.profile.max_tokens:
            kwargs["max_tokens"] = self.profile.max_tokens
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


    async def warm(self) -> None:
        """让本地模型先加载进显存：Ollama 收到请求才加载，冷启动要好几秒。"""
        kwargs: dict[str, Any] = {"extra_body": self._provider.extra_body} if self._provider.extra_body else {}
        try:
            await self._client.chat.completions.create(
                model=self._provider.model, messages=[{"role": "user", "content": "你好"}], max_tokens=1, **kwargs
            )
            log.info("LLM %s warmed up", self.name)
        except Exception as e:
            log.warning("LLM %s warm-up failed: %r", self.name, e)


class LLMRouter:
    def __init__(
        self,
        primary: LLM,
        fallback: LLM | None,
        first_token_timeout_s: float,
        breaker_failures: int = 2,
        breaker_cooldown_s: float = 300,
    ):
        self._primary = primary
        self._fallback = fallback
        self._timeout = first_token_timeout_s
        self._breaker_failures = breaker_failures
        self._breaker_cooldown_s = breaker_cooldown_s
        self._failures = 0
        self._open_until = 0.0
        self._probation = False  # 刚熔断过：主模型再失败一次就马上熔断
        self._tasks: set[asyncio.Task] = set()

    @property
    def breaker_open(self) -> bool:
        return time.monotonic() < self._open_until

    def _order(self) -> list[LLM]:
        if self._fallback is None:
            return [self._primary]
        if self.breaker_open:
            return [self._fallback, self._primary]
        return [self._primary, self._fallback]

    async def stream(self, build: Build, tools: list[dict[str, Any]]) -> AsyncIterator[Event]:
        last_error: BaseException | None = None
        for llm in self._order():
            if not llm.available:
                log.warning("LLM %s has no API key, skipping", llm.name)
                continue
            timeout = getattr(llm, "first_token_timeout_s", None) or self._timeout
            events = llm.stream(build(getattr(llm, "profile", None) or LLMProfile()), tools).__aiter__()
            try:
                first = await asyncio.wait_for(events.__anext__(), timeout)
            except StopAsyncIteration:
                self._succeeded(llm)
                return
            except Exception as e:  # 超时、网络错误、接口报错都降级
                log.warning("LLM %s failed before first token: %r", llm.name, e)
                last_error = e
                await _close(events)
                self._failed(llm)
                continue
            self._succeeded(llm)
            if llm is not self._primary:
                log.info("Answered by fallback LLM %s", llm.name)
            yield first
            async for event in events:
                yield event
            return
        raise LLMUnavailable(f"没有可用的大模型：{last_error!r}")

    def _succeeded(self, llm: LLM) -> None:
        if llm is self._primary:
            self._failures = 0
            self._probation = False

    def _failed(self, llm: LLM) -> None:
        if llm is not self._primary or self._fallback is None:
            return
        self._failures += 1
        if self._probation or self._failures >= self._breaker_failures:
            self._failures = 0
            self._probation = True
            self._open_until = time.monotonic() + self._breaker_cooldown_s
            log.warning("LLM %s 连续失败，接下来 %.0f 秒直接用 %s", llm.name, self._breaker_cooldown_s, self._fallback.name)
            warm = getattr(self._fallback, "warm", None)
            if warm is not None:
                task = asyncio.create_task(warm())
                self._tasks.add(task)
                task.add_done_callback(self._tasks.discard)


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
    return LLMRouter(
        primary, make(config.fallback), config.first_token_timeout_s, config.breaker_failures, config.breaker_cooldown_s
    )
