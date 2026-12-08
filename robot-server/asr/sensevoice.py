"""FunASR SenseVoice，本地运行。需要装可选依赖：pip install -e '.[asr]'。"""

from __future__ import annotations

import asyncio
import logging
import re
import threading

import numpy as np

from config import ASRConfig

from .base import Transcript

log = logging.getLogger(__name__)

# 原始输出形如 <|zh|><|NEUTRAL|><|Speech|><|withitn|>今天天气不错。
_TAG = re.compile(r"<\|([^|]*)\|>")
_LANGS = {"zh", "en", "yue", "ja", "ko", "nospeech"}
_EMOTIONS = {"HAPPY", "SAD", "ANGRY", "NEUTRAL", "FEARFUL", "DISGUSTED", "SURPRISED", "EMO_UNKNOWN"}


def parse(raw: str) -> Transcript:
    """拆出语种、情绪、事件标签；有多段时取第一段的标签，文字拼起来。"""
    lang = emotion = event = ""
    for tag in _TAG.findall(raw):
        if tag in _LANGS:
            lang = lang or tag
        elif tag in _EMOTIONS:
            emotion = emotion or tag
        elif tag not in ("withitn", "woitn"):
            event = event or tag
    return Transcript(_TAG.sub("", raw).strip(), lang, emotion, event)


class SenseVoiceASR:
    def __init__(self, config: ASRConfig):
        from funasr import AutoModel

        log.info("Loading SenseVoice model %s on %s", config.model, config.device)
        self._model = AutoModel(model=config.model, device=config.device, disable_update=True)
        self._lock = threading.Lock()  # 模型不保证线程安全，同一时间只跑一个

    async def transcribe(self, pcm16k: bytes) -> Transcript:
        return await asyncio.to_thread(self._run, pcm16k)

    def _run(self, pcm16k: bytes) -> Transcript:
        audio = np.frombuffer(pcm16k, dtype=np.int16).astype(np.float32) / 32768.0
        with self._lock:
            result = self._model.generate(input=audio, cache={}, language="auto", use_itn=True)
        if not result:
            return Transcript("")
        return parse(result[0].get("text", ""))
