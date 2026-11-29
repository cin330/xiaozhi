from __future__ import annotations

from config import TTSConfig

from .base import TTS


def create_tts(config: TTSConfig) -> TTS:
    if config.backend == "edge":
        from .edge import EdgeTTS

        return EdgeTTS(config)
    raise ValueError(f"未知的 TTS backend: {config.backend}")
