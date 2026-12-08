import asyncio

import pytest

from llm.router import LLMRouter, LLMUnavailable, TextDelta


class Slow:
    name = "slow"
    available = True

    async def stream(self, messages, tools):
        await asyncio.sleep(10)
        yield TextDelta("太慢了")


class Broken:
    name = "broken"
    available = True

    async def stream(self, messages, tools):
        raise RuntimeError("network down")
        yield  # pragma: no cover


class NoKey:
    name = "nokey"
    available = False

    async def stream(self, messages, tools):  # pragma: no cover
        yield TextDelta("不该被调用")


class Good:
    name = "good"
    available = True

    async def stream(self, messages, tools):
        yield TextDelta("你")
        yield TextDelta("好")


async def collect(router):
    return [e.text async for e in router.stream(lambda profile: [], [])]


@pytest.mark.parametrize("primary", [Broken(), NoKey()])
async def test_falls_back_on_error_or_missing_key(primary):
    assert await collect(LLMRouter(primary, Good(), 5)) == ["你", "好"]


async def test_falls_back_on_first_token_timeout():
    assert await collect(LLMRouter(Slow(), Good(), 0.1)) == ["你", "好"]


async def test_raises_when_all_fail():
    with pytest.raises(LLMUnavailable):
        await collect(LLMRouter(Broken(), Slow(), 0.1))


class Counting(Good):
    def __init__(self, inner):
        self.inner, self.calls = inner, 0
        self.name = inner.name

    @property
    def available(self):
        return True

    async def stream(self, messages, tools):
        self.calls += 1
        async for event in self.inner.stream(messages, tools):
            yield event


async def test_breaker_skips_primary_after_repeated_failures():
    primary, fallback = Counting(Broken()), Counting(Good())
    router = LLMRouter(primary, fallback, 5, breaker_failures=2, breaker_cooldown_s=60)
    for _ in range(4):
        assert await collect(router) == ["你", "好"]
    assert primary.calls == 2 and fallback.calls == 4
    assert router.breaker_open


async def test_breaker_reopens_after_one_failure_on_probation():
    primary, fallback = Counting(Broken()), Counting(Good())
    router = LLMRouter(primary, fallback, 5, breaker_failures=2, breaker_cooldown_s=0.05)
    await collect(router)
    await collect(router)
    await asyncio.sleep(0.1)
    assert not router.breaker_open
    await collect(router)  # 冷却结束先试一次主模型，失败就马上再熔断
    assert primary.calls == 3 and router.breaker_open


async def test_fallback_uses_its_own_first_token_timeout():
    class ColdStart(Good):
        name = "cold"
        first_token_timeout_s = 2

        async def stream(self, messages, tools):
            await asyncio.sleep(0.3)  # 本地模型冷加载
            yield TextDelta("到")

    assert await collect(LLMRouter(Broken(), ColdStart(), 0.1)) == ["到"]
