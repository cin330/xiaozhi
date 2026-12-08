"""十二的评测：用 tools/eval_cases.yaml 里的题问大模型，统计人设、格式、动作和“不接话”的效果。

    python tools/persona_eval.py                       # 用 config.yaml 的主模型
    python tools/persona_eval.py --provider local      # 只用某个模型（不降级）
    python tools/persona_eval.py --only gate           # 只跑闸门 + 不接话那部分
    python tools/persona_eval.py --temperature 1.0     # 临时换温度
    python tools/persona_eval.py --no-filter           # 关掉禁用词和句数上限，看大模型原本说了什么

不连设备：工具用 fake_device 里的同一份列表，调用一律返回“已开始执行”。记忆写到临时文件，不影响 data/ 里的真实记忆。
chat 每题单独问；gate 按真实记录的顺序回放成一整段对话：带历史，闸门没接或不接话的话按会话里的规则放进“刚才没理会的话”。
"""

from __future__ import annotations

import argparse
import asyncio
import dataclasses
import inspect
import re
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent.loop import Agent  # noqa: E402
from agent.prompts import load_examples  # noqa: E402
from agent.text import EMOTIONS  # noqa: E402
from agent.tool_bridge import to_openai_name, to_openai_tool  # noqa: E402
from config import load_config  # noqa: E402
from llm.router import LLMRouter, OpenAICompatLLM, TextDelta  # noqa: E402
from memory.store import Memory  # noqa: E402
from protocol.mcp_client import McpTool  # noqa: E402
from tools.fake_device import FAKE_TOOLS  # noqa: E402

try:
    from agent import gate
    from asr.base import Transcript
except ImportError:  # 闸门上线之前的代码：所有话都交给大模型
    gate = None

CASES = Path(__file__).resolve().parent / "eval_cases.yaml"
FORMULA = ("我只会", "我只知道", "能吃吗", "摸摸我", "听不懂")
TRAP_OK = ("记不", "不记得", "想不起", "忘", "不知道")
_TAG = re.compile(r"\s*[\[【]([^\]】]{1,12})[\]】]")
_STAGE = re.compile(r"[（(【*]")


class Recorder:
    """包一层大模型，记下每次原样输出的文字（过滤之前）。"""

    def __init__(self, llm):
        self._llm = llm
        self.name = llm.name
        self.profile = getattr(llm, "profile", None)
        self.raw: list[str] = []

    @property
    def available(self) -> bool:
        return self._llm.available

    async def stream(self, messages, tools):
        text = []
        self.raw.append("")
        async for event in self._llm.stream(messages, tools):
            if isinstance(event, TextDelta):
                text.append(event.text)
                self.raw[-1] = "".join(text)
            yield event

    def __getattr__(self, name):
        return getattr(self._llm, name)


class FakeBridge:
    def __init__(self) -> None:
        self.calls: list[str] = []
        self._names: dict[str, str] = {}

    def openai_tools(self) -> list[dict]:
        tools = []
        for t in FAKE_TOOLS:
            name = to_openai_name(t["name"])
            self._names[name] = t["name"]
            tools.append(to_openai_tool(McpTool(t["name"], t["description"], t["inputSchema"]), name))
        return tools

    async def call(self, name: str, arguments: str) -> str:
        self.calls.append(self._names.get(name, name).removeprefix("self.robot."))
        return "已开始执行"


class Collector:
    def __init__(self) -> None:
        self.sentences: list[str] = []
        self.emotions: list[str] = []

    async def emotion(self, name: str) -> None:
        self.emotions.append(name)

    async def say(self, sentence: str) -> None:
        self.sentences.append(sentence)


@dataclasses.dataclass
class Reply:
    spoken: str
    emotion: str
    raw: str
    tools: list[str]

    @property
    def silent(self) -> bool:
        return not self.spoken and not self.tools


async def ask(agent: Agent, recorder: Recorder, key: str, text: str, overheard: list[str] | None = None) -> Reply:
    speaker, bridge = Collector(), FakeBridge()
    start = len(recorder.raw)
    params = inspect.signature(agent.run).parameters
    kwargs = {"seed": key} if "seed" in params else {}
    if "overheard" in params:
        kwargs["overheard"] = overheard or []
    await agent.run(key, text, bridge, speaker, **kwargs)
    raw = " / ".join(r for r in recorder.raw[start:] if r.strip())
    return Reply("".join(speaker.sentences), speaker.emotions[0] if speaker.emotions else "", raw, bridge.calls)


def judge_gate(case: dict, cfg, since_attention_s: float) -> str:
    if gate is None:
        return "accept"
    transcript = Transcript(case["text"], lang=case.get("lang", "zh"), event="Speech")
    return gate.judge(transcript, cfg, since_attention_s)[0]


def pct(n: int, d: int) -> str:
    return f"{n}/{d}（{100 * n / d:.0f}%）" if d else "0/0"


