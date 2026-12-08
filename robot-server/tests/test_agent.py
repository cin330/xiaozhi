"""Agent 拼提示词、记忆和不接话。"""

from agent.loop import Agent
from agent.prompts import pick_examples
from config import AgentConfig, LLMProfile
from llm.router import LLMRouter, TextDelta
from memory.store import Memory
from tests.conftest import ScriptedLLM

POOL = [
    {"tag": "不接话", "pin": True, "user": "你们定吧", "reply": "[silent]"},
    {"tag": "日常", "user": "你乖不乖", "reply": "[happy] 乖！"},
    {"tag": "日常", "user": "你困不困", "reply": "[sleepy] 有点。"},
    {"tag": "知识", "user": "三加五", "reply": "[thinking] 八？"},
    {"tag": "情绪", "user": "好烦", "reply": "[sad] 我陪你。"},
]


class Speaker:
    def __init__(self):
        self.emotions, self.sentences = [], []

    async def emotion(self, name):
        self.emotions.append(name)

    async def say(self, sentence):
        self.sentences.append(sentence)


def make_agent(llm, examples=POOL):
    return Agent(AgentConfig(name="十二", owner="小航"), LLMRouter(llm, None, 5), Memory(":memory:"), examples=examples)


def test_pick_examples_pins_first_and_is_stable_per_seed():
    a = pick_examples(POOL, 3, "s1")
    assert a[0]["tag"] == "不接话" and len(a) == 3
    assert len({e["tag"] for e in a}) == 3  # 不同分类轮流抽
    assert pick_examples(POOL, 3, "s1") == a


async def test_examples_go_into_system_prompt_not_history():
    llm = ScriptedLLM([[TextDelta("[happy]在呢！")]])
    await make_agent(llm).run("dev", "你好", None, Speaker(), seed="s1")
    messages = llm.requests[0][0]
    assert [m["role"] for m in messages] == ["system", "user"]
    assert "不是真的发生过" in messages[0]["content"] and "【听到】你们定吧 → [silent]" in messages[0]["content"]
    assert messages[1]["content"].startswith("【此刻】") and messages[1]["content"].endswith("【听到】你好")


async def test_history_keeps_emotion_tags():
    llm = ScriptedLLM([[TextDelta("我在呢。")], [TextDelta("[sad]好吧。")], [TextDelta("[happy]嗯！")]])
    agent = make_agent(llm)
    await agent.run("dev", "你在吗", None, Speaker())
    await agent.run("dev", "我走了", None, Speaker())
    await agent.run("dev", "回来啦", None, Speaker())
    history = llm.requests[2][0][1:-1]
    assert history == [
        {"role": "user", "content": "【听到】你在吗"},
        {"role": "assistant", "content": "[neutral] 我在呢。"},  # 没写标签的按 neutral 记
        {"role": "user", "content": "【听到】我走了"},
        {"role": "assistant", "content": "[sad] 好吧。"},
    ]


async def test_silent_turn_not_spoken_or_remembered():
    llm = ScriptedLLM([[TextDelta("[silent]")]])
    agent = make_agent(llm)
    speaker = Speaker()
    result = await agent.run("dev", "然后我一看现在网上还卖三百", None, speaker)
    assert result.silent and result.reply == ""
    assert speaker.sentences == [] and speaker.emotions == ["neutral"]
    assert agent._memory.recent("dev", 10) == []


async def test_fallback_gets_its_own_profile():
    class Broken(ScriptedLLM):
        async def stream(self, messages, tools):
            raise RuntimeError("down")
            yield  # pragma: no cover

    primary = Broken([])
    primary.profile = LLMProfile(history_turns=30, examples=4)
    fallback = ScriptedLLM([[TextDelta("[happy]在！")]])
    fallback.profile = LLMProfile(history_turns=1, examples=1)
    memory = Memory(":memory:")
    for i in range(3):
        memory.append("dev", "user", f"第{i}句")
        memory.append("dev", "assistant", "嗯", "happy")
    agent = Agent(AgentConfig(), LLMRouter(primary, fallback, 5), memory, examples=POOL)
    await agent.run("dev", "你好", None, Speaker())
    messages = fallback.requests[0][0]
    assert len(messages) == 1 + 2 + 1  # system + 1 轮历史 + 这句
    assert messages[0]["content"].count(" → ") == 1  # 只抽了 1 组示范
