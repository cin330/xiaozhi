"""判断一句话什么时候说完（auto 模式下由服务端决定）。

SileroVAD 直接用 onnxruntime 跑 silero_vad.onnx（v5，16kHz 每次 512 个采样），不依赖 torch。
模型文件第一次用时从 snakers4/silero-vad 仓库下载到 config.vad.model_path。
EnergyVAD 只看音量，没有模型时调试用。
"""

from __future__ import annotations

import logging
import urllib.request
from pathlib import Path

import numpy as np

from config import VADConfig

log = logging.getLogger(__name__)

SAMPLE_RATE = 16000
CHUNK = 512  # 32ms
SILERO_URL = "https://github.com/snakers4/silero-vad/raw/master/src/silero_vad/data/silero_vad.onnx"


class SpeechProbability:
    def __call__(self, chunk: np.ndarray) -> float:  # chunk: float32，长度 CHUNK
        raise NotImplementedError

    def reset(self) -> None:
        pass


class SileroModel(SpeechProbability):
    def __init__(self, model_path: Path):
        import onnxruntime

        if not model_path.is_file():
            model_path.parent.mkdir(parents=True, exist_ok=True)
            log.info("Downloading Silero VAD model to %s", model_path)
            urllib.request.urlretrieve(SILERO_URL, model_path)
        options = onnxruntime.SessionOptions()
        options.inter_op_num_threads = 1
        options.intra_op_num_threads = 1
        self._session = onnxruntime.InferenceSession(str(model_path), options, providers=["CPUExecutionProvider"])
        self.reset()

    def reset(self) -> None:
        self._state = np.zeros((2, 1, 128), dtype=np.float32)
        self._context = np.zeros((1, 64), dtype=np.float32)

    def __call__(self, chunk: np.ndarray) -> float:
        x = np.concatenate([self._context, chunk.reshape(1, -1)], axis=1)
        out, self._state = self._session.run(
            None, {"input": x, "state": self._state, "sr": np.array(SAMPLE_RATE, dtype=np.int64)}
        )
        self._context = x[:, -64:]
        return float(out[0][0])


class EnergyModel(SpeechProbability):
    def __call__(self, chunk: np.ndarray) -> float:
        rms = float(np.sqrt(np.mean(chunk**2)))
        return min(1.0, rms / 0.05)


class VAD:
    """喂 16kHz PCM，一句话说完时返回这句话的 PCM，否则返回 None。"""

    def __init__(self, config: VADConfig, model: SpeechProbability):
        self._cfg = config
        self._model = model
        self._pending = np.zeros(0, dtype=np.float32)
        self._pre_roll: list[np.ndarray] = []
        self._speech: list[np.ndarray] = []
        self._speaking = False
        self._silence_ms = 0.0
        self._speech_ms = 0.0
        self.heard_voice = False  # 这次监听里有没有听到过人声
        self.segment = 0  # 每开始一段话加 1，用来区分“这段话”有没有判断过

    def reset(self) -> None:
        self._model.reset()
        self._pending = np.zeros(0, dtype=np.float32)
        self._pre_roll = []
        self._speech = []
        self._speaking = False
        self._silence_ms = 0.0
        self._speech_ms = 0.0

    @property
    def in_speech(self) -> bool:
        return self._speaking

    @property
    def speech_ms(self) -> float:
        """当前这段话已经说了多久（没在说话时是 0）。"""
        return self._speech_ms if self._speaking else 0.0

    def partial(self) -> bytes:
        """当前这段话到目前为止的 PCM，用来在说完之前先识别一下。"""
        if not self._speaking or not self._speech:
            return b""
        return (np.clip(np.concatenate(self._speech), -1, 1) * 32767).astype(np.int16).tobytes()

    def feed(self, pcm: bytes) -> bytes | None:
        samples = np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0
        self._pending = np.concatenate([self._pending, samples])
        result = None
        chunk_ms = CHUNK * 1000 / SAMPLE_RATE
        while len(self._pending) >= CHUNK:
            chunk = self._pending[:CHUNK]
            self._pending = self._pending[CHUNK:]
            voiced = self._model(chunk) >= self._cfg.threshold

            if not self._speaking:
                self._pre_roll.append(chunk)
                self._pre_roll = self._pre_roll[-10:]  # 约 320ms，免得吞掉开头
                if voiced:
                    self._speaking = True
                    self._speech = list(self._pre_roll)
                    self._speech_ms = 0.0
                    self._silence_ms = 0.0
                    self.segment += 1
                continue

            self._speech.append(chunk)
            self._speech_ms += chunk_ms
            self._silence_ms = 0.0 if voiced else self._silence_ms + chunk_ms
            too_long = self._speech_ms >= self._cfg.max_speech_s * 1000
            if self._silence_ms >= self._cfg.silence_ms or too_long:
                voiced_ms = self._speech_ms - self._silence_ms
                audio = np.concatenate(self._speech)
                self._speaking = False
                self._speech = []
                self._pre_roll = []
                if voiced_ms >= self._cfg.min_speech_ms:
                    self.heard_voice = True
                    result = (np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes()
        return result


def create_vad_factory(config: VADConfig, model_path: Path):
    """每个会话一个 VAD（模型带状态，不能共用）。Silero 模型文件只在这里检查一次。"""
    if config.backend == "silero":
        SileroModel(model_path)  # 提前下载、加载一次，启动时就能发现问题
        return lambda: VAD(config, SileroModel(model_path))
    if config.backend == "energy":
        return lambda: VAD(config, EnergyModel())
    raise ValueError(f"未知的 VAD backend: {config.backend}")