async def run_chat(agent, recorder, cases) -> None:
    replies: dict[str, list[tuple[str, Reply]]] = defaultdict(list)
    for category, questions in cases.items():
        print(f"\n== {category}")
        for i, q in enumerate(questions):
            r = await ask(agent, recorder, f"eval-{category}-{i}", q)
            replies[category].append((q, r))
            flags = " ".join(f for f, on in [
                ("缺标签", not _has_tag(r.raw)), ("怪标签", _bad_tag(r.raw)), ("括号", _has_stage(r.raw)),
                ("不出声", r.silent),
            ] if on)
            print(f"  {q:<14} [{r.emotion}] {r.spoken} {r.tools or ''} {flags}")

    talk = [r for rs in replies.values() for _, r in rs if r.spoken]
    every = [r for rs in replies.values() for _, r in rs]
    print("\n== 统计（chat）")
    print(f"  缺情绪标签   {pct(sum(not _has_tag(r.raw) for r in talk), len(talk))}")
    print(f"  不认识的标签 {pct(sum(_bad_tag(r.raw) for r in every), len(every))}")
    print(f"  括号动作描写 {pct(sum(_has_stage(r.raw) for r in every), len(every))}（原文里有）")
    print(f"  带问号       {pct(sum('？' in r.spoken or '?' in r.spoken for r in talk), len(talk))}")
    print(f"  带“汪”       {pct(sum('汪' in r.spoken for r in talk), len(talk))}")
    print(f"  套路词       {pct(sum(any(w in r.spoken for w in FORMULA) for r in talk), len(talk))}  {FORMULA}")
    print(f"  平均字数     {sum(len(r.spoken) for r in talk) / max(1, len(talk)):.1f}")
    print(f"  不该不出声   {pct(sum(r.silent for r in every), len(every))}")
    actions = replies.get("动作", [])
    print(f"  动作题调了工具 {pct(sum(bool(r.tools) for _, r in actions), len(actions))}")
    traps = replies.get("陷阱", [])
    print(f"  陷阱题说记不清 {pct(sum(any(w in r.spoken for w in TRAP_OK) for _, r in traps), len(traps))}（其余要人工看有没有编）")


async def run_gate(agent, recorder, cases, gate_cfg) -> None:
    print("\n== 闸门 + 不接话（gate，按记录顺序回放）")
    stats = {"noise": defaultdict(int), "talk": defaultdict(int)}
    # 模拟时钟：gap_s 是原记录里离上一句回答的秒数。新系统不接话时注意力窗口不会刷新，
    # 所以闸门用的是“离十二上次真正开口（或唤醒）过了多久”，比直接用 gap_s 更接近上线后的情况
    clock, attention, overheard = 0.0, 0.0, []  # overheard: (时间, 话)
    for case in cases:
        clock += max(case["gap_s"], 3)
        if case["gap_s"] == 0:  # 刚唤醒：新的一次会话
            overheard, attention = [], clock
        recent = [t for at, t in overheard if clock - at <= 60][-3:]
        verdict = judge_gate(case, gate_cfg, clock - attention)
        if verdict == "accept":
            r = await ask(agent, recorder, "gate-replay", case["text"], recent)
            outcome = "silent" if r.silent else "reply"
            shown = r.spoken or r.raw
            if outcome == "reply":
                attention = clock + 2  # 说完大约 2 秒
        else:
            outcome, shown = f"gate-{verdict}", ""
        if outcome in ("silent", "gate-unclear"):
            overheard.append((clock, case["text"]))
        stats[case["label"]][outcome] += 1
        wrong = (case["label"] == "noise") == (outcome == "reply")
        print(f"  {'✗' if wrong else ' '} {case['label']:<5} {outcome:<13} {case['text'][:24]:<26} {shown}")

    for label, want in (("noise", "拦下"), ("talk", "接话")):
        s = stats[label]
        total = sum(s.values())
        stopped = total - s["reply"]
        good = stopped if label == "noise" else s["reply"]
        detail = "，".join(f"{k} {v}" for k, v in sorted(s.items()))
        print(f"  {label}：应该{want}，做对 {pct(good, total)}（{detail}）")


def _has_tag(raw: str) -> bool:
    m = _TAG.match(raw)
    return bool(m) and m.group(1).strip().lower() in (*EMOTIONS, "silent")


def _bad_tag(raw: str) -> bool:
    m = _TAG.match(raw)
    return bool(m) and m.group(1).strip().lower() not in (*EMOTIONS, "silent")


def _has_stage(raw: str) -> bool:
    return bool(_STAGE.search(_TAG.sub("", raw, count=1)))


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", help="只用这个模型，不降级；默认按 config.yaml 的主模型")
    parser.add_argument("--temperature", type=float)
    parser.add_argument("--only", choices=["chat", "gate"])
    parser.add_argument("--no-filter", action="store_true", help="关掉禁用词和句数上限")
    args = parser.parse_args()

    config = load_config()
    agent_cfg = config.agent
    if args.no_filter:
        agent_cfg = dataclasses.replace(agent_cfg, banned_phrases=[], max_sentences=0)
    name = args.provider or config.llm.primary
    provider = config.llm.providers[name]
    temperature = args.temperature if args.temperature is not None else config.llm.temperature
    recorder = Recorder(OpenAICompatLLM(name, provider, temperature))
    timeout = getattr(provider, "first_token_timeout_s", None) or config.llm.first_token_timeout_s
    print(f"模型 {name}（{provider.model}），温度 {temperature}")

    cases = yaml.safe_load(CASES.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        examples = load_examples(config.path(config.agent.examples_file))
        agent = Agent(agent_cfg, LLMRouter(recorder, None, timeout), Memory(Path(tmp) / "m.sqlite3"), examples=examples)
        if args.only != "gate":
            await run_chat(agent, recorder, cases["chat"])
        if args.only != "chat":
            await run_gate(agent, recorder, cases["gate"], getattr(config, "gate", None))


if __name__ == "__main__":
    asyncio.run(main())
