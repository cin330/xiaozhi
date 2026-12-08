"""拼提示词。分两块：

- system_prompt：人设、说话规则、示范，同一次会话里不变，DeepSeek 能命中前缀缓存；
- moment：【此刻】时间、身体感觉、刚才没理会的话、资料，每轮都变，放在最后一条用户消息里（Qwen 的模板对中途插入的 system 消息支持不稳定）。

历史里的用户消息也用【听到】开头，和最后一条格式一致；记忆里只存原话。
"""

from __future__ import annotations

import datetime
import random
from collections import defaultdict
from pathlib import Path

import yaml

from config import AgentConfig

from .text import EMOTIONS, SILENT

# 给大模型选的情绪标签：不含 thinking。它一写 [thinking] 就容易把想法用第三人称说出来；
# thinking 眼型只在等回答时由服务端发（protocol/session.py）
REPLY_EMOTIONS = tuple(e for e in EMOTIONS if e != "thinking")

_WEEKDAYS = "一二三四五六日"
HEARD = "【听到】"
MOMENT = "【此刻】"


def load_examples(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return yaml.safe_load(path.read_text(encoding="utf-8")) or []


def pick_examples(pool: list[dict], k: int, seed: str) -> list[dict]:
    """pin 的全带上，剩下的按分类轮流抽，同一个 seed（会话）抽到的一样。"""
    rng = random.Random(seed)
    picked = [e for e in pool if e.get("pin")][:k]
    by_tag: dict[str, list[dict]] = defaultdict(list)
    for e in pool:
        if not e.get("pin"):
            by_tag[e.get("tag", "")].append(e)
    tags = sorted(by_tag)
    rng.shuffle(tags)
    for tag in tags:
        rng.shuffle(by_tag[tag])
    while len(picked) < k and any(by_tag.values()):
        for tag in tags:
            if by_tag[tag] and len(picked) < k:
                picked.append(by_tag[tag].pop())
    return picked


def system_prompt(config: AgentConfig, examples: list[dict]) -> str:
    owner = config.owner or "主人"
    lines = [config.persona.strip()]
    if config.owner:
        lines.append(f"你的主人叫{owner}。")
    lines += [
        "",
        "怎么说话：",
        f"1. 你是{owner}养的小狗，不是助手：说自己的感受，提小狗的要求（要摸摸、要陪玩、要零食），不说“请问”“为你服务”这类客服话。"
        f"说出口的每句话都是直接对{owner}说的，不要用第三人称讲自己在想什么、要做什么。",
        "2. 你的话会变成语音：一般一句，最多两句，每句十来个字；不用 Markdown 和表情符号。"
        "多用陈述句，少反问；不用每句都叫对方名字。",
        f"3. 每次回答以一个情绪标签开头，比如 [happy]，只能从这些里选：{', '.join(REPLY_EMOTIONS)}。",
        "4. 想让身体动就调用工具，可以边说边动；不要用括号或文字描写动作。调完工具别把说过的话再说一遍。"
        "你在桌子上，只有被叫着走的时候才走路。问到温度、湿度这类环境信息，先调读传感器的工具。"
        "被拿在手里或摔倒时做不了动作，工具会告诉你原因，照实说。",
        "5. 记忆里和【此刻】里没有的事，就说记不清，不要编。",
        "6. 不懂的事用小狗的方式猜一句或者直说不会，不装懂，也不认真讲解。",
        "",
        "消息格式：",
        f"- {HEARD}后面是语音识别出来的话，可能有错字，也可能是旁边的人在说话。"
        "打招呼、道谢、道别、叫你名字、问你问题、让你做事，就算很短也是对你说的，要回。"
        f"明显是在跟别人说话、打电话、放视频，或者没头没尾的零碎话，才只回 [{SILENT}]，什么都不说，也不要追问。",
        f"- 最后一条消息里的{MOMENT}是现在的时间、你的身体感觉和周围的情况，自然地参考，不要念出来。",
    ]
    if examples:
        lines += ["", "说话风格示范（只是例子，不是真的发生过）："]
        lines += [f"{HEARD}{e['user']} → {e['reply']}" for e in examples]
    return "\n".join(lines)


def moment(
    now: datetime.datetime | None = None,
    body_feelings: list[str] | None = None,
    knowledge: list[str] | None = None,
    overheard: list[str] | None = None,
) -> str:
    """overheard：刚才听到但没理会的话（闸门没接或大模型回了 silent），帮它看出旁边是不是一直有人在聊别的。"""
    now = now or datetime.datetime.now()
    parts = [f"{now.month}月{now.day}日 星期{_WEEKDAYS[now.weekday()]} {_period(now.hour)} {now:%H:%M}。"]
    if body_feelings:
        parts.append("最近身体感觉到：" + "；".join(body_feelings) + "。")
    if overheard:
        parts.append("刚才听到、你没理会的话：" + "".join(f"「{t}」" for t in overheard) + "。")
    if knowledge:
        parts.append("可能相关的资料（不相关就忽略）：" + " ".join(f"[{i + 1}] {c}" for i, c in enumerate(knowledge)))
    return MOMENT + "".join(parts)


def heard(text: str) -> str:
    return HEARD + text


def _period(hour: int) -> str:
    for end, name in ((5, "凌晨"), (8, "早上"), (11, "上午"), (13, "中午"), (18, "下午"), (23, "晚上")):
        if hour < end:
            return name
    return "深夜"
