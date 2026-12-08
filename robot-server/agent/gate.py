"""闸门：识别结果进对话之前先用规则过一遍，挡住噪声、外语和旁人说的零碎话。

只做确定的判断，不调大模型。挡下的话不进对话、不写记忆，只记日志。
长一点的旁人对话（打电话、跟别人聊天）规则分不出来，交给大模型回 [silent]（见 agent/prompts.py）。

结果：
- accept：交给大模型；
- drop：丢掉；
- unclear：注意力窗口外的短话，没叫名字、没有“你”、也不是问句，可能是在叫它也可能不是，眼睛动一下，不说话。
"""

from __future__ import annotations

from asr.base import Transcript
from config import GateConfig

from .echo import content_tokens


def judge(t: Transcript, cfg: GateConfig, since_attention_s: float | None) -> tuple[str, str]:
    """since_attention_s：离上次唤醒、按键或十二说完话过了多少秒，None 表示这次连接里还没有过。返回 (结果, 原因)。"""
    if not cfg.enabled:
        return "accept", ""
    if t.lang == "nospeech":
        return "drop", "没有人声"
    if t.event and t.event in cfg.drop_events:
        return "drop", f"声音事件 {t.event}"
    if t.lang and cfg.languages and t.lang not in cfg.languages:
        return "drop", f"语种 {t.lang}"
    count = len(content_tokens(t.text))
    if count < cfg.min_chars:
        return "drop", "太短"
    if since_attention_s is not None and since_attention_s <= cfg.attention_window_s:
        return "accept", ""
    if any(w in t.text for w in cfg.name_words):
        return "accept", ""
    if "你" in t.text or t.text.rstrip("。. ").endswith(("？", "?")):
        return "accept", ""  # 像是在跟谁说话，交给大模型判断是不是对它说的
    if count >= cfg.outside_window_min_chars:
        return "accept", ""
    return "unclear", "窗口外的短话"
