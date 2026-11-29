"""读 config.yaml；密钥只从环境变量读。"""

from __future__ import annotations

import dataclasses
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent


@dataclass
class ServerConfig:
    host: str = "0.0.0.0"
    port: int = 8000
    public_ws_url: str = ""
    no_voice_close_s: float = 120

    @property
    def ws_token(self) -> str:
        return os.environ.get("WS_TOKEN", "")


@dataclass
class LLMProvider:
    base_url: str
    model: str
    api_key: str = ""
    api_key_env: str = ""
    extra_body: dict[str, Any] = field(default_factory=dict)

    def resolve_api_key(self) -> str:
        if self.api_key_env:
            return os.environ.get(self.api_key_env, "")
        return self.api_key


@dataclass
class LLMConfig:
    primary: str = "deepseek"
    fallback: str = "local"
    first_token_timeout_s: float = 5
    temperature: float = 0.7
    providers: dict[str, LLMProvider] = field(default_factory=dict)


@dataclass
class VADConfig:
    backend: str = "silero"
    model_path: str = "data/silero_vad.onnx"
    threshold: float = 0.5
    silence_ms: int = 700
    min_speech_ms: int = 250
    max_speech_s: float = 15


@dataclass
class ASRConfig:
    backend: str = "sensevoice"
    model: str = "iic/SenseVoiceSmall"
    device: str = "cpu"


@dataclass
class TTSConfig:
    backend: str = "edge"
    voice: str = "zh-CN-XiaoyiNeural"
    rate: str = "+0%"


@dataclass
class AgentConfig:
    name: str = "小智"
    persona: str = ""
    history_turns: int = 10
    max_tool_rounds: int = 3


@dataclass
class RAGConfig:
    enabled: bool = False
    knowledge_dir: str = "knowledge"
    persist_dir: str = "data/chroma"
    embed_model: str = "BAAI/bge-small-zh-v1.5"
    top_k: int = 3
    min_score: float = 0.5


@dataclass
class MemoryConfig:
    path: str = "data/memory.sqlite3"


@dataclass
class FirmwareConfig:
    dir: str = "firmware"


@dataclass
class Config:
    server: ServerConfig = field(default_factory=ServerConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    vad: VADConfig = field(default_factory=VADConfig)
    asr: ASRConfig = field(default_factory=ASRConfig)
    tts: TTSConfig = field(default_factory=TTSConfig)
    agent: AgentConfig = field(default_factory=AgentConfig)
    rag: RAGConfig = field(default_factory=RAGConfig)
    memory: MemoryConfig = field(default_factory=MemoryConfig)
    firmware: FirmwareConfig = field(default_factory=FirmwareConfig)

    def path(self, relative: str) -> Path:
        """配置里的相对路径都相对 robot-server/ 目录。"""
        p = Path(relative)
        return p if p.is_absolute() else ROOT / p


def _build(cls, data: dict[str, Any] | None):
    data = data or {}
    kwargs = {}
    for f in dataclasses.fields(cls):
        if f.name not in data:
            continue
        value = data[f.name]
        factory = f.default_factory
        if f.name == "providers":
            value = {name: LLMProvider(**(p or {})) for name, p in (value or {}).items()}
        elif factory is not dataclasses.MISSING and dataclasses.is_dataclass(factory):
            value = _build(factory, value)
        kwargs[f.name] = value
    return cls(**kwargs)


def load_config(path: str | Path | None = None) -> Config:
    path = Path(path) if path else ROOT / "config.yaml"
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return _build(Config, data)
