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
    return [e.text async for e in router.stream([], [])]


@pytest.mark.parametrize("primary", [Broken(), NoKey()])
async def test_falls_back_on_error_or_missing_key(primary):
    assert await collect(LLMRouter(primary, Good(), 5)) == ["你", "好"]


async def test_falls_back_on_first_token_timeout():
    assert await collect(LLMRouter(Slow(), Good(), 0.1)) == ["你", "好"]


async def test_raises_when_all_fail():
    with pytest.raises(LLMUnavailable):
        await collect(LLMRouter(Broken(), Slow(), 0.1))
