"""说话时被打断的判断：麦克风听到的是用户的话，还是喇叭里它自己的回声。

板子没有回声消除，喇叭的声音会被麦克风原样录进去。识别出来的字大部分都在它正在说的句子里，就当成回声。
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher

# 汉字一个字算一个，英文和数字一个词算一个
_TOKEN = re.compile(r"[a-z]+|[0-9]+|[一-鿿]")
# 回声和杂音常被识别成这些语气词（SenseVoice 还爱输出英文的 Oh.），不算用户说的内容
_FILLERS = frozenset("哦噢喔嗯啊呃额哎诶唉嘿呀哈呜汪") | {"oh", "uh", "um", "ah", "eh", "hmm", "mm", "yeah", "yes", "no", "ok", "okay", "the"}


def content_tokens(text: str) -> list[str]:
    return [t for t in _TOKEN.findall(text.lower()) if t not in _FILLERS]


def is_echo(heard: str, spoken: str, overlap: float) -> bool:
    """heard 是识别结果，spoken 是最近发给设备说的几句话。去掉语气词后少于 2 个字的也当成回声（多半是噪声）。"""
    heard_tokens = content_tokens(heard)
    if len(heard_tokens) < 2:
        return True
    spoken_tokens = content_tokens(spoken)
    if not spoken_tokens:
        return False
    blocks = SequenceMatcher(None, heard_tokens, spoken_tokens, autojunk=False).get_matching_blocks()
    return sum(block.size for block in blocks) / len(heard_tokens) >= overlap
