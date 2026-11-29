from __future__ import annotations

from config import ASRConfig

from .base import ASR


def create_asr(config: ASRConfig) -> ASR:
    if config.backend == "sensevoice":
        from .sensevoice import SenseVoiceASR

        return SenseVoiceASR(config)
    raise ValueError(f"未知的 ASR backend: {config.backend}")
