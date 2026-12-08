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
class LLMProfile:
    """不同模型能消化的上下文不一样：本地小模型给得少一点。降级时按备用模型的档位重新拼提示词。"""

    history_turns: int = 10   # 带最近几轮对话
    examples: int = 6         # 从示范池里抽几组
    max_tokens: int = 0       # 一次最多生成多少 token，0 不限


@dataclass
class LLMProvider:
    base_url: str
    model: str
    api_key: str = ""
    api_key_env: str = ""
    extra_body: dict[str, Any] = field(default_factory=dict)
    temperature: float | None = None             # 不填用 llm.temperature
    first_token_timeout_s: float | None = None   # 不填用 llm.first_token_timeout_s；本地模型冷加载要几秒，要给长一点
    profile: LLMProfile = field(default_factory=LLMProfile)

    def resolve_api_key(self) -> str:
        if self.api_key_env:
            return os.environ.get(self.api_key_env, "")
        return self.api_key


@dataclass
class LLMConfig:
    primary: str = "deepseek"
    fallback: str = "local"
    first_token_timeout_s: float = 2.5
    temperature: float = 0.7
    # 熔断：主模型连续失败这么多次，接下来 breaker_cooldown_s 秒直接用备用模型，不再每句先等一次超时
    breaker_failures: int = 2
    breaker_cooldown_s: float = 300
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
class BargeInConfig:
    enabled: bool = True
    min_speech_ms: int = 500     # 说话时连续听到多久的人声才去识别、判断要不要打断
    echo_overlap: float = 0.5    # 听到的字有这么大比例出现在它正在说的话里，就当成喇叭的回声


@dataclass
class GateConfig:
    """识别结果进对话之前的闸门（agent/gate.py）：挡住噪声、外语和旁人说的零碎话。"""

    enabled: bool = True
    languages: list[str] = field(default_factory=lambda: ["zh", "en"])   # SenseVoice 的语种标签
    drop_events: list[str] = field(default_factory=lambda: ["BGM", "Applause", "Laughter", "Cough", "Sneeze"])
    min_chars: int = 2                   # 去掉标点和语气词后至少几个字（英文一个词算一个）
    attention_window_s: float = 30       # 唤醒、按键或十二说完话之后这么久以内，算在跟它说话
    outside_window_min_chars: int = 6    # 窗口外没叫名字、没有“你”、也不是问句的话，至少这么长才接
    name_words: list[str] = field(default_factory=lambda: ["十二", "12", "十2", "石二", "十儿"])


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
    # 连微软语音服务用的代理；留空就用环境变量 HTTPS_PROXY，都没有就直连
    proxy: str = ""


@dataclass
class AgentConfig:
    name: str = "小智"
    owner: str = ""
    persona: str = ""
    # 示范池 [{tag, user, reply}]，每次会话按档位抽几组放进 system 提示词，只当说话风格的例子
    examples_file: str = "agent/examples.yaml"
    # 句子里出现这些词就整句不说；max_sentences 是一轮最多说几句，0 表示不限
    banned_phrases: list[str] = field(default_factory=list)
    max_sentences: int = 0
    strip_words: list[str] = field(default_factory=list)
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
class SparkConfig:
    """星火一号和 ESP32 之间走的 MQTT broker。服务端不连它，只经 OTA 把地址和账号下发给设备。"""

    mqtt_url: str = ""        # 例如 mqtt://192.168.1.20:1883；留空就不下发，设备不连星火
    mqtt_username: str = ""

    @property
    def mqtt_password(self) -> str:
        return os.environ.get("SPARK_MQTT_PASSWORD", "")


@dataclass
class Config:
    server: ServerConfig = field(default_factory=ServerConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    vad: VADConfig = field(default_factory=VADConfig)
    barge_in: BargeInConfig = field(default_factory=BargeInConfig)
    gate: GateConfig = field(default_factory=GateConfig)
    asr: ASRConfig = field(default_factory=ASRConfig)
    tts: TTSConfig = field(default_factory=TTSConfig)
    agent: AgentConfig = field(default_factory=AgentConfig)
    rag: RAGConfig = field(default_factory=RAGConfig)
    memory: MemoryConfig = field(default_factory=MemoryConfig)
    firmware: FirmwareConfig = field(default_factory=FirmwareConfig)
    spark: SparkConfig = field(default_factory=SparkConfig)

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
            value = {name: _build(LLMProvider, p) for name, p in (value or {}).items()}
        elif factory is not dataclasses.MISSING and dataclasses.is_dataclass(factory):
            value = _build(factory, value)
        kwargs[f.name] = value
    return cls(**kwargs)


def load_config(path: str | Path | None = None) -> Config:
    path = Path(path) if path else ROOT / "config.yaml"
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    return _build(Config, data)
