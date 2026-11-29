"""FunASR SenseVoice，本地运行。需要装可选依赖：pip install -e '.[asr]'。"""

from __future__ import annotations

import asyncio
import logging
import threading

import numpy as np

from config import ASRConfig

log = logging.getLogger(__name__)


class SenseVoiceASR:
    def __init__(self, config: ASRConfig):
        from funasr import AutoModel

        log.info("Loading SenseVoice model %s on %s", config.model, config.device)
        self._model = AutoModel(model=config.model, device=config.device, disable_update=True)
        self._lock = threading.Lock()  # 模型不保证线程安全，同一时间只跑一个

    async def transcribe(self, pcm16k: bytes) -> str:
        return await asyncio.to_thread(self._run, pcm16k)

    def _run(self, pcm16k: bytes) -> str:
        from funasr.utils.postprocess_utils import rich_transcription_postprocess

        audio = np.frombuffer(pcm16k, dtype=np.int16).astype(np.float32) / 32768.0
        with self._lock:
            result = self._model.generate(input=audio, cache={}, language="auto", use_itn=True)
        if not result:
            return ""
        return rich_transcription_postprocess(result[0].get("text", "")).strip()
